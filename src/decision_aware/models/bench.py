"""Runtime benchmark (Phase 2 gate B3) and projection to the full run.

Fold 1 of each dataset × metric on a representative node subset (D1: all nodes; D2: the
cluster, 2 domains and 20 machines of those domains), seed 0, validation + test forecasts.
Projection to the full run:

* fit time × node ratio × Σ_k (train length_k / train length_1) for families whose fitting
  cost grows with the training length (ETS, ARIMA, Ridge, LightGBM); neural (fixed step
  budget) and zero-shot families: fit time × node ratio × n_folds;
* predict time × node ratio × n_folds;
* × number of seeds.

Node scaling is linear (exact for local models and Chronos, approximate for global models
and iTransformer, whose cost also depends on the number of series through batch content).
"""

from __future__ import annotations

import json
import resource
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from decision_aware.manifest import git_state
from decision_aware.models.data import FoldData, load_fold
from decision_aware.models.registry import applicable, family_config, model_classes, seeds_of
from decision_aware.models.runner import peak_rss_mb
from decision_aware.settings import data_paths

LENGTH_SCALED = {"ets", "arima", "ridge", "lgbm_local", "lgbm_global"}


def bench_dir() -> Path:
    d = data_paths().artifacts / "bench"
    d.mkdir(parents=True, exist_ok=True)
    return d


def subset_nodes(fd: FoldData) -> list[int]:
    v = fd.full
    if v.dataset != "alibaba2018":
        return list(range(v.n_nodes))
    spec = fd.spec
    dom_of = spec.levels["domain"]
    doms = sorted({d for d in dom_of.values()})
    sizes = {d: sum(1 for m in dom_of if dom_of[m] == d) for d in doms}
    big = [d for d in doms if sizes[d] >= 10][:2]
    machines = [m for d in big for m in sorted(m for m in dom_of if dom_of[m] == d)[:10]]
    want = ["cluster", *big, *machines]
    idx = [v.nodes.index(n) for n in want]
    return idx


def subset_fold(fd: FoldData, idx: list[int]) -> FoldData:
    sub = FoldData(
        full=fd.full.select(idx),
        spec=fd.spec,
        fold=fd.fold,
        leads=fd.leads,
        context=fd.context,
        splits_sha=fd.splits_sha,
    )
    return sub


def train_lengths(ds: str, metric: str) -> list[int]:
    sp = json.loads((data_paths().processed / ds / "splits.json").read_text())
    return [f["train"]["n_steps"] for f in sp["folds"]]


def run_bench(ds: str, metric: str, model: str) -> dict[str, Any]:
    if not applicable(model, ds, metric):
        return {"skipped": "not applicable"}
    fd = load_fold(ds, metric, 1)
    idx = subset_nodes(fd)
    sub = subset_fold(fd, idx)
    cfg = family_config(model, fd.full.dt, fd.leads)
    mdl = model_classes()[model]()
    t0 = time.time()
    mdl.fit(sub.train, sub.val, cfg, 0)
    t_fit = time.time() - t0
    t_pred = 0.0
    for split in ("val", "test"):
        hist = sub.history_for(split)
        t1 = time.time()
        arr = mdl.predict_array(hist, hist.origins, fd.leads)
        t_pred += time.time() - t1
        if not np.isfinite(arr).all():
            raise RuntimeError(f"{model}: non-finite forecasts in benchmark")
    lens = train_lengths(ds, metric)
    n_full, n_sub = fd.full.n_nodes, len(idx)
    ratio = n_full / n_sub
    seeds = len(seeds_of(model))
    fold_factor = sum(L / lens[0] for L in lens) if model in LENGTH_SCALED else len(lens)
    proj_fit = t_fit * ratio * fold_factor * seeds
    proj_pred = t_pred * ratio * len(lens) * seeds
    commit, dirty = git_state()
    res = {
        "dataset": ds,
        "metric": metric,
        "model": model,
        "n_nodes_subset": n_sub,
        "n_nodes_full": n_full,
        "n_folds": len(lens),
        "seeds": seeds,
        "fit_seconds": t_fit,
        "predict_seconds": t_pred,
        "fold_factor": fold_factor,
        "projected_hours": (proj_fit + proj_pred) / 3600,
        "projected_fit_hours": proj_fit / 3600,
        "projected_predict_hours": proj_pred / 3600,
        "peak_rss_mb": peak_rss_mb(),
        "device": getattr(mdl, "device", "cpu"),
        "chosen": mdl.chosen,
        "info": {k: v for k, v in mdl.info.items() if k != "val_curve"},
        "git_commit": commit,
        "git_dirty": dirty,
        "finished_utc": datetime.now(UTC).isoformat(),
        "maxrss_raw": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    out = bench_dir() / f"{ds}__{metric}__{model}.json"
    out.write_text(json.dumps(res, indent=2, default=str))
    return res


GATE_FAMILY_H = 8.0
GATE_TOTAL_H = 30.0


def write_report() -> dict[str, Any]:
    import pandas as pd

    from decision_aware.settings import DOCS_REPORTS

    rows = [json.loads(p.read_text()) for p in sorted(bench_dir().glob("*__*__*.json"))]
    df = pd.DataFrame([r for r in rows if "projected_hours" in r])
    df["peak_rss_gb"] = df.peak_rss_mb.map(lambda d: max(d["self"], d["children"]) / 1024)
    # Univariate global neural models train with a fixed step budget whatever the number of
    # series; only validation checks grow with the node count. Lower bound: fit not scaled.
    ratio = df.n_nodes_full / df.n_nodes_subset
    uni = df.model.isin(["dlinear", "patchtst"])
    low_fit = df.fit_seconds * df.fold_factor * df.seeds
    df["projected_hours_low"] = df.projected_hours
    df.loc[uni, "projected_hours_low"] = (
        (low_fit + df.predict_seconds * ratio * df.n_folds * df.seeds) / 3600
    )[uni]
    fam = (
        df.groupby("model")
        .agg(
            projected_hours=("projected_hours", "sum"),
            projected_hours_low=("projected_hours_low", "sum"),
            peak_rss_gb=("peak_rss_gb", "max"),
            device=("device", "first"),
        )
        .reset_index()
    )
    fam = fam.sort_values("projected_hours", ascending=False)
    total = float(fam.projected_hours.sum())
    total_low = float(fam.projected_hours_low.sum())
    over = fam[fam.projected_hours > GATE_FAMILY_H]
    gate_ok = over.empty and total <= GATE_TOTAL_H
    detail = df[
        [
            "dataset",
            "metric",
            "model",
            "n_nodes_subset",
            "n_nodes_full",
            "n_folds",
            "seeds",
            "fit_seconds",
            "predict_seconds",
            "fold_factor",
            "projected_hours",
            "peak_rss_gb",
            "device",
        ]
    ].copy()
    lines = [
        "# Phase 2 runtime benchmark and gate (B3)",
        "",
        "Benchmark: fold 1 of every dataset × metric, seed 0, fit + validation and test "
        "forecasts on a representative node subset (D1: all 8 nodes; D2: cluster + 2 domains "
        "+ 20 machines of those domains = 23 of 220 nodes). Machine: Apple M3, 8 cores, "
        "24 GB, on power. Projection method in `src/decision_aware/models/bench.py`: fit "
        "time × node ratio × Σ_k(train length_k / train length_1) for ETS, ARIMA, Ridge and "
        "LightGBM; × number of folds for neural (fixed step budget) and Chronos; prediction "
        "time × node ratio × folds; × seeds. Node scaling is exact for local models and "
        "Chronos, approximate for global LightGBM and iTransformer. Peak memory = max RSS of "
        "the benchmark process or its workers.",
        "",
        f"**Gate:** any family > {GATE_FAMILY_H:g} h or total > {GATE_TOTAL_H:g} h → stop. "
        f"Projected total **{total:.2f} h**; largest family "
        f"{fam.iloc[0].model} {fam.iloc[0].projected_hours:.2f} h → "
        f"**{'PASSED' if gate_ok else 'EXCEEDED'}**. Lower bound (fit of DLinear/PatchTST "
        f"not scaled by the D2 node ratio): total **{total_low:.2f} h**.",
        "",
        "## Per family (projected full run: all folds, nodes, seeds, val + test origins)",
        "",
        fam.round(3).to_markdown(index=False),
        "",
        "## Per dataset × metric × family (fold-1 benchmark)",
        "",
        detail.round(3).to_markdown(index=False),
        "",
    ]
    (DOCS_REPORTS / "PHASE2_RUNTIME.md").write_text("\n".join(lines))
    return {"gate_ok": gate_ok, "total": total, "total_low": total_low, "families": fam}
