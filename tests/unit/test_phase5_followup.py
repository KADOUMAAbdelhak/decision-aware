"""Phase 5 follow-up helpers: D-044 conditioning categories, c2 scenario rule, modal route."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from decision_aware.eval import phase5_followup as fu


def hier() -> SimpleNamespace:
    # top 0 → children 1, 2
    return SimpleNamespace(children={0: [1, 2]}, level_of=["top", "bottom", "bottom"])


def cats(m: list[list[float]]) -> list[tuple[bool, bool, bool]]:
    rows = fu._cond_rows(np.asarray(m, dtype=float), hier(), 0)
    return [(r["a_sum_zero"], r["a_sum_tiny"], r["b_all_near0"]) for r in rows]


def test_conditioning_categories() -> None:
    assert cats([[5.0, 2.0, 1.0]]) == []  # healthy: positive child margins
    assert cats([[5.0, -3.0, -1.0]]) == [(True, False, False)]  # fallback, well defined
    assert cats([[-69.0, 2.8e-14, 0.0]]) == [(False, True, True)]  # the D-042 case
    assert cats([[-69.0, -1e-15, 0.0]]) == [(True, False, True)]  # all ≈ 0, Σ+ = 0
    # tolerance scales with |m_parent|
    assert cats([[1e6, 1e-4, 0.0]]) == [(False, True, True)]
    assert cats([[1.0, 1e-4, 0.0]]) == []


def test_c2_rule_zero_and_share() -> None:
    assert fu._rule(np.array([0.0, -1.0]), 0.0) == (0.0, False)
    x = np.array([-1.0] * 9 + [1.0, 0.0, 0.0])
    assert fu._rule(x, -1.0) == (0.75, True)
    assert fu._rule(x[1:], -1.0)[1] is False


def test_modal_ties_lexical() -> None:
    assert fu._modal(["b", "a", "b", "a", "c"]) == "a"
    assert fu._modal(["z", "z", "a"]) == "z"
