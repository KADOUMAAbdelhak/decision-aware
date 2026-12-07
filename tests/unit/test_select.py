"""Selector verification (Phase 5 B2, prereg v1.3 F4) on synthetic candidate tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from decision_aware.select import core as sc

CELL = {"dataset": "d", "metric": "cpu", "lead": 1, "scenario": "s"}


def table(rows: list[tuple]) -> pd.DataFrame:
    """rows: (fold, model, method, policy, val, test)."""
    return pd.DataFrame([{**CELL, "fold": f, "model": mo, "method": me, "policy": po,
                          "val": v, "test": t} for f, mo, me, po, v, t in rows])  # fmt: skip


def synthetic() -> pd.DataFrame:
    return table([
        (1, "a", "bu", "m_bu", 0.9, 0.95), (1, "a", "bu", "pcr", 0.8, 0.99),
        (1, "b", "mint_shrink", "m_bu", 0.85, 0.70),
        (1, "static", "static_p95_coh", "static", 1.2, 1.1),
        (1, "static", "static_p99_coh", "static", 1.5, 1.4),
        (1, "a", "independent", "m_ind", 1.0, 1.0), (1, "a", "mint_shrink", "m_bu", 0.95, 0.9),
        (2, "a", "bu", "m_bu", 0.7, 0.75), (2, "a", "bu", "pcr", 0.9, 0.8),
        (2, "b", "mint_shrink", "m_bu", 0.95, 0.65),
        (2, "static", "static_p95_coh", "static", 1.1, 1.3),
        (2, "static", "static_p99_coh", "static", 1.0, 1.2),
        (2, "a", "independent", "m_ind", 1.0, 1.0), (2, "a", "mint_shrink", "m_bu", 0.97, 0.9),
    ])  # fmt: skip


def test_per_fold_selection_and_oracle() -> None:
    c = synthetic()
    s = sc.per_fold(c).set_index("fold")
    assert tuple(s.loc[1, ["model", "method", "policy"]]) == ("a", "bu", "pcr")
    assert tuple(s.loc[2, ["model", "method", "policy"]]) == ("a", "bu", "m_bu")
    assert np.isclose(s.test.mean(), (0.99 + 0.75) / 2)
    o = sc.oracle(c).set_index("fold")
    assert (o.model == "b").all() and np.allclose(o.test, [0.70, 0.65])


def test_rule_table_uses_fold_averaged_validation() -> None:
    r = sc.rule_table(synthetic()).iloc[0]
    # fold means: a|bu|m_bu 0.80, a|bu|pcr 0.85, b|mint|m_bu 0.90
    assert (r.model, r.method, r.policy) == ("a", "bu", "m_bu") and np.isclose(r.val, 0.80)


def test_rule_table_requires_every_fold() -> None:
    c = pd.concat([synthetic(), table([(1, "z", "bu", "m_bu", 0.1, 0.1)])])
    r = sc.rule_table(c).iloc[0]
    assert r.model != "z"


def test_ties_broken_lexically() -> None:
    c = table([(1, "b", "bu", "m_bu", 0.5, 1.0), (1, "a", "ols", "m_td", 0.5 * (1 + 1e-13), 2.0),
               (1, "a", "bu", "m_td", 0.5, 3.0)])  # fmt: skip
    s = sc.per_fold(c).iloc[0]
    assert (s.model, s.method, s.policy) == ("a", "bu", "m_td")
    c.loc[1, "val"] = 0.5 * (1 - 1e-9)  # outside the tie tolerance: strictly best
    assert sc.per_fold(c).iloc[0].method == "ols"


def test_missing_costs_not_eligible() -> None:
    c = table([(1, "a", "mint_sample", "m_bu", np.nan, np.nan), (1, "a", "bu", "m_bu", 2.0, 2.0)])
    assert sc.per_fold(c).iloc[0].method == "bu"


def p3(rows: list[tuple]) -> pd.DataFrame:
    """rows: (fold, model, method, level, mase)."""
    return pd.DataFrame([{"set": "primary", "dataset": "d", "metric": "cpu", "lead": 1,
                          "split": "val", "fold": f, "model": mo, "method": me, "level": lv,
                          "mase": x} for f, mo, me, lv, x in rows])  # fmt: skip


def test_accuracy_model_is_level_equal_independent_validation_mase() -> None:
    t = p3([
        # fold 1: a = (1.0 + 0.4) / 2 = 0.7 ; b = (0.6 + 0.9) / 2 = 0.75 → a
        (1, "a", "independent", "top", 1.0), (1, "a", "independent", "bottom", 0.4),
        (1, "b", "independent", "top", 0.6), (1, "b", "independent", "bottom", 0.9),
        (1, "b", "bu", "top", 0.1), (1, "b", "bu", "bottom", 0.1),  # other methods ignored
        # fold 2: tie → lexical
        (2, "b", "independent", "top", 0.5), (2, "a", "independent", "top", 0.5),
    ])  # fmt: skip
    t = pd.concat([t, t.assign(split="test", mase=0.0)])  # test split ignored
    a = sc.accuracy_model(t).set_index("fold")
    assert a.loc[1, "model"] == "a" and a.loc[2, "model"] == "a"


def test_comparators_1_to_3_use_the_accuracy_model() -> None:
    c = synthetic()
    acc = p3([(f, m, "independent", "top", x) for f in (1, 2) for m, x in (("a", 0.5), ("b", 0.6))])
    out = sc.comparators(c, acc)
    w = out.set_index(["who", "fold"])
    assert w.loc[("c1_acc_mint_bu", 1), "model"] == "a"
    assert np.isclose(w.loc[("c1_acc_mint_bu", 1), "test"], 0.9)
    assert np.isclose(w.loc[("c2_acc_ind_mind", 2), "test"], 1.0)
    assert np.isclose(w.loc[("c3_acc_bu_mbu", 2), "test"], 0.75)
    assert w.loc[("c4_best_static", 2), "method"] == "static_p99_coh"
    assert w.loc[("c5_no_pcr", 1), "policy"] != "pcr"
    assert np.isclose(w.loc[("selector", 1), "regret"], 0.99 - 0.70)
    assert np.isclose(w.loc[("oracle", 2), "regret"], 0.0)


def test_seed_averaging_then_level_equal() -> None:
    lv = pd.DataFrame({"route": ["r"] * 4, "level": ["top", "top", "bottom", "bottom"],
                       "seed": [0, 1, 0, 1], "cost_norm": [1.0, 3.0, 0.5, 1.5]})  # fmt: skip
    out = sc.seed_level_equal(lv, ["route"])
    assert np.isclose(out.cost_norm.iloc[0], (2.0 + 1.0) / 2)


def test_reference_route_costs_one() -> None:
    # the reactive reference is persistence|independent|m_ind; its normalised cost is 1 by
    # construction (E9) and the selector must carry it through unchanged
    c = table([(1, "persistence", "independent", "m_ind", 1.0, 1.0), (1, "a", "bu", "m_bu", 2, 2)])
    s = sc.per_fold(c).iloc[0]
    assert (s.model, s.val, s.test) == ("persistence", 1.0, 1.0)


def test_stability_share() -> None:
    picks = ((1, "bu"), (2, "bu"), (3, "ols"))
    sel = pd.DataFrame([{**CELL, "fold": f, "who": "selector", "model": "a", "method": me,
                         "policy": "m_bu"} for f, me in picks])  # fmt: skip
    st = sc.stability(sel).iloc[0]
    assert st.modal == "bu|m_bu" and np.isclose(st.share_modal, 2 / 3)
