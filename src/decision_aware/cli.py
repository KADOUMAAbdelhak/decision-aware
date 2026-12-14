"""`da` command-line interface. Every command is idempotent and writes a run manifest."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

import typer
from rich.console import Console

from decision_aware.manifest import RunManifest
from decision_aware.settings import DOCS_REPORTS, data_paths

app = typer.Typer(add_completion=False, help="Decision-aware coherent forecasting pipeline.")
download_app = typer.Typer(help="Download raw datasets (size-checked, manifested).")
ingest_app = typer.Typer(help="Convert raw data to typed Parquet in interim/.")
hierarchy_app = typer.Typer(help="Build and verify hierarchies.")
app.add_typer(download_app, name="download")
app.add_typer(ingest_app, name="ingest")
app.add_typer(hierarchy_app, name="hierarchy")
forecast_app = typer.Typer(help="Phase 2 base forecasts (runs, runtime benchmark, store check).")
app.add_typer(forecast_app, name="forecast")
console = Console()

DATASETS = ("timetrack", "alibaba2018")
AllowDirty = typer.Option(False, "--allow-dirty", help="Exploratory run on a dirty tree.")
Force = typer.Option(False, "--force", help="Recompute even if cached outputs exist.")


def _check_dataset(name: str) -> str:
    if name not in DATASETS:
        raise typer.BadParameter(f"dataset must be one of {DATASETS}")
    return name


def _run(command: str, allow_dirty: bool, claim: bool = True) -> RunManifest:
    dp = data_paths()
    dp.ensure()
    return RunManifest(
        command=command, manifest_dir=dp.manifests, claim_generating=claim, allow_dirty=allow_dirty
    )


@app.command("env-check")
def env_check() -> None:
    """Report hardware, OS, Python, data root, filesystem and free space."""
    dp = data_paths()
    info: dict[str, object] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "data_root": str(dp.root),
    }
    if platform.system() == "Darwin":
        sysctl = lambda k: subprocess.run(  # noqa: E731
            ["sysctl", "-n", k], capture_output=True, text=True
        ).stdout.strip()
        info["chip"] = sysctl("machdep.cpu.brand_string")
        info["ram_gb"] = round(int(sysctl("hw.memsize")) / 2**30, 1)
        info["macos"] = subprocess.run(
            ["sw_vers", "-productVersion"], capture_output=True, text=True
        ).stdout.strip()
        df = subprocess.run(["df", "-P", str(dp.root)], capture_output=True, text=True)
        mount = df.stdout.splitlines()[-1].split()[-1]
        info["data_root_mount"] = mount
        di = subprocess.run(["diskutil", "info", mount], capture_output=True, text=True)
        for line in di.stdout.splitlines():
            if "File System Personality" in line:
                info["data_root_filesystem"] = line.split(":", 1)[1].strip()
    info["free_gb_data_root"] = round(shutil.disk_usage(dp.root).free / 1e9, 1)
    info["free_gb_repo_disk"] = round(shutil.disk_usage(Path.home()).free / 1e9, 1)
    fs = str(info.get("data_root_filesystem", "")).upper()
    if "FAT32" in fs or fs == "MS-DOS FAT32":
        console.print("[red]Data root is FAT32 (4 GB file limit). Stop.[/red]")
        raise typer.Exit(1)
    with _run("env-check", allow_dirty=True, claim=False) as rm:
        rm.notes = info
    console.print_json(json.dumps(info))


@download_app.command("timetrack")
def download_timetrack(allow_dirty: bool = AllowDirty) -> None:
    """Download TimeTrack via the Kaggle API (credentials from ~/.kaggle or env)."""
    from decision_aware.data import timetrack

    with _run("download timetrack", allow_dirty) as rm:
        timetrack.download(rm)


@download_app.command("alibaba")
def download_alibaba(allow_dirty: bool = AllowDirty) -> None:
    """Download Alibaba v2018 machine_meta and machine_usage only."""
    from decision_aware.data import alibaba

    with _run("download alibaba", allow_dirty) as rm:
        alibaba.download(rm)


@ingest_app.command("timetrack")
def ingest_timetrack(allow_dirty: bool = AllowDirty, force: bool = Force) -> None:
    from decision_aware.data import timetrack

    with _run("ingest timetrack", allow_dirty) as rm:
        timetrack.ingest(rm, force=force)


@ingest_app.command("alibaba")
def ingest_alibaba(allow_dirty: bool = AllowDirty, force: bool = Force) -> None:
    from decision_aware.data import alibaba

    with _run("ingest alibaba", allow_dirty) as rm:
        alibaba.ingest(rm, force=force)


@app.command("audit")
def audit(dataset: str, allow_dirty: bool = AllowDirty) -> None:
    """Timeline audit -> docs/reports/<dataset>_timeline_audit.md."""
    from decision_aware.data import pipeline

    with _run(f"audit {_check_dataset(dataset)}", allow_dirty) as rm:
        pipeline.audit(dataset, rm)


@hierarchy_app.command("build")
def hierarchy_build(dataset: str, allow_dirty: bool = AllowDirty) -> None:
    from decision_aware.data import pipeline

    with _run(f"hierarchy build {_check_dataset(dataset)}", allow_dirty) as rm:
        pipeline.hierarchy_build(dataset, rm)


@hierarchy_app.command("verify")
def hierarchy_verify(dataset: str, allow_dirty: bool = AllowDirty) -> None:
    from decision_aware.data import pipeline

    with _run(f"hierarchy verify {_check_dataset(dataset)}", allow_dirty) as rm:
        pipeline.hierarchy_verify(dataset, rm)


@app.command("splits")
def splits(dataset: str, allow_dirty: bool = AllowDirty) -> None:
    from decision_aware.data import pipeline

    with _run(f"splits {_check_dataset(dataset)}", allow_dirty) as rm:
        pipeline.make_splits(dataset, rm)


@app.command("diagnostics")
def diagnostics(dataset: str, allow_dirty: bool = AllowDirty) -> None:
    """Data characterisation + naive diagnostics (outer-train spans only; not results)."""
    from decision_aware.data import pipeline

    with _run(f"diagnostics {_check_dataset(dataset)}", allow_dirty) as rm:
        pipeline.diagnostics(dataset, rm)


@app.command("report")
def report(phase: str, allow_dirty: bool = AllowDirty) -> None:
    """Copy small manifests into docs/reports (the narrative report is written by hand)."""
    if phase != "phase1":
        raise typer.BadParameter("only 'phase1' is available")
    dp = data_paths()
    dest = DOCS_REPORTS / "manifests"
    dest.mkdir(parents=True, exist_ok=True)
    with _run("report phase1", allow_dirty, claim=False) as rm:
        latest: dict[str, Path] = {}
        for p in sorted(dp.manifests.glob("*.json")):
            if p.name.startswith("._"):
                continue
            key = p.stem.split("_", 1)[1]
            latest[key] = p
        for key, p in latest.items():
            if p.stat().st_size < 200_000:
                shutil.copy2(p, dest / f"{key}.json")
        rm.notes["copied"] = sorted(latest)
    console.print(f"copied {len(latest)} manifests to {dest}")


if __name__ == "__main__":
    app()


# ------------------------------------------------------------------------------- Phase 2


@forecast_app.command("bench")
def forecast_bench(
    dataset: str,
    metric: str,
    model: str,
) -> None:
    """Benchmark one family on fold 1 (representative node subset); writes JSON to
    artifacts/bench/. Run each family in its own process."""
    from decision_aware.models.bench import run_bench

    res = run_bench(_check_dataset(dataset), metric, model)
    console.print(
        {
            k: res.get(k)
            for k in (
                "model",
                "fit_seconds",
                "predict_seconds",
                "projected_hours",
                "device",
                "skipped",
            )
        }
    )


@forecast_app.command("bench-report")
def forecast_bench_report() -> None:
    """Aggregate benchmark JSONs into docs/reports/PHASE2_RUNTIME.md and evaluate the gate."""
    from decision_aware.models.bench import write_report

    r = write_report()
    console.print(f"total {r['total']:.2f} h; gate {'PASSED' if r['gate_ok'] else 'EXCEEDED'}")


@forecast_app.command("run")
def forecast_run(
    dataset: str,
    metric: str = typer.Option(..., help="metric (e.g. cpu)"),
    model: str = typer.Option(..., help="model family name"),
    folds: str = typer.Option("all", help="comma-separated fold numbers or 'all'"),
    seeds: str = typer.Option("config", help="comma-separated seeds or 'config'"),
    variant: str = typer.Option("prereg_v1.0", help="store variant (prereg_v1.0 | prereg_v1.1)"),
    force: bool = Force,
    allow_dirty: bool = AllowDirty,
) -> None:
    """Fit + forecast val/test for every requested partition (resumable: partitions whose
    manifest matches the current config hash are skipped)."""
    import time as _time

    from decision_aware.models.data import n_folds
    from decision_aware.models.registry import applicable, seeds_of
    from decision_aware.models.runner import run_partition

    ds = _check_dataset(dataset)
    if not applicable(model, ds, metric):
        console.print(f"{model} not applicable to {ds}/{metric}; nothing to do")
        return
    ks = list(range(1, n_folds(ds) + 1)) if folds == "all" else [int(x) for x in folds.split(",")]
    ss = seeds_of(model) if seeds == "config" else [int(x) for x in seeds.split(",")]
    for k in ks:
        for s in ss:
            t0 = _time.time()
            res = run_partition(
                ds, metric, model, k, s, force=force, allow_dirty=allow_dirty, variant=variant
            )
            tag = "skip" if res.get("skipped") else f"{_time.time() - t0:.0f}s"
            console.print(
                f"{ds}/{metric}/{model}/{variant} fold {k} seed {s}: {tag} {res.get('chosen', '')}"
            )


@forecast_app.command("check")
def forecast_check() -> None:
    """Completeness of the forecast store: expected vs present partitions and row counts."""
    from decision_aware.models.completeness import check_store

    check_store(write=True)


@forecast_app.command("migrate-variants")
def forecast_migrate_variants() -> None:
    """One-off (D-029): move v1.0 partitions under ``variant=prereg_v1.0/``. Idempotent."""
    from decision_aware.models.store import migrate_to_variants

    console.print(f"moved {migrate_to_variants()} fold directories")


@forecast_app.command("amend-plan")
def forecast_amend_plan() -> None:
    """Amendment v1.1 A2/A3: compute rule triggers from v1.0 manifests, write
    PHASE3_RERUN_PLAN.md, and fail if configs/models.yaml disagrees with the rules."""
    from decision_aware.models.amend import check_config, plan, write_report

    p = plan()
    write_report(p)
    errs = check_config(p)
    for e in errs:
        console.print(f"[red]{e}[/red]")
    if errs:
        raise typer.Exit(1)
    console.print("amendment cells match the rules")


@forecast_app.command("hyperparams")
def forecast_hyperparams() -> None:
    """Write PHASE2_HYPERPARAMS.md from the validation choices stored in partition manifests."""
    from decision_aware.models.hyperparams import write_report

    write_report()


reconcile_app = typer.Typer(help="Phase 3 reconciliation layer.")
app.add_typer(reconcile_app, name="reconcile")


@reconcile_app.command("crosscheck")
def reconcile_crosscheck(n: int = typer.Option(50, help="cells per dataset")) -> None:
    """B3: compare OLS/WLS/MinT-shrink with hierarchicalforecast on sampled real cells."""
    from decision_aware.reconcile.crosscheck import run, write_report

    df = run(n)
    write_report(df)
    console.print(f"{int(df.ok.sum())}/{len(df)} agree; worst {df.max_rel_diff.max():.2e}")
    if not df.ok.all():
        raise typer.Exit(1)


@reconcile_app.command("bench")
def reconcile_bench() -> None:
    """B4: time every method on D2 (fold 1) and project the full run."""
    from decision_aware.reconcile.bench import run, write_report

    r = write_report(run())
    console.print(r)


@reconcile_app.command("run")
def reconcile_run(
    dataset: str = typer.Option("all"),
    metric: str = typer.Option("all"),
    model: str = typer.Option("all"),
    variant: str = typer.Option("all"),
    folds: str = typer.Option("all"),
    force: bool = Force,
    allow_dirty: bool = AllowDirty,
) -> None:
    """C1: reconcile every requested complete base partition (resumable)."""
    import time as _time

    from decision_aware.models.completeness import check_store
    from decision_aware.reconcile.runner import run_partition

    st = check_store()
    sel = st[st.ok]
    for col, val in (("dataset", dataset), ("metric", metric), ("model", model),
                     ("variant", variant)):  # fmt: skip
        if val != "all":
            sel = sel[sel[col].isin(val.split(","))]
    if folds != "all":
        sel = sel[sel.fold.isin([int(x) for x in folds.split(",")])]
    for r in sel.itertuples():
        t0 = _time.time()
        res = run_partition(
            r.dataset, r.metric, r.model, r.variant, r.fold, r.seed, force, allow_dirty
        )
        tag = "skip" if res.get("skipped") else f"{_time.time() - t0:.0f}s"
        console.print(f"{r.dataset}/{r.metric}/{r.model}/{r.variant} f{r.fold} s{r.seed}: {tag}")


@reconcile_app.command("check")
def reconcile_check() -> None:
    """C1 completeness: expected vs present reconciliation partitions; not-estimable cells."""
    from decision_aware.eval.phase3 import inventory

    inv = inventory()
    console.print(f"{int(inv.present.sum())}/{len(inv)} reconciliation partitions present")


@reconcile_app.command("eval")
def reconcile_eval() -> None:
    """C2-C4: Phase 3 metrics, statistics, analyses and figures."""
    from decision_aware.eval.phase3 import run

    out = run()
    console.print(f"figures: {out['figures']}")


@reconcile_app.command("tables")
def reconcile_tables() -> None:
    """C5: write PHASE3_TABLES.md from the Phase 3 evaluation outputs."""
    from decision_aware.eval.phase3_tables import write

    write()
    console.print("wrote PHASE3_TABLES.md")


@app.command("eval")
def eval_phase2(force: bool = Force) -> None:
    """Phase 2 evaluation of independent base forecasts (metrics, DM, MCS, figures)."""
    from decision_aware.eval.phase2 import run

    run(force)


decision_app = typer.Typer(help="Phase 4 decision layer.")
app.add_typer(decision_app, name="decision")

try:  # the paper tooling is kept locally, not in the public repository
    from decision_aware.paper.cli import paper_app
except ModuleNotFoundError:
    paper_app = None
if paper_app is not None:
    app.add_typer(paper_app, name="paper")


@app.command("revision")
def revision() -> None:
    """Post-hoc, descriptive analyses A1–A11 from stored outputs (D-058) → artifacts/revision."""
    from decision_aware.eval.revision import run

    res = run()
    for name, d in res.items():
        typer.echo(f"{name}: {len(d)} rows")


@app.command("reproduce")
def reproduce(
    stage: str = typer.Option(None, "--stage", help="run only this stage"),
    start: str = typer.Option(None, "--from", help="first stage"),
    stop: str = typer.Option(None, "--to", help="last stage"),
    smoke: bool = typer.Option(False, "--smoke", help="Phase 6 B2 smoke subset (≈ 1 h on M3)"),
    smoke_root: str = typer.Option(None, help="scratch data root for --smoke"),
    synthetic: bool = typer.Option(False, help="synthetic smoke (no data; the CI variant)"),
    compare_only: bool = typer.Option(False, help="--smoke: compare an existing smoke run"),
    dry_run: bool = typer.Option(False, help="report stage status only"),
    force: bool = Force,
    allow_dirty: bool = AllowDirty,
) -> None:
    """Rebuild the results stage by stage (data → splits → forecast → reconcile → decision →
    pcr → select → eval → paper), skipping stages whose outputs match release/MANIFEST.sha256."""
    from decision_aware.manifest import git_state

    if synthetic:
        from decision_aware.reproduce import synthetic as syn

        res = syn.run()
        for k, v in res["checks"].items():
            console.print(f"{'[green]PASS' if v else '[red]FAIL'}[/] {k}")
        console.print(
            f"candidates {res['candidates']}, cells {res['cells']}, digest {res['digest']}"
        )
        if not all(res["checks"].values()):
            raise typer.Exit(1)
        return
    if git_state()[1] and not allow_dirty and not dry_run:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    if smoke:
        from decision_aware.reproduce import smoke as sm
        from decision_aware.settings import DOCS_REPORTS

        res = sm.run(Path(smoke_root) if smoke_root else None, allow_dirty, compare_only)
        verdict = sm.write_report(res, DOCS_REPORTS / "SMOKE_REPRODUCTION.md")
        for k, v in verdict.items():
            console.print(f"{'[green]PASS' if v else '[red]FAIL'}[/] {k}")
        if not all(verdict.values()):
            raise typer.Exit(1)
        return
    from decision_aware.reproduce.stages import STAGES, run

    for s in (stage, start, stop):
        if s and s not in STAGES:
            raise typer.BadParameter(f"stage must be one of {STAGES}")
    run(stage, start, stop, allow_dirty, force, dry_run, log=console.print)


@app.command("release")
def release_build(workers: int = typer.Option(6, help="hashing threads")) -> None:
    """Stage the results archive in release/ and write release/MANIFEST.sha256 + SIZES.md
    (nothing is uploaded; raw data and large stores are listed by hash only)."""
    from decision_aware.release import build

    console.print(build(workers))


@decision_app.command("bench")
def decision_bench() -> None:
    """B3: run every base model (seed 0) on D2 CPU fold 1 and D1 CPU fold 1; project."""
    from decision_aware.decision.bench import bench, project, write_report

    meas = bench([("alibaba2018", "cpu", 1), ("timetrack", "cpu", 1)])
    tab, hours, gb = project(meas)
    console.print(write_report(meas, tab, hours, gb))
    console.print(f"projected {hours:.2f} h, {gb:.1f} GB")


@decision_app.command("pcr-bench")
def decision_pcr_bench() -> None:
    """Phase 5 B3: PCR on every D2 CPU fold-1 partition and D1 CPU fold 1; project; gate."""
    from decision_aware.decision.pcr_bench import bench, project, write_report

    meas = bench()
    tab, hours, gb = project(meas)
    console.print(write_report(meas, tab, hours, gb))
    console.print(f"projected {hours:.2f} h, {gb:.1f} GB")


@decision_app.command("run")
def decision_run(
    dataset: str = typer.Option("all"),
    metric: str = typer.Option("all"),
    model: str = typer.Option("all"),
    force: bool = Force,
    allow_dirty: bool = AllowDirty,
) -> None:
    """C1: decision layer for every expected base partition and the static profiles
    (resumable; content-hash keyed)."""
    import time

    from decision_aware.decision import runner as dr
    from decision_aware.eval.phase4 import inventory

    inv = inventory()
    for k, v in (("dataset", dataset), ("metric", metric), ("model", model)):
        if v != "all":
            inv = inv[inv[k] == v]
    for _, e in inv.iterrows():
        t0 = time.time()
        if e.model == "static":
            r = dr.run_static(e.dataset, e.metric, int(e.fold), force, allow_dirty)
        else:
            r = dr.run_partition(e.dataset, e.metric, e.model, e.variant, int(e.fold),
                                 int(e.seed), force, allow_dirty)  # fmt: skip
        tag = "cached" if r.get("skipped") else f"{time.time() - t0:.0f}s"
        console.print(f"{e.dataset}/{e.metric}/{e.model}/{e.variant} f{e.fold} s{e.seed}: {tag}")


def _pcr_job(a: tuple) -> str:
    import time

    from decision_aware.decision import pcr

    t0 = time.time()
    r = pcr.run_partition(*a)
    tag = "cached" if r.get("skipped") else f"{time.time() - t0:.0f}s"
    return f"{'/'.join(map(str, a[:6]))}: {tag}"


@decision_app.command("pcr-run")
def decision_pcr_run(
    dataset: str = typer.Option("all"),
    metric: str = typer.Option("all"),
    workers: int = typer.Option(4),
    force: bool = Force,
    allow_dirty: bool = AllowDirty,
) -> None:
    """Phase 5 C1: PCR for every base partition of the primary and v1.0 sets (resumable;
    content-hash keyed; D2 first)."""
    from concurrent.futures import ProcessPoolExecutor

    from decision_aware.decision.pcr_bench import jobs
    from decision_aware.manifest import git_state

    if git_state()[1] and not allow_dirty:
        raise typer.BadParameter("PCR runs are claim-generating: commit first")
    inv = jobs()
    for k, v in (("dataset", dataset), ("metric", metric)):
        if v != "all":
            inv = inv[inv[k] == v]
    inv = inv.sort_values("dataset")  # alibaba2018 (slow) first
    args = [(r.dataset, r.metric, r.model, r.variant, int(r.fold), int(r.seed), force,
             allow_dirty) for _, r in inv.iterrows()]  # fmt: skip
    with ProcessPoolExecutor(workers) as ex:
        for i, msg in enumerate(ex.map(_pcr_job, args), 1):
            console.print(f"[{i}/{len(args)}] {msg}")


@decision_app.command("pcr-check")
def decision_pcr_check() -> None:
    """Phase 5 C1: PCR completeness, commits, coherence and endpoint checks (D-042)."""
    import json
    from collections import Counter

    from decision_aware.decision.pcr import D042_DISCONTINUITY, D042_TOL
    from decision_aware.select.build import pcr_inventory

    inv = pcr_inventory()
    console.print(f"{int(inv.pcr_present.sum())}/{len(inv)} PCR partitions present")
    pres = inv[inv.pcr_present]
    mans = [json.loads((Path(d) / "manifest.json").read_text()) for d in pres.pcr_dir]
    if not mans:
        raise typer.Exit(1)
    inc = max(m["max_reservation_incoherence"] for m in mans)
    commits = dict(Counter(m["git_commit"][:7] for m in mans))
    dirty = sum(bool(m["git_dirty"]) for m in mans)
    console.print(f"commits {commits}; dirty {dirty}; max incoherence {inc:.1e}")
    # cost endpoints per partition × (endpoint, method): > 1e-10 fails unless it is M-TD within
    # the D-042 tolerance or in a listed discontinuity partition; every exceedance is printed.
    # Violation-count differences are reported, not gated (ties, D-042).
    bad = inc > 1e-8 or not inv.pcr_present.all()
    worst: dict[str, float] = {}
    vio: dict[str, float] = {}
    n_tol = n_disc = 0
    for (_, r), m in zip(pres.iterrows(), mans, strict=True):
        pk = (r.dataset, r.metric, r.model, r.variant, int(r.fold), int(r.seed))
        for k, bm in m["endpoint_by_method"].items():
            for meth, v in bm.items():
                v = v or 0.0
                worst[k] = max(worst.get(k, 0.0), v)
                if v <= 1e-10:
                    continue
                if k == "m_td" and pk in D042_DISCONTINUITY:
                    tag, n_disc = "D-042 allocation discontinuity", n_disc + 1
                elif k == "m_td" and v <= D042_TOL:
                    tag, n_tol = "D-042 tolerance", n_tol + 1
                else:
                    tag, bad = "FAIL", True
                console.print(f"{'/'.join(map(str, pk))} {k} {meth}: {v:.2e} ({tag})")
        for k, v in (m.get("endpoint_viol_max_rel_diff") or {}).items():
            vio[k] = max(vio.get(k, 0.0), v or 0.0)
    console.print(f"D-042 exceptions: {n_tol} within tolerance, {n_disc} discontinuity")
    for k in sorted(worst):
        vc = vio.get(k, 0.0)
        console.print(f"endpoint {k}: max cost rel diff {worst[k]:.2e}; violation-count {vc:.2e}")
    if bad:
        raise typer.Exit(1)


@decision_app.command("check")
def decision_check() -> None:
    """C1 completeness: expected vs present decision partitions, commit and coherence."""
    from decision_aware.eval.phase4 import inventory

    inv = inventory()
    ok = inv.present
    console.print(f"{int(ok.sum())}/{len(inv)} decision partitions present")
    commits = inv[ok].git_commit.value_counts().to_dict()
    dirty = int(inv[ok].git_dirty.fillna(False).sum())
    worst = inv[ok].max_res_incoh.max()
    console.print(f"commits: {commits}; dirty: {dirty}; max coherent-reservation incoherence "
                  f"{worst:.2e}")  # fmt: skip
    if not ok.all():
        console.print(inv[~ok][["dataset", "metric", "model", "variant", "fold", "seed"]])
        raise typer.Exit(1)


@decision_app.command("eval")
def decision_eval() -> None:
    """C2-C4: decision metrics, F-DEC1-3, MCS, agreement, analyses and figures."""
    from decision_aware.eval.phase4 import run

    outs = run()
    console.print(f"figures: {outs['figures']}")


@decision_app.command("pcr-eval")
def decision_pcr_eval(
    rebuild: bool = typer.Option(False, "--rebuild", help="rebuild the candidate level tables"),
    only: str = typer.Option("", "--only", help="'directions': recompute F7 tables only"),
    allow_dirty: bool = AllowDirty,
) -> None:
    """Phase 5 C1-C3: selector, comparators, F-PCR, F-SEL, MCS, directions, analyses, figures."""
    from decision_aware.eval.phase5 import refresh_directions, run
    from decision_aware.manifest import git_state

    if git_state()[1] and not allow_dirty:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    if only == "directions":
        console.print(refresh_directions().to_string())
        return
    if only:
        raise typer.BadParameter("--only accepts 'directions'")
    outs = run(rebuild)
    console.print(f"figures: {outs['figures']}")


@decision_app.command("pcr-followup")
def decision_pcr_followup(
    margins: bool = typer.Option(True, "--margins/--no-margins", help="recompute margin pass"),
    workers: int = typer.Option(4),
    allow_dirty: bool = AllowDirty,
) -> None:
    """Phase 5 follow-up (descriptive): c2 tables, D-044 conditioning, quantile
    non-additivity, rule-table stability."""
    from decision_aware.eval.phase5_followup import run
    from decision_aware.manifest import git_state

    if git_state()[1] and not allow_dirty:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    outs = run(margins, workers)
    console.print(f"follow-up outputs: {sorted(outs)}")


@decision_app.command("pcr-tables")
def decision_pcr_tables() -> None:
    """Phase 5: PHASE5_TABLES.md from the phase5_* evaluation outputs."""
    from decision_aware.eval.phase3 import eval_dir
    from decision_aware.eval.phase5_tables import write

    console.print(write(eval_dir()))


@decision_app.command("capacity")
def decision_capacity(
    workers: int = typer.Option(4, help="parallel partitions"),
    allow_dirty: bool = typer.Option(False, "--allow-dirty"),
) -> None:
    """Phase 4 follow-up: D2 capacity exceedances per route (point forecast vs margin)."""
    from decision_aware.eval import phase4_capacity
    from decision_aware.manifest import git_state

    commit, dirty = git_state()
    if dirty and not allow_dirty:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    out = phase4_capacity.run(workers)
    f = out["capacity_flagged"]
    console.print(f"commit {commit[:7]}; check rows {len(out['capacity_check'])} all equal; "
                  f"routes flagged (> 5 % at any level): "
                  f"{f.groupby(['metric', 'model', 'method', 'policy']).ngroups}")  # fmt: skip


@decision_app.command("check2")
def decision_check2(
    workers: int = typer.Option(4, help="parallel partitions"),
    allow_dirty: bool = typer.Option(False, "--allow-dirty"),
) -> None:
    """PHASE4_CHECK2 (D-040): residual-consistent M-TD for incoherent routes; C4.1 coherent-only."""
    from decision_aware.eval import phase4_check2
    from decision_aware.manifest import git_state

    commit, dirty = git_state()
    if dirty and not allow_dirty:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    out = phase4_check2.run(workers)
    c41 = phase4_check2.coherent_c41()
    par = c41[c41.level != "machine"]
    console.print(f"commit {commit[:7]}; variant rows {len(out['check2_routes'])}; C4.1 parent "
                  f"cells policy > recon: all {int(par.policy_larger_all.sum())}/{len(par)}, "
                  f"coherent {int(par.policy_larger_coherent.sum())}/{len(par)}")  # fmt: skip


@decision_app.command("tables")
def decision_tables() -> None:
    """C5: write PHASE4_TABLES.md from the Phase 4 evaluation outputs."""
    from decision_aware.eval.phase3 import eval_dir
    from decision_aware.eval.phase4_tables import write

    console.print(write(eval_dir()))
