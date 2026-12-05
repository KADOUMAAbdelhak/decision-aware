"""Accuracy, coherence and peak metrics for independent base forecasts (prereg v1.0 §10).

Scaling (MASE/RMSSE): per series, fold and lead, the outer-train in-sample naive forecast at
the same lead: mean |y_{t+h} − y_t| (and mean squared) over train-block pairs inside one gap
segment with both values observed.
"""

from __future__ import annotations

import itertools
import json
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.data.common import processed_dir
from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.models.data import load_fold

DAY = 86400.0


@lru_cache(maxsize=64)
def fold_scales(ds: str, metric: str, fold: int) -> pd.DataFrame:
    """Per (node, lead): train naive MAE/MSE scales and q90/q95 thresholds."""
    fd = load_fold(ds, metric, fold)
    v, (a, b) = fd.full, fd.train.block
    seg = v.seg[a:b]
    rows = []
    for j, node in enumerate(v.nodes):
        y = v.y[a:b, j]
        q90, q95 = np.nanquantile(y, [0.9, 0.95])
        for h in fd.leads:
            ok = np.isfinite(y[:-h]) & np.isfinite(y[h:]) & (seg[:-h] == seg[h:]) & (seg[:-h] >= 0)
            d = (y[h:] - y[:-h])[ok]
            rows.append(
                {
                    "node_id": node,
                    "lead": h,
                    "scale_mae": float(np.mean(np.abs(d))),
                    "scale_mse": float(np.mean(d**2)),
                    "q90": q90,
                    "q95": q95,
                }
            )
    return pd.DataFrame(rows)


def spec_of(ds: str, metric: str) -> HierarchySpec:
    return HierarchySpec.from_dict(
        json.loads((processed_dir(ds) / f"hierarchy_{metric}.json").read_text())
    )


def parent_children(spec: HierarchySpec) -> dict[str, list[str]]:
    """Each aggregate node -> its children at the next lower level."""
    names = spec.level_names
    out: dict[str, list[str]] = {}
    for upper, lower in itertools.pairwise(names):
        up = spec.levels[upper]
        for b in spec.bottoms:
            child = b if lower == spec.bottom_level else spec.levels[lower][b]
            lst = out.setdefault(up[b], [])
            if child not in lst:
                lst.append(child)
    return out


def node_metrics(df: pd.DataFrame, scales: pd.DataFrame) -> pd.DataFrame:
    """Per (split, node, lead) errors for one partition."""
    d = df.merge(scales, on=["node_id", "lead"], how="left")
    e = d.y_hat - d.y_true
    d = d.assign(ae=e.abs(), se=e**2, e=e)
    g = d.groupby(["split", "level", "node_id", "lead"])
    out = g.agg(
        mae=("ae", "mean"),
        mse=("se", "mean"),
        n=("ae", "size"),
        scale_mae=("scale_mae", "first"),
        scale_mse=("scale_mse", "first"),
        mean_level=("y_true", lambda s: float(np.mean(np.abs(s)))),
    ).reset_index()
    # D-027: a node whose outer-train naive scale is 0 (constant series) has no defined
    # scaled error; it is excluded from MASE/RMSSE (NaN, skipped by level means) only.
    out["mase"] = (out.mae / out.scale_mae).where(out.scale_mae > 0)
    out["rmsse"] = np.sqrt(out.mse / out.scale_mse).where(out.scale_mse > 0)
    # peak metrics
    pk = []
    for (split, node, lead), gg in d.groupby(["split", "node_id", "lead"]):
        days = gg.origin_idx.nunique()  # converted to days by the caller via dt
        r = {"split": split, "node_id": node, "lead": lead, "n_origins": days}
        for q in ("q90", "q95"):
            thr = gg[q].iloc[0]
            act, pred = gg.y_true > thr, gg.y_hat > thr
            tp, fp, fn = int((act & pred).sum()), int((~act & pred).sum()), int((act & ~pred).sum())
            prec = tp / (tp + fp) if tp + fp else np.nan
            rec = tp / (tp + fn) if tp + fn else np.nan
            r.update(
                {
                    f"{q}_n_high": int(act.sum()),
                    f"{q}_high_mae": float(gg.ae[act].mean()) if act.any() else np.nan,
                    f"{q}_bias": float(gg.e[act].mean()) if act.any() else np.nan,
                    f"{q}_precision": prec,
                    f"{q}_recall": rec,
                    f"{q}_f1": (
                        2 * prec * rec / (prec + rec)
                        if np.isfinite(prec) and np.isfinite(rec) and prec + rec > 0
                        else np.nan
                    ),
                    f"{q}_fp": fp,
                }
            )
        pk.append(r)
    return out.merge(pd.DataFrame(pk), on=["split", "node_id", "lead"])


def coherence(df: pd.DataFrame, spec: HierarchySpec) -> pd.DataFrame:
    """|ŷ_parent − Σ ŷ_children| per (split, parent, lead): mean absolute value and the value
    relative to the parent's mean |y|."""
    pc = parent_children(spec)
    lvl_of = dict((n, lvl) for lvl, n in spec.nodes())
    w = df.pivot_table(
        index=["split", "origin_idx", "lead"], columns="node_id", values="y_hat", aggfunc="first"
    )
    yt = df.pivot_table(
        index=["split", "origin_idx", "lead"], columns="node_id", values="y_true", aggfunc="first"
    )
    rows = []
    for p, ch in pc.items():
        r = (w[p] - w[ch].sum(axis=1)).abs()
        rel_den = yt[p].abs()
        tmp = pd.DataFrame({"res": r, "den": rel_den}).reset_index()
        for (split, lead), g in tmp.groupby(["split", "lead"]):
            rows.append(
                {
                    "split": split,
                    "lead": lead,
                    "parent": p,
                    "level": lvl_of[p],
                    "coh_abs": float(g.res.mean()),
                    "coh_rel": float(g.res.mean() / g.den.mean()),
                }
            )
    return pd.DataFrame(rows)


def per_origin_scaled_loss(df: pd.DataFrame, scales: pd.DataFrame) -> pd.DataFrame:
    """Per (split, level, lead, origin): mean over the level's nodes of |e| / scale_mae
    (loss series for DM / MCS)."""
    d = df.merge(scales[["node_id", "lead", "scale_mae"]], on=["node_id", "lead"])
    d = d[d.scale_mae > 0]  # D-027: zero-scale nodes excluded from scaled losses
    d["sl"] = (d.y_hat - d.y_true).abs() / d.scale_mae
    return d.groupby(["split", "level", "lead", "origin_idx"], as_index=False).agg(
        origin_ts=("origin_ts", "first"), loss=("sl", "mean")
    )


def summarise_partition(
    ds: str, metric: str, model: str, fold: int, seed: int, df: pd.DataFrame
) -> dict[str, Any]:
    sc = fold_scales(ds, metric, fold)
    nm = node_metrics(df, sc)
    coh = coherence(df, spec_of(ds, metric))
    pol = per_origin_scaled_loss(df, sc)
    key = {"dataset": ds, "metric": metric, "model": model, "fold": fold, "seed": seed}
    return {
        "nodes": nm.assign(**key),
        "coherence": coh.assign(**key),
        "origin_loss": pol.assign(**key),
    }
