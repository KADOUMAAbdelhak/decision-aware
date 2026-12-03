import numpy as np
import pandas as pd

from decision_aware.eval.stats import block_length, dm_hln, holm, mcs


def test_dm_hln_detects_difference_and_null() -> None:
    rng = np.random.default_rng(0)
    s, p = dm_hln(rng.normal(0.3, 1, 2000), 1)
    assert s > 0 and p < 1e-6
    _, p0 = dm_hln(rng.normal(0, 1, 2000), 5)
    assert p0 > 0.01


def test_holm_monotone() -> None:
    p = pd.Series([0.01, 0.04, 0.03, np.nan], index=list("abcd"))
    a = holm(p)
    assert a["a"] == 0.03 and a["c"] == 0.06 and a["b"] == 0.06 and np.isnan(a["d"])


def test_mcs_excludes_clearly_worse_model() -> None:
    rng = np.random.default_rng(1)
    base = rng.gamma(2, 1, 1500)
    L = pd.DataFrame({"good": base, "same": base + rng.normal(0, 0.01, 1500), "bad": base + 1.0})
    inc, _ = mcs(L, block=5, reps=300)
    assert "bad" not in inc and "good" in inc


def test_block_length_floor() -> None:
    rng = np.random.default_rng(2)
    assert block_length([rng.normal(size=500)], floor=30) == 30
