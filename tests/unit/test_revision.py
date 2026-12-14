"""Post-hoc revision analyses (D-058): selection and summary logic on synthetic tables."""

import pandas as pd

from decision_aware.eval import revision as rv

K = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]


def _cand(rows):
    base = {"dataset": "d", "metric": "cpu", "lead": 1, "scenario": "sla5_r10", "fold": 1}
    return pd.DataFrame([{**base, **r} for r in rows])


def test_sel_sla_picks_cheapest_feasible_route():
    c = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "val": 1.0, "test": 1.1},
            {"model": "b", "method": "m", "policy": "m_bu", "val": 1.5, "test": 1.4},
            {"model": "c", "method": "m", "policy": "m_td", "val": 1.2, "test": 1.3},
        ]
    )
    v = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "machine": 0.09, "cluster": 0.04},
            {"model": "b", "method": "m", "policy": "m_bu", "machine": 0.04, "cluster": 0.01},
            {"model": "c", "method": "m", "policy": "m_td", "machine": 0.05, "cluster": 0.05},
        ]
    ).assign(target=0.05)
    out = rv.sel_sla(c, v)
    assert len(out) == 1
    assert out.iloc[0].model == "c"  # 'a' is cheapest but infeasible; ≤ τ is feasible
    assert not out.iloc[0].fallback


def test_sel_sla_falls_back_to_lowest_max_violation():
    c = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "val": 1.0, "test": 1.0},
            {"model": "b", "method": "m", "policy": "m_bu", "val": 2.0, "test": 2.0},
        ]
    )
    v = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "machine": 0.20, "cluster": 0.02},
            {"model": "b", "method": "m", "policy": "m_bu", "machine": 0.08, "cluster": 0.09},
        ]
    ).assign(target=0.05)
    out = rv.sel_sla(c, v)
    assert out.iloc[0].model == "b" and out.iloc[0].fallback


def test_rel_table_uses_fold_means_then_leads():
    rows = []
    for lead, (a, b) in {1: ((1.0, 3.0), (2.0, 2.0)), 2: ((1.0, 1.0), (1.0, 1.0))}.items():
        for fold in (1, 2):
            rows.append(
                {
                    "dataset": "d",
                    "metric": "m",
                    "scenario": "s",
                    "lead": lead,
                    "fold": fold,
                    "who": "x",
                    "test": a[fold - 1],
                }
            )
            rows.append(
                {
                    "dataset": "d",
                    "metric": "m",
                    "scenario": "s",
                    "lead": lead,
                    "fold": fold,
                    "who": "y",
                    "test": b[fold - 1],
                }
            )
    r = rv.rel_table(pd.DataFrame(rows), [("x", "y")], ["s"]).iloc[0]
    assert r["lo"] == 0.0 and r["hi"] == 0.0 and r["median"] == 0.0  # 2/2 − 1 and 1/1 − 1


def test_sel_sla_parents_ignores_machine_level():
    c = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "val": 1.0, "test": 1.0},
            {"model": "b", "method": "m", "policy": "m_bu", "val": 2.0, "test": 2.0},
        ]
    )
    v = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "machine": 0.20, "cluster": 0.04},
            {"model": "b", "method": "m", "policy": "m_bu", "machine": 0.01, "cluster": 0.01},
        ]
    ).assign(target=0.05)
    assert rv.sel_sla(c, v).iloc[0].model == "b"  # all levels: only 'b' is feasible
    out = rv.sel_sla(c, v, rv.PARENTS, who="p").iloc[0]
    assert out.model == "a" and not out.fallback and out.who == "p"
