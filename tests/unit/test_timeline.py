import numpy as np
import pytest

from decision_aware.data.timeline import (
    ffill_limited,
    find_gaps,
    interval_stats,
    segment_ids,
    segments_table,
)


def test_interval_stats_regular_with_duplicates() -> None:
    ts = np.array([0, 10, 20, 20, 30, 40, 100], dtype=float)
    s = interval_stats(ts)
    assert s.n == 7 and s.n_duplicates == 1
    assert not s.monotonic
    assert s.median == 10 and s.modal == 10
    assert s.modal_share == pytest.approx(4 / 5)
    assert s.first == 0 and s.last == 100


def test_find_gaps_and_segments() -> None:
    ts = np.array([0, 10, 20, 30, 100, 110, 120, 500], dtype=float)
    g = find_gaps(ts, threshold=30)
    assert list(g.duration_s) == [70, 380]
    assert list(segment_ids(ts, 30)) == [0, 0, 0, 0, 1, 1, 1, 2]
    tab = segments_table(ts, 30)
    assert list(tab.n) == [4, 3, 1]


def test_gap_threshold_is_strict() -> None:
    ts = np.array([0, 10, 40], dtype=float)  # 30 == 3x median(10, 30)? median=20 -> 60
    assert find_gaps(ts, 30).empty


def test_segment_ids_requires_sorted() -> None:
    with pytest.raises(ValueError):
        segment_ids(np.array([0.0, 2.0, 1.0]), 5)


def test_ffill_limited() -> None:
    x = np.array([1, np.nan, np.nan, np.nan, 5])
    out = ffill_limited(x, 2)
    assert out[1] == 1 and out[2] == 1 and np.isnan(out[3]) and out[4] == 5
