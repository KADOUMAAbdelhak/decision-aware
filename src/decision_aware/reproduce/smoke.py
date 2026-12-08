"""`da reproduce --smoke` (Phase 6 B2): rerun a subset of the full pipeline from the processed data
into a scratch data root and compare every output with the stored results.

Subset (D-045): D1 TimeTrack cpu, folds 1–2, all leads; D2 Alibaba 2018 cpu, the full hierarchy,
fold 1. Models persistence, ETS, Ridge, LightGBM-local, Chronos-Bolt-small, DLinear (seed 0), each in
its primary-set variant. Reconciliation (all methods are computed by the partition runner;
independent, BU, MinT-shrink and WLS-var are the compared subset), decision layer (M-IND, M-BU,
M-TD, static profiles), D-040 check store, PCR, and the selector on the subset.

The scratch root (default: ``<data root>/../decision-aware-smoke``, outside the data root, so
the data root is only read) links ``raw``, ``interim`` and ``processed`` read-only to the data
root and copies the model cache (``artifacts/hf``). Stages run in a child process with
``DA_DATA_ROOT`` set to the scratch root; this process compares.

Tolerances, declared before the run:
* deterministic paths (persistence, ETS, Ridge, LightGBM-local; and every downstream file that
  depends only on them): **exact** — every numeric value equal (NaN = NaN);
* neural / foundation paths on MPS (DLinear, Chronos-Bolt-small): MPS kernels are not bitwise
  deterministic, so forecasts may differ in the last bits and DLinear training may drift. Declared
  tolerance on the level tables (normalised cost and violation rate per route × lead × level ×
  scenario × split): |Δ| ≤ 0.01 absolute (normalised cost is ≈ 1, so ≈ 1 %); the selector must
  choose the same route in every cell and its test cost must agree within the same tolerance."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SUBSET = [("timetrack", "cpu", (1, 2)), ("alibaba2018", "cpu", (1,))]
MODELS = ["persistence", "ets", "ridge", "lgbm_local", "chronos_bolt_small", "dlinear"]
NEURAL = {"chronos_bolt_small", "dlinear"}
SEED = 0
METHODS = ["independent", "bu", "mint_shrink", "wls_var"]
POLICIES = ["m_ind", "m_bu", "m_td", "pcr", "static"]
TOL_NEURAL = 0.01
STORES = {"forecasts": ["part.parquet"],
          "reconcile": ["proj.npz", "qp.npz", "nodes.parquet", "coherence.parquet"],
          "decision": ["nodes.parquet", "parents.parquet"],
          "decision_d040": ["nodes.parquet"],
          "pcr": ["grid.parquet", "score.parquet", "lambda.parquet", "nodes.parquet"]}  # fmt: skip


# ------------------------------------------------------------------------------- plan


def plan() -> list[dict[str, Any]]:
    """Partitions of the subset in their primary-set variant (from the stored inventory)."""
    from decision_aware.paper.inputs import load

    inv = load("phase4_inventory")
    inv = inv[inv.primary]
    out = []
    for ds, met, folds in SUBSET:
        for model in MODELS:
            v = inv[(inv.dataset == ds) & (inv.metric == met) & (inv.model == model)].variant
            if v.empty:
                raise RuntimeError(f"no primary variant for {ds}/{met}/{model}")
            for k in folds:
                out.append({"dataset": ds, "metric": met, "model": model,
                            "variant": str(v.iloc[0]), "fold": k, "seed": SEED})  # fmt: skip
    return out


def default_root() -> Path:
    from decision_aware.settings import data_paths

    return data_paths().root.parent / "decision-aware-smoke"


def setup_root(root: Path) -> None:
    from decision_aware.settings import data_paths

    src = data_paths()
    root.mkdir(parents=True, exist_ok=True)
    for sub in ("raw", "interim", "processed"):
        link = root / sub
        if not link.exists():
            link.symlink_to(getattr(src, sub), target_is_directory=True)
    hf = root / "artifacts" / "hf"
    if not hf.exists() and (src.artifacts / "hf").exists():
        shutil.copytree(src.artifacts / "hf", hf, symlinks=True)
    (root / "artifacts" / "manifests").mkdir(parents=True, exist_ok=True)
    (root / "reports").mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------------------------- child


def _log(msg: str, t0: float) -> None:
    print(f"[{time.time() - t0:7.0f}s] {msg}", flush=True)


def child(plan_path: str, allow_dirty: bool) -> None:
    """Runs inside the scratch root (DA_DATA_ROOT set by the parent)."""
    from decision_aware.decision import pcr
    from decision_aware.decision import runner as dr
    from decision_aware.eval import phase4 as p4
    from decision_aware.eval import phase4_check2 as c2
    from decision_aware.models.runner import run_partition as fc_run
    from decision_aware.reconcile.runner import run_partition as rc_run
    from decision_aware.select.build import _pcr_one

    t0 = time.time()
    P = json.loads(Path(plan_path).read_text())
    timings: dict[str, float] = {}

    def stage(name, fn):
        s = time.time()
        fn()
        timings[name] = time.time() - s
        _log(f"stage {name} done in {timings[name]:.0f}s", t0)

    def forecast():
        for e in P:
            s = time.time()
            fc_run(e["dataset"], e["metric"], e["model"], e["fold"], e["seed"],
                   allow_dirty=allow_dirty, variant=e["variant"])  # fmt: skip
            _log(f"forecast {e['dataset']}/{e['model']} f{e['fold']}: {time.time() - s:.0f}s", t0)

    def reconcile():
        for e in P:
            rc_run(e["dataset"], e["metric"], e["model"], e["variant"], e["fold"], e["seed"],
                   False, allow_dirty)  # fmt: skip

    def decision():
        for e in P:
            dr.run_partition(e["dataset"], e["metric"], e["model"], e["variant"], e["fold"],
                             e["seed"], False, allow_dirty)  # fmt: skip
        for ds, met, folds in SUBSET:
            for k in folds:
                dr.run_static(ds, met, k, False, allow_dirty)
        for e in P:
            c2._partition((e["dataset"], e["metric"], e["model"], e["variant"], e["fold"],
                           e["seed"]))  # fmt: skip

    def pcr_stage():
        for e in P:
            pcr.run_partition(e["dataset"], e["metric"], e["model"], e["variant"], e["fold"],
                              e["seed"], False, allow_dirty)  # fmt: skip

    def levels():
        rows = []
        for e in P:
            r = pd.Series(
                {
                    **e,
                    "dir": str(
                        dr.decision_dir(
                            e["dataset"],
                            e["metric"],
                            e["model"],
                            e["variant"],
                            e["fold"],
                            e["seed"],
                        )
                    ),
                }
            )
            rows.append(p4.level_table(r).assign(**{k: e[k] for k in e}))
            rows.append(_pcr_one(r))
        for ds, met, folds in SUBSET:
            for k in folds:
                r = pd.Series(
                    {
                        "dataset": ds,
                        "metric": met,
                        "model": "static",
                        "variant": "none",
                        "fold": k,
                        "seed": 0,
                        "dir": str(dr.decision_dir(ds, met, "static", "none", k, 0)),
                    }
                )
                rows.append(p4.level_table(r).assign(dataset=ds, metric=met, model="static",
                                                     variant="none", fold=k, seed=0))  # fmt: skip
        lv = pd.concat(rows, ignore_index=True)
        for c in ("split", "method", "policy", "level", "scenario", "dataset", "metric", "model",
                  "variant"):  # fmt: skip
            lv[c] = lv[c].astype(str)
        out = Path(os.environ["DA_DATA_ROOT"]) / "artifacts" / "eval"
        out.mkdir(parents=True, exist_ok=True)
        lv.to_parquet(out / "smoke_levels.parquet")

    stage("forecast", forecast)
    stage("reconcile", reconcile)
    stage("decision", decision)
    stage("pcr", pcr_stage)
    stage("levels", levels)
    timings["total"] = time.time() - t0
    (Path(os.environ["DA_DATA_ROOT"]) / "smoke_timings.json").write_text(json.dumps(timings))


# ------------------------------------------------------------------------------- compare


def _num_frame(a: pd.DataFrame, b: pd.DataFrame) -> dict[str, Any]:
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return {"equal": False, "note": f"shape/columns differ: {a.shape} vs {b.shape}"}
    worst, n_diff = 0.0, 0
    for c in a.columns:
        x, y = a[c].to_numpy(), b[c].to_numpy()
        if x.dtype.kind in "fiu" and y.dtype.kind in "fiu":
            x, y = x.astype(float), y.astype(float)
            same = (x == y) | (np.isnan(x) & np.isnan(y))
            if not same.all():
                n_diff += int((~same).sum())
                d = np.abs(x - y)[~same]
                worst = max(worst, float(np.nanmax(d)) if np.isfinite(d).any() else np.inf)
        elif not (a[c].astype(str).to_numpy() == b[c].astype(str).to_numpy()).all():
            return {"equal": False, "note": f"non-numeric column {c} differs"}
    return {"equal": n_diff == 0, "n_diff": n_diff, "max_abs_diff": worst}


def compare_file(p_new: Path, p_old: Path) -> dict[str, Any]:
    if not p_new.exists() or not p_old.exists():
        return {"equal": False, "note": "missing " + ("new" if not p_new.exists() else "stored")}
    if p_new.suffix == ".npz":
        A, B = np.load(p_new), np.load(p_old)
        if sorted(A.files) != sorted(B.files):
            return {"equal": False, "note": "npz keys differ"}
        worst, n_diff = 0.0, 0
        for k in A.files:
            x, y = A[k], B[k]
            if x.shape != y.shape:
                return {"equal": False, "note": f"npz {k} shape differs"}
            fl = x.dtype.kind in "fc"
            same = ((x == y) | (np.isnan(x) & np.isnan(y))) if fl else (x == y)
            if not np.all(same):
                n_diff += int((~same).sum())
                worst = max(
                    worst, float(np.nanmax(np.abs(x.astype(float) - y.astype(float))[~same]))
                )
        return {"equal": n_diff == 0, "n_diff": n_diff, "max_abs_diff": worst}
    return _num_frame(pd.read_parquet(p_new), pd.read_parquet(p_old))


def compare_stores(P: list[dict[str, Any]], new_root: Path) -> pd.DataFrame:
    from decision_aware.settings import data_paths

    old = data_paths().artifacts
    rows = []
    parts = [*P, *[{"dataset": ds, "metric": met, "model": "static", "variant": "none", "fold": k,
                    "seed": 0} for ds, met, folds in SUBSET for k in folds]]  # fmt: skip
    for e in parts:
        rel = (f"dataset={e['dataset']}/metric={e['metric']}/model={e['model']}/"
               f"variant={e['variant']}/fold={e['fold']}/seed={e['seed']}")  # fmt: skip
        for store, files in STORES.items():
            if e["model"] == "static" and store != "decision":
                continue
            for f in files:
                r = compare_file(new_root / "artifacts" / store / rel / f, old / store / rel / f)
                rows.append({**e, "store": store, "file": f, **r})
    return pd.DataFrame(rows)


def _candidates(lv: pd.DataFrame) -> pd.DataFrame:
    from decision_aware.select.build import candidates

    lv = lv[lv.method.isin([*METHODS, "static_p95_coh", "static_p95_ind", "static_p99_coh",
                            "static_p99_ind"])].assign(set="primary")  # fmt: skip
    return candidates(lv)


def compare_levels(P: list[dict[str, Any]], new_root: Path) -> dict[str, pd.DataFrame]:
    """Level tables (Phase 4 + PCR) from the smoke store vs the same function on the stored
    partitions; candidates; selector per fold; stored-evaluation tie-in for single-seed models."""
    from decision_aware.decision import runner as dr
    from decision_aware.eval import phase4 as p4
    from decision_aware.paper.inputs import load
    from decision_aware.select import core as sc
    from decision_aware.select.build import _pcr_one

    new = pd.read_parquet(new_root / "artifacts" / "eval" / "smoke_levels.parquet")
    rows = []
    for e in P:
        r = pd.Series(
            {
                **e,
                "dir": str(
                    dr.decision_dir(
                        e["dataset"], e["metric"], e["model"], e["variant"], e["fold"], e["seed"]
                    )
                ),
            }
        )
        rows.append(p4.level_table(r).assign(**{k: e[k] for k in e}))
        rows.append(_pcr_one(r))
    for ds, met, folds in SUBSET:
        for k in folds:
            r = pd.Series(
                {
                    "dataset": ds,
                    "metric": met,
                    "model": "static",
                    "variant": "none",
                    "fold": k,
                    "seed": 0,
                    "dir": str(dr.decision_dir(ds, met, "static", "none", k, 0)),
                }
            )
            rows.append(p4.level_table(r).assign(dataset=ds, metric=met, model="static",
                                                 variant="none", fold=k, seed=0))  # fmt: skip
    old = pd.concat(rows, ignore_index=True)
    for c in ("split", "method", "policy", "level", "scenario", "dataset", "metric", "model",
              "variant"):  # fmt: skip
        old[c] = old[c].astype(str)
    key = ["dataset", "metric", "model", "variant", "fold", "seed", "split", "lead", "method",
           "policy", "level", "scenario"]  # fmt: skip
    m = new.merge(old, on=key, suffixes=("_new", "_old"), how="outer", indicator=True)
    m = m[m.method.isin([*METHODS, *[x for x in m.method.unique() if x.startswith("static")]])
          & m.policy.isin(POLICIES)]  # fmt: skip
    for c in ("cost_norm", "viol"):
        m[f"d_{c}"] = (m[f"{c}_new"] - m[f"{c}_old"]).abs()
        both_nan = m[f"{c}_new"].isna() & m[f"{c}_old"].isna()
        m.loc[both_nan, f"d_{c}"] = 0.0
    m["neural"] = m.model.isin(NEURAL)
    lv_sum = m.groupby(["dataset", "model", "neural"]).agg(
        rows=("d_cost_norm", "size"), unmatched=("_merge", lambda s: int((s != "both").sum())),
        max_d_cost=("d_cost_norm", "max"), max_d_viol=("d_viol", "max"),
        exact=("d_cost_norm", lambda s: bool((s.fillna(np.inf) == 0).all()))).reset_index()  # fmt: skip
    # selector on the subset: same code on both candidate tables
    cn, co = _candidates(new), _candidates(old)
    sn, so = sc.per_fold(cn), sc.per_fold(co)
    k = ["dataset", "metric", "lead", "scenario", "fold"]
    s = sn.merge(so, on=k, suffixes=("_new", "_old"))
    s["same_route"] = ((s.model_new == s.model_old) & (s.method_new == s.method_old)
                       & (s.policy_new == s.policy_old))  # fmt: skip
    s["d_test"] = (s.test_new - s.test_old).abs()
    # tie-in with the stored evaluation outputs (single-seed, deterministic models): stored
    # phase5_candidates (seed means = the seed-0 values) vs candidates recomputed here
    st = load("phase5_candidates")
    keyc = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    det = co[~co.model.isin(NEURAL)]
    t = det.merge(st, on=keyc, suffixes=("", "_stored"), how="left")
    tie = pd.DataFrame([{
        "rows": len(t), "missing_in_stored": int(t.test_stored.isna().sum()),
        "max_d_val": float((t.val - t.val_stored).abs().max()),
        "max_d_test": float((t.test - t.test_stored).abs().max())}])  # fmt: skip
    return {"levels": lv_sum, "selection": s, "tie_in": tie}


# ------------------------------------------------------------------------------- driver


def run(root: Path | None = None, allow_dirty: bool = False, skip_run: bool = False
        ) -> dict[str, Any]:  # fmt: skip
    from decision_aware.settings import data_paths

    root = root or default_root()
    if (
        root.resolve() == data_paths().root.resolve()
        or data_paths().root.resolve() in root.resolve().parents
    ):
        raise RuntimeError("smoke root must be outside the data root")
    setup_root(root)
    P = plan()
    (root / "plan.json").write_text(json.dumps(P, indent=1))
    if not skip_run:
        env = {**os.environ, "DA_DATA_ROOT": str(root), "HF_HUB_OFFLINE": "1"}
        cmd = [sys.executable, "-c", "import sys; from decision_aware.reproduce.smoke import child; "
               f"child({str(root / 'plan.json')!r}, {allow_dirty!r})"]  # fmt: skip
        subprocess.run(cmd, env=env, check=True)
    stores = compare_stores(P, root)
    lv = compare_levels(P, root)
    timings = json.loads((root / "smoke_timings.json").read_text())
    return {"plan": P, "stores": stores, **lv, "timings": timings}


# ------------------------------------------------------------------------------- report


def write_report(res: dict[str, Any], path: Path) -> dict[str, Any]:
    """docs/reports/SMOKE_REPRODUCTION.md. Returns the pass / fail verdict per check."""
    import platform

    st, lv, sel, tie, tm = (
        res["stores"],
        res["levels"],
        res["selection"],
        res["tie_in"],
        res["timings"],
    )
    st = st.assign(neural=st.model.isin(NEURAL))
    det_files = st[~st.neural]
    # a file is "deterministic" only if no neural model feeds it (static and the deterministic
    # base models); PCR / decision files of deterministic models depend only on their own
    # forecasts and the persistence reference.
    det_ok = bool(det_files.equal.all())
    lv_det = lv[~lv.neural]
    lv_neu = lv[lv.neural]
    lv_det_ok = bool(lv_det.exact.all() and (lv_det.unmatched == 0).all())
    lv_neu_ok = bool(((lv_neu.max_d_cost.fillna(0) <= TOL_NEURAL)
                      & (lv_neu.max_d_viol.fillna(0) <= TOL_NEURAL)).all()
                     and (lv_neu.unmatched == 0).all())  # fmt: skip
    sel_ok = bool(sel.same_route.all() and (sel.d_test.max() <= TOL_NEURAL))
    tie_ok = bool(tie.missing_in_stored.iloc[0] == 0 and tie.max_d_test.iloc[0] == 0
                  and tie.max_d_val.iloc[0] == 0)  # fmt: skip
    verdict = {
        "deterministic files exact": det_ok,
        "deterministic level tables exact": lv_det_ok,
        "neural level tables within tolerance": lv_neu_ok,
        "selector same routes": sel_ok,
        "stored phase5_candidates reproduced": tie_ok,
    }
    fmt = lambda x: f"{x:.3g}" if isinstance(x, float) else str(x)  # noqa: E731
    by = st.groupby(["dataset", "model", "store"]).agg(
        files=("equal", "size"), exact=("equal", "sum"), max_abs_diff=("max_abs_diff", "max"),
    ).reset_index()  # fmt: skip
    o = ["# Smoke reproduction (Phase 6 B2)", "",
         "Generated by `da reproduce --smoke`. A subset of the pipeline was rerun from the processed "
         "data into a scratch data root, and every output was compared with the stored results.", "",
         "## Scope (D-045)", "",
         "- D1 TimeTrack cpu: folds 1–2, all leads. D2 Alibaba 2018 cpu: the full hierarchy "
         "(220 nodes), fold 1.",
         f"- Models (seed 0, primary-set variant): {', '.join(MODELS)}.",
         "- Reconciliation: the partition runner computes every method. The compared subset is "
         f"{', '.join(METHODS)}; store files are compared in full.",
         "- Policies: M-IND, M-BU, M-TD, PCR and the static profiles. Selector on the subset.", "",
         "## Declared tolerances (set in code before the run)", "",
         "- Deterministic paths (persistence, ETS, Ridge, LightGBM-local, static, and everything "
         "downstream of them): **exact**, every value equal.",
         f"- Neural paths on MPS (DLinear, Chronos-Bolt-small): |Δ| ≤ {TOL_NEURAL} in normalised "
         "cost and violation rate per route × lead × level × scenario × split. The selector must "
         "pick the same route in every cell, with test cost within the same tolerance.", "",
         "## Verdict", "",
         "| check | result |", "|---|---|"]  # fmt: skip
    o += [f"| {k} | {'PASS' if v else '**FAIL**'} |" for k, v in verdict.items()]
    neu = st[st.neural]
    if len(neu) and bool(neu.equal.all()) and bool(lv_neu.exact.all()):
        o += ["", "**Note.** The neural paths (DLinear, Chronos-Bolt-small on MPS) also reproduced "
              "**bit for bit**, so the declared tolerance was not needed on this machine and "
              "package set (same hardware, macOS release and `uv.lock` as the stored runs). "
              "This does not imply bitwise reproducibility on other hardware or torch "
              "versions."]  # fmt: skip
    o += [
        "",
        "## Store files (smoke vs stored)",
        "",
        "| dataset | model | store | files | exact | max abs diff |",
        "|---|---|---|---:|---:|---:|",
    ]
    o += [f"| {r.dataset} | {r.model} | {r.store} | {r.files} | {int(r.exact)} | {fmt(r.max_abs_diff)} |"
          for r in by.itertuples()]  # fmt: skip
    o += ["", "## Level tables (normalised cost, violation rate)", "",
          "| dataset | model | rows | unmatched | max Δ cost | max Δ viol | exact |",
          "|---|---|---:|---:|---:|---:|---|"]  # fmt: skip
    o += [f"| {r.dataset} | {r.model} | {r.rows} | {r.unmatched} | {fmt(r.max_d_cost)} | "
          f"{fmt(r.max_d_viol)} | {r.exact} |" for r in lv.itertuples()]  # fmt: skip
    o += ["", "## Selector on the subset", "",
          f"- Cells (dataset × metric × lead × scenario × fold): {len(sel)}. Same route chosen: "
          f"{int(sel.same_route.sum())}. Max |Δ test cost|: {fmt(float(sel.d_test.max()))}.",
          f"- Tie-in with the stored evaluation output `phase5_candidates` (deterministic, "
          f"single-seed models): {int(tie.rows.iloc[0])} candidate rows, missing "
          f"{int(tie.missing_in_stored.iloc[0])}, max |Δ val| {fmt(float(tie.max_d_val.iloc[0]))}, "
          f"max |Δ test| {fmt(float(tie.max_d_test.iloc[0]))}.", "",
          "## Runtime", "",
          f"Machine: {platform.machine()}, {platform.platform()}. Stage seconds: "
          + ", ".join(f"{k} {v:.0f}" for k, v in tm.items()) + ".", ""]  # fmt: skip
    path.write_text("\n".join(o) + "\n")
    return verdict
