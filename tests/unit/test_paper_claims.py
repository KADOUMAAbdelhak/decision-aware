"""Phase 6 claims ledger: formatting helpers and the deviation list (no data needed)."""

import pytest

from decision_aware.paper import claims as c


def test_range_formatting():
    assert c.r([1.234, 5.678]) == "1.2–5.7 %"
    assert c.r([-10.04, -2.397]) == "−10.0 to −2.4 %"
    assert c.r([0.651, 0.98], 0, 100) == "65–98 %"
    assert c.r([2.0, 2.04]) == "2.0 %"
    assert c.r([1.255, 1.459], 2, unit="") == "1.25–1.46"


def test_scalar_formatting():
    assert c.p(-1.25) == "−1.2 %" or c.p(-1.25) == "−1.3 %"
    assert c.s(0.623, 0) == "62 %"
    assert c.n(3004) == "3,004"


@pytest.mark.skipif(not c.DECISIONS.exists(), reason="decision log is kept locally, not on GitHub")
def test_deviations_cover_every_logged_decision():
    d = c.deviations()
    ids = [i for i, _ in d]
    assert ids[0] == "D-001"
    assert ids == sorted(set(ids))
    assert len(ids) == int(ids[-1][2:])  # contiguous D-001 … D-n
    assert all(0 < len(t) <= 165 for _, t in d)
