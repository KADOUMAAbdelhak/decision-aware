"""DM-HLN, Holm, Model Confidence Set, Politis–White block length (prereg v1.0 §11)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st


def dm_hln(d: np.ndarray, h: int) -> tuple[float, float]:
    """Diebold–Mariano test with the Harvey–Leybourne–Newbold small-sample correction on a
    loss-differential series ``d`` (HAC lag h−1). Returns (statistic, two-sided p)."""
    d = np.asarray(d, dtype="float64")
    d = d[np.isfinite(d)]
    n = d.size
    if n < 10:
        return float("nan"), float("nan")
    dbar = d.mean()
    dc = d - dbar
    gam = [float(dc @ dc) / n]
    for k in range(1, h):
        gam.append(float(dc[k:] @ dc[:-k]) / n)
    var = (gam[0] + 2 * sum(gam[1:])) / n
    if var <= 0:
        var = gam[0] / n
    if var <= 0:
        return float("nan"), float("nan")
    dm = dbar / np.sqrt(var)
    corr = np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    stat = float(dm * corr)
    return stat, float(2 * st.t.sf(abs(stat), df=n - 1))


def holm(p: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values (NaN kept)."""
    out = pd.Series(np.nan, index=p.index)
    q = p.dropna().sort_values()
    m = len(q)
    running = 0.0
    for i, (idx, val) in enumerate(q.items()):
        running = max(running, min(1.0, (m - i) * val))
        out[idx] = running
    return out


def block_length(diffs: list[np.ndarray], floor: int) -> int:
    """Politis–White (stationary bootstrap) on validation loss differentials, median over the
    supplied series, floored at ``floor`` (the maximum lead in steps)."""
    from arch.bootstrap import optimal_block_length

    vals = []
    for d in diffs:
        d = np.asarray(d, dtype="float64")
        d = d[np.isfinite(d)]
        if d.size > 50 and d.std() > 0:
            vals.append(float(optimal_block_length(d)["stationary"].iloc[0]))
    b = float(np.median(vals)) if vals else float(floor)
    return int(max(floor, round(b)))


def mcs(
    losses: pd.DataFrame, block: int, size: float = 0.10, reps: int = 1000, seed: int = 0
) -> tuple[list[str], pd.Series]:
    """Model Confidence Set (Hansen et al.; arch, range statistic, stationary bootstrap).
    ``losses``: rows = origins (time-ordered), columns = models. Returns (included, p-values)."""
    from arch.bootstrap import MCS

    m = MCS(
        losses,
        size=size,
        reps=reps,
        block_size=block,
        method="R",
        bootstrap="stationary",
        seed=seed,
    )
    m.compute()
    return list(m.included), m.pvalues["Pvalue"]
