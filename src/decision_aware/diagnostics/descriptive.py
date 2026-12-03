"""Descriptive data characterisation (computed on outer-train spans only).

These are **data characterisation**, not results. Every function takes a 1-D array on a regular
grid (NaN = missing) plus segment ids, and never lets a lag cross a gap segment.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np


def describe(x: np.ndarray) -> dict[str, float]:
    v = x[np.isfinite(x)]
    if v.size == 0:
        return {"n": 0}
    q = np.percentile(v, [1, 5, 25, 50, 75, 95, 99])
    return {
        "n": int(v.size),
        "mean": float(v.mean()),
        "std": float(v.std(ddof=1)) if v.size > 1 else float("nan"),
        "min": float(v.min()),
        "p01": float(q[0]),
        "p05": float(q[1]),
        "p25": float(q[2]),
        "median": float(q[3]),
        "p75": float(q[4]),
        "p95": float(q[5]),
        "p99": float(q[6]),
        "max": float(v.max()),
        "share_zero": float(np.mean(v == 0)),
    }


def lagged_pairs(x: np.ndarray, seg: np.ndarray, lag: int) -> tuple[np.ndarray, np.ndarray]:
    """(x_t, x_{t+lag}) pairs within one segment and both observed."""
    if lag <= 0 or lag >= x.size:
        return np.zeros(0), np.zeros(0)
    a, b = x[:-lag], x[lag:]
    ok = np.isfinite(a) & np.isfinite(b) & (seg[:-lag] == seg[lag:]) & (seg[:-lag] >= 0)
    return a[ok], b[ok]


def resets(x: np.ndarray, seg: np.ndarray, factor: float = 5.0) -> dict[str, float]:
    """Count of one-step drops larger than ``factor ×`` the median absolute step."""
    a, b = lagged_pairs(x, seg, 1)
    d = b - a
    if d.size == 0:
        return {"n_steps": 0, "median_abs_step": float("nan"), "n_resets": 0}
    mad = float(np.median(np.abs(d)))
    thr = factor * mad
    n = int(np.sum(d < -thr))
    return {
        "n_steps": int(d.size),
        "median_abs_step": mad,
        "reset_threshold": thr,
        "n_resets": n,
        "n_rises": int(np.sum(d > thr)),
    }


def acf_at(x: np.ndarray, seg: np.ndarray, lag: int) -> float:
    """Autocorrelation at one lag from within-segment pairs (global mean/variance)."""
    a, b = lagged_pairs(x, seg, lag)
    if a.size < 10:
        return float("nan")
    v = x[np.isfinite(x)]
    mu, var = v.mean(), v.var()
    if var == 0:
        return float("nan")
    return float(np.mean((a - mu) * (b - mu)) / var)


def stationarity(x: np.ndarray, seg: np.ndarray, max_n: int = 20000) -> dict[str, Any]:
    """ADF and KPSS on the longest segment (subsampled to ``max_n`` points if longer)."""
    from statsmodels.tsa.stattools import adfuller, kpss

    ids, counts = np.unique(seg[(seg >= 0) & np.isfinite(x)], return_counts=True)
    if ids.size == 0:
        return {}
    s = ids[np.argmax(counts)]
    v = x[(seg == s)]
    v = v[np.isfinite(v)]
    step = max(1, v.size // max_n)
    v = v[::step]
    out: dict[str, Any] = {"segment_len": int(counts.max()), "stride": step}
    if v.size < 50 or np.std(v) == 0:
        return out
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        adf = adfuller(v, autolag="AIC")
        kp = kpss(v, regression="c", nlags="auto")
    out.update(
        adf_stat=float(adf[0]),
        adf_p=float(adf[1]),
        kpss_stat=float(kp[0]),
        kpss_p=float(kp[1]),  # statsmodels truncates p to [0.01, 0.1]
    )
    out["summary"] = (
        "stationary"
        if adf[1] < 0.05 and kp[1] > 0.05
        else "non-stationary"
        if adf[1] >= 0.05 and kp[1] <= 0.05
        else "trend/difference-stationary or ambiguous"
    )
    return out
