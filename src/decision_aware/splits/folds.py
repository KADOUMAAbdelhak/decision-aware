"""Rolling-origin, expanding-window outer folds on a regular time grid.

Layout of fold ``k`` (``K`` folds, test blocks consecutive and ending at the data end)::

    [ train ...........)[embargo)[ validation )[embargo)[ test )
    0               tr_end      va_start    va_end      te_start  te_end

Origin rule (pre-registration v1.0 §5, amendment D-021). An *origin* ``i`` of a block
``[a, b)`` is valid iff

* the origin and **every target** ``i + h`` lie inside the block (``a <= i`` and
  ``i + max_lead < b``);
* the **context** ``[i - context + 1, i]`` may extend before the block (earlier blocks and
  embargo periods are observed before the origin and therefore legitimately available), but
  must start at or after grid index 0;
* context and targets lie in one gap segment (no window crosses a gap > 3x the median
  interval);
* the origin is observed and every lead's target is observed for **all** hierarchy series
  (one common origin set per dataset, shared by all leads, series, metrics and models).

``embargo >= max_lead`` grid steps separates consecutive blocks, so no training target falls
in a validation or test block.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class Block:
    start: int  # inclusive grid index
    end: int  # exclusive grid index

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass
class Fold:
    k: int
    train: Block
    val: Block
    test: Block
    embargo_steps: int
    origins: dict[str, np.ndarray] = field(default_factory=dict)  # block name -> grid indices


def grid_segments(observed: np.ndarray, max_missing_run: int) -> np.ndarray:
    """Segment id per grid point; a run of > ``max_missing_run`` missing points starts a
    new segment. Points inside the long missing run get segment ``-1``."""
    observed = np.asarray(observed, dtype=bool)
    seg = np.full(observed.size, -1, dtype=np.int64)
    cur, run, started = 0, 0, False
    for i, ob in enumerate(observed):
        if ob:
            if started and run > max_missing_run:
                cur += 1
            started = True
            run = 0
            seg[i] = cur
        else:
            run += 1
    # short missing runs inside a segment belong to that segment
    for i in range(observed.size):
        if not observed[i] and seg[i] == -1:
            j = i
            while j < observed.size and not observed[j]:
                j += 1
            run_len = j - i
            if i > 0 and j < observed.size and run_len <= max_missing_run:
                seg[i:j] = seg[i - 1]
    return seg


def valid_origins(
    block: Block,
    observed: np.ndarray,
    segment: np.ndarray,
    leads: list[int],
    context: int,
) -> np.ndarray:
    """Grid indices of valid origins inside ``block`` (see module docstring)."""
    H = max(leads)
    n = observed.size
    lo = max(block.start, context - 1)
    hi = min(block.end - 1 - H, n - 1 - H)
    if hi < lo:
        return np.zeros(0, dtype=np.int64)
    cand = np.arange(lo, hi + 1)
    seg = segment
    ok = observed[cand] & (seg[cand] >= 0)
    ok &= seg[cand - context + 1] == seg[cand]
    ok &= seg[cand + H] == seg[cand]
    for h in leads:
        ok &= observed[cand + h]
    # no -1 (long gap) points inside the window: ensured because segment ids are monotone
    # and equal at both window ends.
    return cand[ok]


def make_folds(
    n_grid: int,
    n_folds: int,
    test_len: int,
    val_len: int,
    embargo: int,
    leads: list[int],
    min_train: int,
) -> list[Fold]:
    """Fold boundaries in grid steps. Raises if the earliest fold's train is too short."""
    if embargo < max(leads):
        raise ValueError(f"embargo {embargo} < max lead {max(leads)}")
    E = embargo
    folds = []
    for k in range(1, n_folds + 1):
        te_end = n_grid - (n_folds - k) * test_len
        te_start = te_end - test_len
        va_end = te_start - E
        va_start = va_end - val_len
        tr_end = va_start - E
        if tr_end < min_train:
            raise ValueError(
                f"fold {k}: train length {tr_end} < min_train {min_train}; reduce n_folds"
            )
        folds.append(
            Fold(
                k=k,
                train=Block(0, tr_end),
                val=Block(va_start, va_end),
                test=Block(te_start, te_end),
                embargo_steps=E,
            )
        )
    return folds


def max_feasible_folds(
    n_grid: int, test_len: int, val_len: int, embargo: int, leads: list[int], min_train: int
) -> int:
    E = embargo
    k = (n_grid - min_train - 2 * E - val_len) // test_len
    return int(max(k, 0))


def attach_origins(
    folds: list[Fold],
    observed: np.ndarray,
    segment: np.ndarray,
    leads: list[int],
    context: int,
) -> None:
    for f in folds:
        for name in ("train", "val", "test"):
            f.origins[name] = valid_origins(getattr(f, name), observed, segment, leads, context)


def folds_to_json(
    folds: list[Fold],
    grid: np.ndarray,
    leads: dict[str, int],
    context: int,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    import pandas as pd

    def ts(i: int) -> str:
        return pd.Timestamp(float(grid[i]), unit="s", tz="UTC").isoformat()

    out: dict[str, Any] = {
        "grid": {"t0": float(grid[0]), "dt": float(grid[1] - grid[0]), "n": int(grid.size)},
        "context_steps": context,
        "leads_steps": leads,
        "folds": [],
        **(extra or {}),
    }
    for f in folds:
        fd: dict[str, Any] = {"k": f.k, "embargo_steps": f.embargo_steps}
        for name in ("train", "val", "test"):
            b = getattr(f, name)
            o = f.origins.get(name, np.zeros(0, dtype=np.int64))
            fd[name] = {
                "start_idx": b.start,
                "end_idx_exclusive": b.end,
                "start": ts(b.start),
                "end_exclusive": ts(b.end) if b.end < grid.size else None,
                "last": ts(b.end - 1),
                "n_steps": b.length,
                "n_origins": int(o.size),
                "n_origins_per_lead": dict.fromkeys(leads, int(o.size)),
                "origins_idx": o.astype(int).tolist(),
            }
        fd["embargo_val_test"] = {"start": ts(f.val.end), "last": ts(f.test.start - 1)}
        fd["embargo_train_val"] = {"start": ts(f.train.end), "last": ts(f.val.start - 1)}
        out["folds"].append(fd)
    return out
