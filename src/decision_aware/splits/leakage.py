"""Leakage checks on constructed folds (origin rule of pre-registration v1.0 §5, D-021).

Each check raises ``LeakageError`` on violation.
"""

from __future__ import annotations

import numpy as np

from decision_aware.splits.folds import Fold


class LeakageError(AssertionError):
    pass


def check_fold(
    f: Fold,
    observed: np.ndarray,
    segment: np.ndarray,
    leads: list[int],
    context: int,
) -> None:
    H = max(leads)
    # ordering
    if not (f.train.end <= f.val.start and f.val.end <= f.test.start):
        raise LeakageError(f"fold {f.k}: blocks overlap or are out of order")
    # embargo >= max lead between consecutive blocks
    if f.val.start - f.train.end < H or f.test.start - f.val.end < H:
        raise LeakageError(f"fold {f.k}: embargo shorter than the max lead")
    for name in ("train", "val", "test"):
        b = getattr(f, name)
        o = np.asarray(f.origins[name])
        if o.size == 0:
            continue
        # origins and every target inside the own block
        if o.min() < b.start or (o + H).max() >= b.end:
            raise LeakageError(f"fold {f.k} {name}: origin or target outside its block")
        # (iv) full context available: starts at grid index >= 0
        if (o - context + 1).min() < 0:
            raise LeakageError(f"fold {f.k} {name}: context of {context} steps does not fit")
        # (iii) context + targets in one gap segment
        for i in o:
            s = segment[i - context + 1 : i + H + 1]
            if (s != s[0]).any() or s[0] < 0:
                raise LeakageError(f"fold {f.k} {name}: window at {i} crosses a gap")
        # common origin set: origin and every lead's target observed
        if not observed[o].all():
            raise LeakageError(f"fold {f.k} {name}: unobserved origin")
        for h in leads:
            if not observed[o + h].all():
                raise LeakageError(f"fold {f.k} {name}: lead {h} target missing")
    # (i) no target of a train origin falls in the val or test block of the same fold
    tr = np.asarray(f.origins["train"])
    if tr.size:
        tgt = (tr[:, None] + np.asarray(leads)[None, :]).ravel()
        for blk in (f.val, f.test):
            if ((tgt >= blk.start) & (tgt < blk.end)).any():
                raise LeakageError(f"fold {f.k}: train target inside a val/test block")
    va = np.asarray(f.origins["val"])
    if va.size and (va + H).max() >= f.test.start:
        raise LeakageError(f"fold {f.k}: validation target reaches the test block")


def context_indices(origin: int, context: int) -> np.ndarray:
    """Grid indices a model may read for an origin: ``[origin - context + 1, origin]``."""
    return np.arange(origin - context + 1, origin + 1)


def check_context_before_origin(origins: np.ndarray, context: int) -> None:
    """(ii) the context may precede the block but never contains an index >= the origin + 1
    (i.e. nothing after the forecast time)."""
    for i in np.asarray(origins):
        if context_indices(int(i), context).max() > i:
            raise LeakageError(f"context of origin {i} reaches past the origin")


def check_all(
    folds: list[Fold],
    observed: np.ndarray,
    segment: np.ndarray,
    leads: list[int],
    context: int,
) -> None:
    for f in folds:
        check_fold(f, observed, segment, leads, context)
        for name in ("train", "val", "test"):
            check_context_before_origin(f.origins[name], context)
