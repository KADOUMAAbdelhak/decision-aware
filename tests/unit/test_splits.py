import numpy as np
import pytest

from decision_aware.splits.folds import (
    Block,
    attach_origins,
    grid_segments,
    make_folds,
    max_feasible_folds,
    valid_origins,
)
from decision_aware.splits.leakage import LeakageError, check_all, check_fold


def test_grid_segments_short_and_long_gaps() -> None:
    obs = np.array([1, 1, 0, 0, 1, 1, 0, 0, 0, 1, 1], dtype=bool)
    seg = grid_segments(obs, max_missing_run=2)
    assert seg.tolist() == [0, 0, 0, 0, 0, 0, -1, -1, -1, 1, 1]


def test_valid_origins_respect_block_and_targets() -> None:
    obs = np.ones(30, dtype=bool)
    obs[15] = False
    seg = np.zeros(30, dtype=np.int64)
    o = valid_origins(Block(0, 30), obs, seg, leads=[1, 3], context=4)
    assert o.min() == 3 and o.max() == 26
    # amended rule (D-021): context may precede the block, origin + targets stay inside
    o2 = valid_origins(Block(10, 30), np.ones(30, bool), seg, leads=[1, 3], context=8)
    assert o2.min() == 10 and o2.max() == 26
    assert all(15 not in (i + 1, i + 3, i) for i in o)


def _setup(n: int = 600, gap_at: int | None = 300) -> tuple:
    obs = np.ones(n, dtype=bool)
    if gap_at is not None:
        obs[gap_at : gap_at + 5] = False
    seg = grid_segments(obs, 2)
    leads = [1, 2, 5]
    folds = make_folds(n, 3, test_len=60, val_len=40, embargo=8, leads=leads, min_train=100)
    attach_origins(folds, obs, seg, leads, context=10)
    return folds, obs, seg, leads


def test_folds_pass_leakage_checks() -> None:
    folds, obs, seg, leads = _setup()
    check_all(folds, obs, seg, leads, context=10)
    assert [f.test.length for f in folds] == [60, 60, 60]
    assert folds[-1].test.end == 600
    # expanding window
    assert folds[0].train.end < folds[1].train.end < folds[2].train.end


def test_leakage_detected_when_embargo_violated() -> None:
    folds, obs, seg, leads = _setup()
    f = folds[0]
    f.val.start = f.train.end + 3  # < max lead 5
    with pytest.raises(LeakageError):
        check_fold(f, obs, seg, leads, 10)


def test_leakage_detected_when_origin_crosses_gap() -> None:
    folds, obs, seg, leads = _setup()
    f = folds[0]
    f.origins["train"] = np.array([298])
    with pytest.raises(LeakageError):
        check_fold(f, obs, seg, leads, 10)


def test_too_many_folds_raises() -> None:
    k = max_feasible_folds(600, 60, 40, 10, [1, 5], 100)
    make_folds(600, k, 60, 40, 10, [1, 5], 100)
    with pytest.raises(ValueError):
        make_folds(600, k + 1, 60, 40, 10, [1, 5], 100)


def test_val_origin_context_reaches_into_embargo_and_train() -> None:
    folds, _obs, _seg, _leads = _setup(gap_at=None)
    f = folds[1]
    assert f.origins["val"].min() == f.val.start  # no context-length loss at block start
    assert f.origins["test"].min() == f.test.start


def test_train_target_in_val_block_detected() -> None:
    folds, obs, seg, leads = _setup(gap_at=None)
    f = folds[0]
    f.origins["train"] = np.append(f.origins["train"], f.train.end - 1)
    with pytest.raises(LeakageError):
        check_fold(f, obs, seg, leads, 10)


def test_context_not_fitting_detected() -> None:
    folds, obs, seg, leads = _setup(gap_at=None)
    f = folds[0]
    f.origins["train"] = np.array([3])
    with pytest.raises(LeakageError):
        check_fold(f, obs, seg, leads, 10)


def test_embargo_shorter_than_max_lead_rejected() -> None:
    with pytest.raises(ValueError):
        make_folds(600, 3, 60, 40, embargo=4, leads=[1, 5], min_train=100)
