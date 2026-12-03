"""Lag features and training-sample construction for direct (per-lead) models."""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from decision_aware.models.data import SeriesView


def roll_windows(dt: float) -> list[int]:
    """≈ 5 / 15 / 60 min in grid steps."""
    return [max(2, round(s / dt)) for s in (300.0, 900.0, 3600.0)]


def feature_names(view: SeriesView) -> list[str]:
    L = view.feature_context
    names = ["y_t"] + [f"dlag_{j}" for j in range(1, L)]
    for w in roll_windows(view.dt):
        names += [f"rmean_{w}", f"rstd_{w}", f"rmin_{w}", f"rmax_{w}"]
    if view.season:
        names.append("dseason")
    return names


def lag_features(
    x: np.ndarray, origins: np.ndarray, L: int, dt: float, season: int | None, h: int | None
) -> np.ndarray:
    """Features at ``origins`` for one series ``x`` (inputs). Level-relative: lags and rolling
    statistics are expressed relative to y_t (except the std); ``y_t`` itself is included.
    Seasonal feature (D2 CPU): x[o + h - season] - y_t (NaN where unavailable).
    Only indices <= o are read (seasonal index o + h - season < o because h < season).
    """
    o = np.asarray(origins, dtype=np.int64)
    win = sliding_window_view(x, L)  # win[i] = x[i : i + L]
    W = win[o - L + 1]  # (n, L): x[o-L+1 .. o]
    yt = W[:, -1]
    cols = [yt[:, None], (W[:, :-1][:, ::-1] - yt[:, None])]  # dlag_1 .. dlag_{L-1}
    for w in roll_windows(dt):
        sub = W[:, -w:]
        cols.append(
            np.stack([sub.mean(1) - yt, sub.std(1), sub.min(1) - yt, sub.max(1) - yt], axis=1)
        )
    if season:
        assert h is not None and h < season
        idx = o + h - season
        sv = np.full(o.size, np.nan)
        ok = idx >= 0
        sv[ok] = x[idx[ok]] - yt[ok]
        cols.append(sv[:, None])
    return np.concatenate(cols, axis=1)


def train_rows(view: SeriesView, node: int, h: int) -> np.ndarray:
    """Training origins for one node and lead: feature window in one gap segment, target
    observed for this node, inside the train block and in the same segment."""
    L = view.feature_context
    start, end = view.block
    i = np.arange(max(start, L - 1), end - h)
    seg = view.seg
    ok = (seg[i] >= 0) & (seg[i - L + 1] == seg[i]) & (seg[i + h] == seg[i])
    ok &= np.isfinite(view.y[i + h, node])
    i = i[ok]
    # inputs must be finite over the window (short gaps are ffilled; guard anyway)
    fin = np.isfinite(view.x[:, node])
    csum = np.concatenate([[0], np.cumsum(~fin)])
    i = i[(csum[i + 1] - csum[i - L + 1]) == 0]
    if view.season:
        si = i + h - view.season
        i = i[si >= 0]
        i = i[np.isfinite(view.x[i + h - view.season, node])]
    return i
