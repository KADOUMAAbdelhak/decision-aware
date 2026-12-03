"""Leakage checks on constructed folds. Each check raises ``LeakageError`` on violation."""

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
    # 1. ordering: every train/val index < every test index
    if not (f.train.end <= f.val.start and f.val.end <= f.test.start):
        raise LeakageError(f"fold {f.k}: blocks overlap or are out of order")
    # 2. embargo respected (train windows end <= val start - embargo, etc.)
    if f.val.start - f.train.end < context + H or f.test.start - f.val.end < context + H:
        raise LeakageError(f"fold {f.k}: embargo shorter than context + max lead")
    for name in ("train", "val", "test"):
        b = getattr(f, name)
        o = f.origins[name]
        if o.size == 0:
            continue
        # 3. windows inside the block
        if (o - context + 1).min() < b.start or (o + H).max() >= b.end:
            raise LeakageError(f"fold {f.k} {name}: window crosses block boundary")
        # 4. windows inside one segment (no gap crossing)
        for i in o:
            s = segment[i - context + 1 : i + H + 1]
            if (s != s[0]).any() or s[0] < 0:
                raise LeakageError(f"fold {f.k} {name}: window at {i} crosses a gap")
        # 5. common origin set: every lead's target observed
        for h in leads:
            if not observed[o + h].all():
                raise LeakageError(f"fold {f.k} {name}: lead {h} target missing")
    # 6. train/val targets strictly before any test timestamp
    tr, va = f.origins["train"], f.origins["val"]
    last_target = max([int(x.max()) + H for x in (tr, va) if x.size] or [-1])
    if f.origins["test"].size and last_target >= f.test.start:
        raise LeakageError(f"fold {f.k}: train/val target reaches the test block")


def check_all(
    folds: list[Fold],
    observed: np.ndarray,
    segment: np.ndarray,
    leads: list[int],
    context: int,
) -> None:
    for f in folds:
        check_fold(f, observed, segment, leads, context)
