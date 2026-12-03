"""Timestamp audit, gap detection and gap segmentation.

Timestamps are handled as float epoch seconds. A *gap* is a step larger than
``gap_factor × median interval``; segments separated by gaps are independent
(pre-registration §3, gap policy).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class IntervalStats:
    n: int
    first: float
    last: float
    n_duplicates: int
    monotonic: bool
    median: float
    p01: float
    p05: float
    p25: float
    p75: float
    p95: float
    p99: float
    min: float
    max: float
    modal: float
    modal_share: float

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def interval_stats(ts: np.ndarray, modal_round: float = 1.0) -> IntervalStats:
    """Sampling-interval statistics on the raw (unsorted, possibly duplicated) timestamps.

    ``modal`` is the most frequent interval after rounding to ``modal_round`` seconds.
    Percentiles are computed on the sorted, de-duplicated sequence.
    """
    ts = np.asarray(ts, dtype="float64")
    if ts.size < 2:
        raise ValueError("need at least two timestamps")
    monotonic = bool(np.all(np.diff(ts) > 0))
    uniq = np.unique(ts)
    d = np.diff(uniq)
    rounded = np.round(d / modal_round) * modal_round
    vals, counts = np.unique(rounded, return_counts=True)
    k = int(np.argmax(counts))
    q = np.percentile(d, [1, 5, 25, 50, 75, 95, 99])
    return IntervalStats(
        n=int(ts.size),
        first=float(uniq[0]),
        last=float(uniq[-1]),
        n_duplicates=int(ts.size - uniq.size),
        monotonic=monotonic,
        median=float(q[3]),
        p01=float(q[0]),
        p05=float(q[1]),
        p25=float(q[2]),
        p75=float(q[4]),
        p95=float(q[5]),
        p99=float(q[6]),
        min=float(d.min()),
        max=float(d.max()),
        modal=float(vals[k]),
        modal_share=float(counts[k] / d.size),
    )


def find_gaps(ts: np.ndarray, threshold: float) -> pd.DataFrame:
    """Steps strictly larger than ``threshold`` seconds in sorted unique timestamps."""
    uniq = np.unique(np.asarray(ts, dtype="float64"))
    d = np.diff(uniq)
    idx = np.flatnonzero(d > threshold)
    return pd.DataFrame(
        {
            "gap_start": uniq[idx],
            "gap_end": uniq[idx + 1],
            "duration_s": d[idx],
        }
    )


def segment_ids(ts: np.ndarray, threshold: float) -> np.ndarray:
    """Segment label per (sorted) timestamp; a new segment starts after every gap."""
    ts = np.asarray(ts, dtype="float64")
    if ts.size == 0:
        return np.zeros(0, dtype=np.int64)
    if np.any(np.diff(ts) < 0):
        raise ValueError("timestamps must be sorted")
    breaks = np.concatenate([[0], (np.diff(ts) > threshold).astype(np.int64)])
    return np.cumsum(breaks)


def segments_table(ts: np.ndarray, threshold: float) -> pd.DataFrame:
    ts = np.unique(np.asarray(ts, dtype="float64"))
    seg = segment_ids(ts, threshold)
    df = pd.DataFrame({"t": ts, "segment": seg})
    out = df.groupby("segment")["t"].agg(start="min", end="max", n="size").reset_index()
    out["duration_s"] = out["end"] - out["start"]
    return out


def fmt_ts(t: float) -> str:
    return pd.Timestamp(t, unit="s", tz="UTC").strftime("%Y-%m-%d %H:%M:%S")


def fmt_dur(s: float) -> str:
    s = float(s)
    if s < 120:
        return f"{s:.1f} s"
    if s < 7200:
        return f"{s / 60:.1f} min"
    if s < 172800:
        return f"{s / 3600:.2f} h"
    return f"{s / 86400:.2f} d"


def ffill_limited(x: np.ndarray, max_steps: int) -> np.ndarray:
    """Forward-fill NaNs, at most ``max_steps`` consecutive positions (inputs only)."""
    s = pd.Series(np.asarray(x, dtype="float64"))
    return s.ffill(limit=max_steps).to_numpy()
