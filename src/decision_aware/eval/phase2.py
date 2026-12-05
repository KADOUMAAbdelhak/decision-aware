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

from decision_aware.eval.cache import cached, input_key, write_output
from decision_aware.eval.metrics import summarise_partition
from decision_aware.eval.stats import block_length, dm_hln, holm, mcs
from decision_aware.models.completeness import check_store
from decision_aware.models.store import V10, forecasts_root, partition_dir
from decision_aware.settings import DOCS_FIGURES, data_paths

CLASSICAL = ["persistence", "snaive", "ets", "arima"]
NEURAL = ["dlinear", "patchtst", "itransformer"]
LEVEL_ORDER = {"cluster": 0, "domain": 1, "machine": 2}


def eval_dir() -> Path:
    d = data_paths().artifacts / "eval"
    d.mkdir(parents=True, exist_ok=True)
    return d


def evaluate_store(
    force: bool = False, variants: tuple[str, ...] = (V10,), prefix: str = "phase2"
) -> dict[str, pd.DataFrame]:
    """Per-partition metrics for every complete partition of the given variants. Cached per
    partition on the SHA-256 of its forecast file (C11); outputs carry content-hash manifests."""
    cache = eval_dir() / "partitions"
    st = check_store(variants=variants)
    parts: dict[str, list[pd.DataFrame]] = {"nodes": [], "coherence": [], "origin_loss": []}
    inputs: dict[str, str] = {}
    for r in st[st.ok].itertuples():
        d = partition_dir(r.dataset, r.metric, r.model, r.fold, r.seed, r.variant)
        part = d / "part.parquet"
        stem = cache / f"{r.dataset}__{r.metric}__{r.model}__{r.variant}__{r.fold}__{r.seed}"

        def compute(r=r, part=part) -> dict[str, pd.DataFrame]:
            df = pd.read_parquet(part)
            return summarise_partition(r.dataset, r.metric, r.model, r.fold, r.seed, df)

        res, _ = cached(stem, [part], compute, list(parts), force=force)
        for k in parts:
            parts[k].append(res[k].assign(variant=r.variant))
        inputs[str(part.relative_to(forecasts_root()))] = input_key([part])
    out = {k: pd.concat(v, ignore_index=True) for k, v in parts.items() if v}
    for k, v in out.items():
        write_output(v, eval_dir() / f"{prefix}_{k}.parquet", inputs)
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
    src = {
        f"phase2_{k}.parquet": json.loads((eval_dir() / f"phase2_{k}.manifest.json").read_text())[
            "sha256"
        ]
        for k in ("nodes", "origin_loss")
    }
    for k, v in (("mase_table", t), ("dm", dm), ("mcs", mc)):
        write_output(v, eval_dir() / f"phase2_{k}.parquet", src)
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
