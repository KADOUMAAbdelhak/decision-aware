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


def test_sel_sla_tolerance_widens_the_feasible_set():
    c = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "val": 1.0, "test": 1.0},
            {"model": "b", "method": "m", "policy": "m_bu", "val": 2.0, "test": 2.0},
        ]
    )
    v = _cand(
        [
            {"model": "a", "method": "m", "policy": "m_ind", "machine": 0.065, "cluster": 0.05},
            {"model": "b", "method": "m", "policy": "m_bu", "machine": 0.04, "cluster": 0.04},
        ]
    ).assign(target=0.05)
    assert rv.sel_sla(c, v, tol=0.0).iloc[0].model == "b"
    assert rv.sel_sla(c, v, tol=0.01).iloc[0].model == "b"  # 6.5 % > 5 % + 1 pp
    out = rv.sel_sla(c, v, tol=0.02)
    assert out.iloc[0].model == "a" and not out.iloc[0].fallback


def test_c41_table_compares_median_absolute_effects():
    k = {"dataset": "d", "metric": "cpu", "scenario": "s", "level": "cluster", "lead": 1}
    rel = pd.DataFrame(
        [
            {**k, "family": "F-DEC1", "model": "x", "method": "bu", "policy": "m_bu", "rel": -0.04},
            {**k, "family": "F-DEC1", "model": "x", "method": "bu", "policy": "m_td", "rel": 0.0},
            {**k, "family": "F-DEC1", "model": "x", "method": "mo", "policy": "m_bu", "rel": 0.06},
            {**k, "family": "F-DEC1", "model": "x", "method": "independent", "policy": "m_bu",
             "rel": 0.5},
            {**k, "family": "F-DEC3", "model": "x", "method": "bu", "policy": "m_ind", "rel": 0.01},
            {**k, "family": "F-DEC3", "model": "x", "method": "mint_shrink", "policy": "m_ind",
             "rel": -0.03},
        ]
    )  # fmt: skip
    t = rv.c41_table(rel)
    assert len(t) == 1
    assert abs(t.policy_coherent.iloc[0] - 4.0) < 1e-9  # median |−4, 0, 6| %, independent out
    assert abs(t.recon.iloc[0] - 2.0) < 1e-9
    assert bool(t.policy_larger_coherent.iloc[0])


def test_d1disk_summary_without_outlier_folds():
    cells = pd.DataFrame(
        {"who": "w", "lead": 1, "fold": [1, 2, 3], "test": [1.0, 50.0, 1.2],
         "selector": [1.0, 1.0, 1.0], "c1_acc_mint_bu": [1.0, 1.0, 1.0]}
    )  # fmt: skip
    s = rv.n1_d1disk_summary(cells, (2,))
    r = s[s.b == "selector"].iloc[0]
    assert abs(r.rel_fold_mean - (52.2 / 3 - 1)) < 1e-9
    assert abs(r.rel_without_outlier_folds - 0.1) < 1e-9
    assert abs(r.rel_fold_median - 0.2) < 1e-9


def test_n1_test_viol_nodes_median_and_mean() -> None:
    from decision_aware.eval.revision import n1_test_viol_nodes

    k = {"dataset": "d", "metric": "cpu", "scenario": "sla5_r10", "model": "m",
         "method": "x", "policy": "m_bu"}  # fmt: skip
    ch = pd.DataFrame([{**k, "lead": 1, "fold": 1, "who": "sla_all_d0"}])
    sel = pd.DataFrame([{**k, "lead": 1, "fold": 1, "who": "c1_acc_mint_bu"}])
    nv = pd.DataFrame([{**{c: k[c] for c in k if c != "scenario"}, "lead": 1, "fold": 1,
                        "split": "test", "qidx": 1, "level": "machine", "viol_med": 0.04,
                        "viol_mean": 0.2}])  # fmt: skip
    out = n1_test_viol_nodes(ch, sel, nv)
    assert set(out.who) == {"sla_all_d0", "c1_acc_mint_bu"}
    med = out[out.stat == "median_over_nodes"]["median"]
    mean = out[out.stat == "mean_over_nodes"]["median"]
    assert (med == 0.04).all() and (mean == 0.2).all()
