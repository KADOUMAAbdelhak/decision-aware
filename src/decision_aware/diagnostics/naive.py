"""Persistence and seasonal-naive diagnostics — DATA CHARACTERISATION ONLY.

Used only to (i) convert wall-clock leads to steps, (ii) set the practical-relevance
threshold, (iii) confirm or reject daily seasonality. Computed on outer-train spans only.
"""

from __future__ import annotations

import numpy as np

from decision_aware.diagnostics.descriptive import lagged_pairs


def persistence_mae(x: np.ndarray, seg: np.ndarray, lead: int) -> tuple[float, int]:
    """MAE of ŷ_{t+h} = y_t, within segments."""
    a, b = lagged_pairs(x, seg, lead)
    return (float(np.mean(np.abs(b - a))), int(a.size)) if a.size else (float("nan"), 0)


def seasonal_naive_mae(x: np.ndarray, seg: np.ndarray, lead: int, period: int) -> tuple[float, int]:
    """MAE of ŷ_{t+h} = y_{t+h-m·k} with the smallest k such that m·k ≥ h (within segments)."""
    k = int(np.ceil(lead / period))
    return persistence_mae(x, seg, period * k)


def paired_naive_comparison(
    x: np.ndarray, seg: np.ndarray, lead: int, period: int
) -> dict[str, float]:
    """Persistence vs seasonal naive on the *same* target set (both forecasts available)."""
    k = int(np.ceil(lead / period))
    L = period * k
    n = x.size
    if n <= L:
        return {"n": 0}
    t = np.arange(L, n)
    ok = (
        np.isfinite(x[t])
        & np.isfinite(x[t - lead])
        & np.isfinite(x[t - L])
        & (seg[t] == seg[t - L])
        & (seg[t] == seg[t - lead])
        & (seg[t] >= 0)
    )
    t = t[ok]
    if t.size == 0:
        return {"n": 0}
    e_p = np.abs(x[t] - x[t - lead])
    e_s = np.abs(x[t] - x[t - L])
    return {
        "n": int(t.size),
        "mae_persistence": float(e_p.mean()),
        "mae_seasonal": float(e_s.mean()),
        "ratio_seasonal_over_persistence": float(e_s.mean() / e_p.mean())
        if e_p.mean() > 0
        else float("nan"),
    }
