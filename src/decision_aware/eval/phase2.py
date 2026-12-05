"""Phase 2 evaluation pipeline: store -> per-partition metrics -> tables, figures, DM/MCS.

Independent base forecasts only. Test-split statistics; validation used only to choose the
"best classical" reference and the bootstrap block length (prereg v1.0 §11).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from decision_aware.eval.metrics import summarise_partition
from decision_aware.eval.stats import block_length, dm_hln, holm, mcs
from decision_aware.models.completeness import check_store
from decision_aware.models.store import partition_dir
from decision_aware.settings import DOCS_FIGURES, data_paths

CLASSICAL = ["persistence", "snaive", "ets", "arima"]
NEURAL = ["dlinear", "patchtst", "itransformer"]
LEVEL_ORDER = {"cluster": 0, "domain": 1, "machine": 2}


def eval_dir() -> Path:
    d = data_paths().artifacts / "eval"
    d.mkdir(parents=True, exist_ok=True)
    return d


def evaluate_store(force: bool = False) -> dict[str, pd.DataFrame]:
    """Per-partition metrics for every complete partition (cached per partition by its
    config hash)."""
    cache = eval_dir() / "partitions"
    cache.mkdir(exist_ok=True)
    st = check_store()
    parts: dict[str, list[pd.DataFrame]] = {"nodes": [], "coherence": [], "origin_loss": []}
    for r in st[st.ok].itertuples():
        d = partition_dir(r.dataset, r.metric, r.model, r.fold, r.seed, r.variant)
        man = json.loads((d / "manifest.json").read_text())
        # config hash + finish time: a forced re-run (e.g. D-028) invalidates the cache
        h = f"{man['config_hash']}:{man.get('finished_utc', '')}"
        stem = f"{r.dataset}__{r.metric}__{r.model}__{r.fold}__{r.seed}"
        paths = {k: cache / f"{stem}__{k}.parquet" for k in parts}
        stamp = cache / f"{stem}.hash"
        if force or not (
            stamp.exists() and stamp.read_text() == h and all(p.exists() for p in paths.values())
        ):
            df = pd.read_parquet(d / "part.parquet")
            res = summarise_partition(r.dataset, r.metric, r.model, r.fold, r.seed, df)
            for k, p in paths.items():
                res[k].to_parquet(p)
            stamp.write_text(h)
        for k, p in paths.items():
            parts[k].append(pd.read_parquet(p))
    out = {k: pd.concat(v, ignore_index=True) for k, v in parts.items() if v}
    for k, v in out.items():
        v.to_parquet(eval_dir() / f"phase2_{k}.parquet")
    return out


# ----------------------------------------------------------------------------- tables


def level_mase(nodes: pd.DataFrame, split: str = "test", col: str = "mase") -> pd.DataFrame:
    """Level metric per (ds, metric, model, fold, seed, level, lead) = mean over nodes."""
    n = nodes[nodes.split == split]
    return n.groupby(
        ["dataset", "metric", "model", "fold", "seed", "level", "lead"], as_index=False
    )[col].mean()


def model_table(nodes: pd.DataFrame, split: str = "test", col: str = "mase") -> pd.DataFrame:
    """Mean over folds and seeds; seed std of the fold-mean (neural)."""
    lm = level_mase(nodes, split, col)
    fm = lm.groupby(["dataset", "metric", "model", "seed", "level", "lead"], as_index=False)[
        col
    ].mean()
    t = (
        fm.groupby(["dataset", "metric", "model", "level", "lead"])
        .agg(mean=(col, "mean"), seed_std=(col, "std"), n_seeds=(col, "size"))
        .reset_index()
    )
    return t


def best_classical(nodes: pd.DataFrame) -> pd.DataFrame:
    """Per (ds, metric, level, lead): classical model with the lowest VALIDATION MASE."""
    t = model_table(nodes, "val")
    t = t[t.model.isin(CLASSICAL)]
    idx = t.groupby(["dataset", "metric", "level", "lead"])["mean"].idxmin()
    return t.loc[idx, ["dataset", "metric", "level", "lead", "model"]].rename(
        columns={"model": "best_classical"}
    )


def origin_series(ol: pd.DataFrame, split: str) -> pd.DataFrame:
    """Per-origin scaled loss, seed-averaged, folds pooled in time order."""
    o = ol[ol.split == split]
    o = o.groupby(
        ["dataset", "metric", "model", "level", "lead", "fold", "origin_idx"], as_index=False
    ).agg(origin_ts=("origin_ts", "first"), loss=("loss", "mean"))
    return o


def statistics(
    nodes: pd.DataFrame, ol: pd.DataFrame, max_lead: dict[str, int]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    test = origin_series(ol, "test")
    val = origin_series(ol, "val")
    bc = best_classical(nodes)
    dm_rows, mcs_rows = [], []
    for (ds, m, lvl, h), g in test.groupby(["dataset", "metric", "level", "lead"]):
        W = g.pivot_table(index=["fold", "origin_idx"], columns="model", values="loss")
        W = W.dropna(axis=1, how="any").sort_index()
        gv = val[(val.dataset == ds) & (val.metric == m) & (val.level == lvl) & (val.lead == h)]
        V = gv.pivot_table(index=["fold", "origin_idx"], columns="model", values="loss")
        V = V.dropna(axis=1, how="any").sort_index()
        diffs = [(V[c] - V["persistence"]).to_numpy() for c in V if c != "persistence"]
        b = block_length(diffs, floor=max_lead[ds])
        ref_bc = bc[(bc.dataset == ds) & (bc.metric == m) & (bc.level == lvl) & (bc.lead == h)][
            "best_classical"
        ].item()
        for ref, fam in (("persistence", "vs_persistence"), (ref_bc, "vs_best_classical")):
            for c in W:
                if c == ref:
                    continue
                s, p = dm_hln((W[c] - W[ref]).to_numpy(), int(h))
                dm_rows.append(
                    {
                        "dataset": ds,
                        "metric": m,
                        "level": lvl,
                        "lead": h,
                        "family": fam,
                        "reference": ref,
                        "model": c,
                        "rel_loss": float(W[c].mean() / W[ref].mean() - 1),
                        "dm": s,
                        "p": p,
                    }
                )
        inc, pv = mcs(W, block=b)
        for c in W:
            mcs_rows.append(
                {
                    "dataset": ds,
                    "metric": m,
                    "level": lvl,
                    "lead": h,
                    "model": c,
                    "in_mcs": c in inc,
                    "mcs_p": float(pv.get(c, np.nan)),
                    "block": b,
                    "n_origins": len(W),
                }
            )
    dm = pd.DataFrame(dm_rows)
    dm["p_holm"] = np.nan
    for _, idx in dm.groupby(["dataset", "metric", "level", "lead", "family"]).groups.items():
        dm.loc[idx, "p_holm"] = holm(dm.loc[idx, "p"]).to_numpy()
    return dm, pd.DataFrame(mcs_rows)


def figure(t: pd.DataFrame, ds: str, metric: str) -> str:
    sub = t[(t.dataset == ds) & (t.metric == metric)]
    levels = sorted(sub.level.unique(), key=lambda x: LEVEL_ORDER.get(x, 9))
    fig, axes = plt.subplots(1, len(levels), figsize=(4.2 * len(levels), 3.2), dpi=90, sharey=False)
    axes = np.atleast_1d(axes)
    for ax, lvl in zip(axes, levels, strict=True):
        for model, g in sub[sub.level == lvl].groupby("model"):
            g = g.sort_values("lead")
            ax.plot(
                g.lead,
                g["mean"],
                marker="o",
                lw=1,
                ms=3,
                label=model,
                ls="--" if model in CLASSICAL else "-",
            )
        ax.set_xscale("log")
        ax.set_title(f"{lvl}", fontsize=9)
        ax.set_xlabel("lead (steps)")
        ax.set_ylabel("test MASE")
    axes[-1].legend(fontsize=6, loc="best")
    fig.suptitle(f"{ds} · {metric} — independent base forecasts", fontsize=9)
    fig.tight_layout()
    DOCS_FIGURES.mkdir(parents=True, exist_ok=True)
    p = DOCS_FIGURES / f"phase2_mase_{ds}_{metric}.png"
    fig.savefig(p)
    plt.close(fig)
    return p.name


def run(force: bool = False) -> dict[str, Any]:
    res = evaluate_store(force)
    nodes, coh, ol = res["nodes"], res["coherence"], res["origin_loss"]
    sp = {
        ds: json.loads((data_paths().processed / ds / "splits.json").read_text())
        for ds in nodes.dataset.unique()
    }
    max_lead = {ds: max(s["leads_steps"].values()) for ds, s in sp.items()}
    t = model_table(nodes)
    dm, mc = statistics(nodes, ol, max_lead)
    for k, v in (("mase_table", t), ("dm", dm), ("mcs", mc)):
        v.to_parquet(eval_dir() / f"phase2_{k}.parquet")
    figs = {
        (ds, m): figure(t, ds, m)
        for ds, m in t[["dataset", "metric"]].drop_duplicates().itertuples(index=False)
    }
    return {
        "nodes": nodes,
        "coherence": coh,
        "origin_loss": ol,
        "mase": t,
        "dm": dm,
        "mcs": mc,
        "figures": figs,
    }
