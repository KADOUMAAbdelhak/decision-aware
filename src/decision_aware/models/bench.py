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
