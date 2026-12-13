"""`da reproduce` (Phase 6 B1): rebuild the stored results stage by stage.

Stages, in order: data → splits → forecast → reconcile → decision → pcr → select → eval (→ paper,
only where the locally kept paper tooling is installed).
The committed archive manifest (``release/MANIFEST.sha256``) is the reference: for each stage

1. its **inputs** (the previous stages' outputs) are hashed and compared with the manifest — a
   mismatch stops the run (the inputs are not the archived ones) unless ``--force``;
2. its **outputs** are hashed; when every archived output file is present with the archived
   hash, the stage is **skipped**;
3. otherwise the stage's commands run. The partition runners are themselves resumable
   (content-hash keyed), so only missing or stale partitions are recomputed;
4. the outputs are hashed again and compared with the manifest (neural partitions on MPS may
   differ in the last bits; these are reported, not hidden).

Partition lists for forecast / reconcile / decision / PCR are read from the manifest itself, so
``da reproduce`` rebuilds exactly the archived set. Claim-generating: refuses a dirty tree unless
``--allow-dirty``. Raw data are never downloaded automatically (credentials; see DATA.md)."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from decision_aware.release import REL, HashCache
from decision_aware.settings import data_paths

# The paper stage exists only where the (local, unpublished) paper tooling is installed.
PAPER = importlib.util.find_spec("decision_aware.paper") is not None
STAGES = ["data", "splits", "forecast", "reconcile", "decision", "pcr", "select", "eval"]
STAGES += ["paper"] if PAPER else []
PART = re.compile(r"dataset=([^/]+)/metric=([^/]+)/model=([^/]+)/variant=([^/]+)/fold=(\d+)/"
                  r"seed=(\d+)/")  # fmt: skip


def manifest() -> dict[str, str]:
    m = {}
    for line in (REL / "MANIFEST.sha256").read_text().splitlines():
        if line and not line.startswith("#"):
            h, p = line.split(maxsplit=1)
            m[p.strip()] = h
    return m


def partitions(m: dict[str, str], store: str) -> list[tuple[str, str, str, str, int, int]]:
    out = set()
    for p in m:
        if p.startswith(f"data/artifacts/{store}/"):
            g = PART.search(p)
            if g:
                ds, met, mod, var, k, s = g.groups()
                out.add((ds, met, mod, var, int(k), int(s)))
    return sorted(out)


def da(*args: str, dirty_flag: bool = True) -> Callable[[bool], None]:
    """A `da` CLI call (the installed console script next to this interpreter)."""

    def f(allow_dirty: bool) -> None:
        exe = Path(sys.executable).with_name("da")
        a = [*args, "--allow-dirty"] if (allow_dirty and dirty_flag) else list(args)
        subprocess.run([str(exe), *a], check=True)

    return f


def _forecast(allow_dirty: bool) -> None:
    from decision_aware.models.runner import run_partition

    for ds, met, mod, var, k, s in partitions(manifest(), "forecasts"):
        run_partition(ds, met, mod, k, s, allow_dirty=allow_dirty, variant=var)


def _reconcile(allow_dirty: bool) -> None:
    from decision_aware.reconcile.runner import run_partition

    for ds, met, mod, var, k, s in partitions(manifest(), "reconcile"):
        run_partition(ds, met, mod, var, k, s, False, allow_dirty)


def _decision(allow_dirty: bool) -> None:
    from decision_aware.decision import runner as dr

    for ds, met, mod, var, k, s in partitions(manifest(), "decision"):
        if mod == "static":
            dr.run_static(ds, met, k, False, allow_dirty)
        else:
            dr.run_partition(ds, met, mod, var, k, s, False, allow_dirty)


def _pcr(allow_dirty: bool) -> None:
    from decision_aware.decision import pcr

    for ds, met, mod, var, k, s in partitions(manifest(), "pcr"):
        pcr.run_partition(ds, met, mod, var, k, s, False, allow_dirty)


EVAL_P5 = ("phase5_candidates", "phase5_selection", "phase5_selection_summary", "phase5_rules",
           "phase5_stability", "phase5_transfer", "phase5_fsel")  # fmt: skip


@dataclass
class Stage:
    name: str
    inputs: list[str]
    outputs: list[str]
    commands: list[Callable[[bool], None]] = field(default_factory=list)
    exclude: tuple[str, ...] = ()


def stages() -> dict[str, Stage]:
    return {s.name: s for s in [*_core_stages(), *_paper_stage()]}


def _core_stages() -> list[Stage]:
    return [
        Stage("data", ["data/raw/"], ["data/interim/", "data/processed/"],
              [da("ingest", "timetrack"), da("ingest", "alibaba"),
               da("hierarchy", "build", "timetrack"), da("hierarchy", "build", "alibaba2018"),
               da("hierarchy", "verify", "timetrack"), da("hierarchy", "verify", "alibaba2018")],
              exclude=("splits.json",)),
        Stage("splits", ["data/processed/"], ["data/processed/timetrack/splits.json",
                                              "data/processed/alibaba2018/splits.json"],
              [da("splits", "timetrack"), da("splits", "alibaba2018")]),
        Stage("forecast", ["data/processed/"], ["data/artifacts/forecasts/"], [_forecast]),
        Stage("reconcile", ["data/artifacts/forecasts/"], ["data/artifacts/reconcile/"],
              [_reconcile]),
        Stage("decision", ["data/artifacts/reconcile/"], ["data/artifacts/decision/"],
              [_decision]),
        Stage("pcr", ["data/artifacts/decision/"], ["data/artifacts/pcr/"], [_pcr]),
        Stage("select", ["data/artifacts/pcr/", "data/artifacts/decision/"],
              [f"eval/{n}.parquet" for n in EVAL_P5], [da("decision", "pcr-eval")]),
        Stage("eval", ["data/artifacts/pcr/", "data/artifacts/decision/"],
              ["eval/", "data/artifacts/decision_td_registered/", "data/artifacts/decision_d040/"],
              [da("eval", dirty_flag=False), da("reconcile", "eval", dirty_flag=False),
               da("reconcile", "tables", dirty_flag=False), da("decision", "eval", dirty_flag=False),
               da("decision", "check2"), da("decision", "capacity"),
               da("decision", "tables", dirty_flag=False), da("decision", "pcr-followup"),
               da("decision", "pcr-tables", dirty_flag=False)],
              exclude=tuple(f"{n}.parquet" for n in EVAL_P5)),
    ]  # fmt: skip


def _paper_stage() -> list[Stage]:
    if not PAPER:
        return []
    return [Stage("paper", ["eval/"], ["paper/"],
                  [da("paper", "claims"), da("paper", "tables"), da("paper", "figures"),
                   da("paper", "check", dirty_flag=False)])]  # fmt: skip


def _local(path: str) -> Path:
    if path.startswith("data/"):
        return data_paths().root / path[5:]
    if path.startswith("eval/"):
        return data_paths().artifacts / path
    return REL.parent / "docs" / path


def status(prefixes: list[str], m: dict[str, str], cache: HashCache,
           exclude: tuple[str, ...] = ()) -> dict[str, int]:  # fmt: skip
    """Archived files under ``prefixes``: matching / differing / missing in the working stores."""
    ok = diff = miss = 0
    for p, h in m.items():
        if not any(p.startswith(x) for x in prefixes) or p.endswith(exclude or ("\0",)):
            continue
        f = _local(p)
        if not f.exists():
            miss += 1
        elif cache.get(("data/" if p.startswith("data/") else "work/") + p, f) == h:
            ok += 1
        else:
            diff += 1
    return {"match": ok, "differ": diff, "missing": miss}


def run(only: str | None = None, start: str | None = None, stop: str | None = None,
        allow_dirty: bool = False, force: bool = False, dry_run: bool = False,
        log: Callable[[str], None] = print) -> list[dict]:  # fmt: skip
    from decision_aware.manifest import git_state

    if git_state()[1] and not allow_dirty and not dry_run:
        raise RuntimeError("da reproduce is claim-generating: commit first (or --allow-dirty)")
    names = STAGES[STAGES.index(start or STAGES[0]) : STAGES.index(stop or STAGES[-1]) + 1]
    if only:
        names = [only]
    m = manifest()
    cache = HashCache(data_paths().artifacts / "release_hash_cache.json")
    report = []
    for n in names:
        st = stages()[n]
        t0 = time.time()
        inp = status(st.inputs, m, cache)
        out = status(st.outputs, m, cache, st.exclude)
        rec = {"stage": n, "inputs": inp, "outputs_before": out}
        if inp["differ"] or (inp["missing"] and n != "data"):
            if n == "data" and inp["missing"]:
                log("data: raw files missing; download them first (DATA.md: `da download …`)")
            if not force:
                cache.save()
                raise RuntimeError(f"{n}: inputs differ from the archive manifest {inp}; "
                                   "use --force to run anyway")  # fmt: skip
        if out["differ"] == 0 and out["missing"] == 0:
            rec["action"] = "skipped (outputs match the archive manifest)"
        elif dry_run:
            rec["action"] = "would run"
        else:
            for cmd in st.commands:
                cmd(allow_dirty)
            rec["action"] = "ran"
            rec["outputs_after"] = status(st.outputs, m, cache, st.exclude)
        rec["seconds"] = round(time.time() - t0, 1)
        log(f"{n}: {rec['action']} — inputs {inp}, outputs {rec.get('outputs_after', out)}")
        report.append(rec)
        cache.save()
    return report
