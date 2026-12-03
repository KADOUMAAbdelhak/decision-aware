import numpy as np

from decision_aware.diagnostics.descriptive import acf_at, describe, resets, stationarity
from decision_aware.diagnostics.naive import (
    paired_naive_comparison,
    persistence_mae,
    seasonal_naive_mae,
)


def test_persistence_respects_segments() -> None:
    x = np.arange(10, dtype=float)
    seg = np.array([0] * 5 + [1] * 5)
    mae, n = persistence_mae(x, seg, 2)
    assert mae == 2.0 and n == 6  # 3 pairs per segment


def test_seasonal_naive_beats_persistence_on_periodic_series() -> None:
    t = np.arange(2000)
    x = np.sin(2 * np.pi * t / 50)
    seg = np.zeros_like(t)
    assert seasonal_naive_mae(x, seg, 10, 50)[0] < 1e-9
    cmp = paired_naive_comparison(x, seg, 10, 50)
    assert cmp["ratio_seasonal_over_persistence"] < 1e-6


def test_resets_and_describe() -> None:
    x = np.concatenate([np.linspace(0, 10, 100), np.linspace(0, 10, 100)])
    seg = np.zeros(200, dtype=int)
    r = resets(x, seg)
    assert r["n_resets"] == 1
    d = describe(np.array([0.0, 0.0, 1.0, np.nan]))
    assert d["n"] == 3 and abs(d["share_zero"] - 2 / 3) < 1e-12


def test_acf_and_stationarity_smoke() -> None:
    rng = np.random.default_rng(0)
    x = rng.normal(size=3000)
    seg = np.zeros(3000, dtype=int)
    assert abs(acf_at(x, seg, 5)) < 0.1
    s = stationarity(x, seg)
    assert s["summary"] == "stationary"
