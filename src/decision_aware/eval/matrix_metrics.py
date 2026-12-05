"""Vectorised versions of the Phase 2 node metrics for (origins × nodes) matrices.

Definitions are identical to ``eval.metrics.node_metrics`` / ``per_origin_scaled_loss``
(tested for equality); used for reconciled forecasts where building long frames per method
would be too slow. NaN rows (embargoed validation origins, C8) are skipped.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def node_table(
    Y: np.ndarray,
    F: np.ndarray,
    nodes: list[str],
    levels: list[str],
    scale_mae: np.ndarray,
    scale_mse: np.ndarray,
    q90: np.ndarray,
    q95: np.ndarray,
) -> pd.DataFrame:
    keep = np.isfinite(F).all(axis=1)
    Y, F = Y[keep], F[keep]
    e = F - Y
    ae = np.abs(e)
    out = {
        "node_id": nodes,
        "level": levels,
        "mae": ae.mean(0),
        "mse": (e**2).mean(0),
        "n": np.full(len(nodes), Y.shape[0]),
        "scale_mae": scale_mae,
        "scale_mse": scale_mse,
        "mean_level": np.abs(Y).mean(0),
    }
    with np.errstate(divide="ignore", invalid="ignore"):
        out["mase"] = np.where(scale_mae > 0, out["mae"] / scale_mae, np.nan)
        out["rmsse"] = np.where(scale_mse > 0, np.sqrt(out["mse"] / scale_mse), np.nan)
        for q, thr in (("q90", q90), ("q95", q95)):
            act, pred = thr < Y, thr < F
            tp = (act & pred).sum(0)
            fp = (~act & pred).sum(0)
            fn = (act & ~pred).sum(0)
            na = act.sum(0)
            prec = np.where(tp + fp > 0, tp / np.maximum(tp + fp, 1), np.nan)
            rec = np.where(tp + fn > 0, tp / np.maximum(tp + fn, 1), np.nan)
            f1 = np.where(
                np.isfinite(prec) & np.isfinite(rec) & (prec + rec > 0),
                2 * prec * rec / np.where(prec + rec > 0, prec + rec, 1.0),
                np.nan,
            )
            out[f"{q}_n_high"] = na
            out[f"{q}_high_mae"] = np.where(na > 0, (ae * act).sum(0) / np.maximum(na, 1), np.nan)
            out[f"{q}_bias"] = np.where(na > 0, (e * act).sum(0) / np.maximum(na, 1), np.nan)
            out[f"{q}_precision"] = prec
            out[f"{q}_recall"] = rec
            out[f"{q}_f1"] = f1
            out[f"{q}_fp"] = fp
    return pd.DataFrame(out)


def origin_loss(
    Y: np.ndarray,
    F: np.ndarray,
    levels: list[str],
    scale_mae: np.ndarray,
    origin_idx: np.ndarray,
) -> pd.DataFrame:
    """Per (level, origin): mean over the level's nodes with positive scale of |e| / scale."""
    keep = np.isfinite(F).all(axis=1)
    sl = np.abs(F[keep] - Y[keep])
    ok = scale_mae > 0
    lv = np.asarray(levels)
    rows = []
    for level in dict.fromkeys(levels):
        cols = (lv == level) & ok
        rows.append(
            pd.DataFrame(
                {
                    "level": level,
                    "origin_idx": origin_idx[keep],
                    "loss": (sl[:, cols] / scale_mae[cols]).mean(axis=1),
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def max_incoherence(F: np.ndarray, children: dict[int, list[int]]) -> float:
    """max |ŷ_parent − Σ ŷ_children| / max(1, |ŷ_parent|) over parents and origins."""
    keep = np.isfinite(F).all(axis=1)
    F = F[keep]
    worst = 0.0
    for p, ch in children.items():
        r = np.abs(F[:, p] - F[:, ch].sum(axis=1)) / np.maximum(1.0, np.abs(F[:, p]))
        if r.size:
            worst = max(worst, float(r.max()))
    return worst


def coherence_table(
    F: np.ndarray, Y: np.ndarray, children: dict[int, list[int]], nodes: list[str], levels
) -> pd.DataFrame:
    """Same definition as ``eval.metrics.coherence``: per parent, mean |residual| and that
    mean divided by the parent's mean |y|."""
    keep = np.isfinite(F).all(axis=1)
    F, Y = F[keep], Y[keep]
    rows = []
    for p, ch in children.items():
        r = np.abs(F[:, p] - F[:, ch].sum(axis=1))
        rows.append(
            {
                "parent": nodes[p],
                "level": levels[p],
                "coh_abs": float(r.mean()),
                "coh_rel": float(r.mean() / np.abs(Y[:, p]).mean()),
            }
        )
    return pd.DataFrame(rows)
