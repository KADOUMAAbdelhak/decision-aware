"""PCR verification (Phase 5 B2, prereg v1.3 F2–F3)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from decision_aware.decision import core, pcr
from decision_aware.decision import runner as dr
from tests.unit.test_decision import base_block, hier3, incoherence, incoherent_inputs, rm_halves

# ------------------------------------------------------------------------------ algebra


def _ma(h, seed=0):
    _, m = incoherent_inputs(h, seed=seed)
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    return m, a


def test_lambda_grid_and_half_index() -> None:
    assert len(pcr.LAMBDAS) == 11 and pcr.LAMBDAS[0] == 0.0 and pcr.LAMBDAS[-1] == 1.0
    assert pcr.LAMBDAS[pcr.I_HALF] == 0.5


@pytest.mark.parametrize("seed", range(3))
def test_endpoints_equal_m_bu_and_m_td_synthetic(seed) -> None:
    h = hier3()
    rng = np.random.default_rng(seed)
    F = 50 + rng.normal(size=(100, h.n)) * 5  # incoherent route forecasts
    m, a = _ma(h, seed)
    Fc = pcr.coherent(F, h.S)
    bu = core.reservations(F, m, "m_bu", h.S, a)
    td = core.reservations(F, m, "m_td", h.S, a)
    for qi in range(len(core.QS)):
        R = pcr.pcr_reservations(Fc, m[qi], a[qi], h.S)
        assert np.array_equal(R[-1], bu[qi])  # bit for bit (same arithmetic order)
        assert np.array_equal(R[0], td[qi])


def test_all_lambdas_coherent() -> None:
    h = hier3()
    F, _ = incoherent_inputs(h)
    m, a = _ma(h)
    for qi in range(len(core.QS)):
        R = pcr.pcr_reservations(pcr.coherent(F, h.S), m[qi], a[qi], h.S)
        assert incoherence(h, R) <= 1e-8
        assert pcr.max_incoherence(R, h) <= 1e-8


def test_margins_linear_in_lambda_and_parent_is_sum() -> None:
    h = hier3()
    m, a = _ma(h)
    nm = pcr.node_margins(m[1], a[1], h.S, pcr.LAMBDAS)
    exp = np.outer(pcr.LAMBDAS, h.S @ m[1, -h.m :]) + np.outer(1 - pcr.LAMBDAS, h.S @ a[1, -h.m :])
    assert np.allclose(nm, exp, rtol=0, atol=1e-12)
    # λ = 0: the top margin is the own top margin (positive allocation sums to the parent)
    assert np.isclose(nm[0, 0], m[1, 0])


def test_allocation_positive_part_and_fallback_inside_pcr() -> None:
    # top 0 -> bottoms 1, 2 (S rows: top, b1, b2); child margins of mixed sign
    S = np.array([[1.0, 1.0], [1.0, 0.0], [0.0, 1.0]])
    children = {0: [1, 2]}
    m = np.array([[4.0, -1.0, 3.0], [4.0, -1.0, -2.0]])
    a = core.td_allocate(m, 0, children, np.array([0.0, 3.0, 1.0]))
    assert np.allclose(a[:, 1:], [[0.0, 4.0], [3.0, 1.0]])  # positive part; fallback 3:1
    Fc = np.zeros((1, 3))
    for qi in range(2):
        R = pcr.pcr_reservations(Fc, m[qi], a[qi], S, np.array([0.0, 0.5, 1.0]))
        assert np.allclose(R[0, 0], [4.0, a[qi, 1], a[qi, 2]])  # λ = 0 keeps the top margin
        assert np.allclose(R[2, 0, 1:], m[qi, 1:])  # λ = 1: own bottom margins
        assert np.allclose(R[1, 0, 1:], 0.5 * m[qi, 1:] + 0.5 * a[qi, 1:])


def test_three_level_hand_case() -> None:
    # cluster 0 -> domains 1 {b3, b4}, 2 {b5}; S order: 0, 1, 2, 3, 4, 5
    S = np.array([[1, 1, 1], [1, 1, 0], [0, 0, 1], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
    children = {0: [1, 2], 1: [3, 4], 2: [5]}
    m = np.array([10.0, 3.0, 1.0, 1.0, 3.0, 7.0])
    a = core.td_allocate(m[None], 0, children, np.ones(6))[0]
    assert np.allclose(a, [10.0, 7.5, 2.5, 1.875, 5.625, 2.5])
    Fc = np.array([[6.0, 3.0, 3.0, 1.0, 2.0, 3.0]])
    R = pcr.pcr_reservations(Fc, m, a, S, np.array([0.0, 0.4, 1.0]))[:, 0]
    mb = {0.0: a[3:], 0.4: 0.4 * m[3:] + 0.6 * a[3:], 1.0: m[3:]}
    for i, lam in enumerate((0.0, 0.4, 1.0)):
        assert np.allclose(R[i], Fc[0] + S @ mb[lam])
    assert np.isclose(R[0, 0], 6.0 + 10.0)  # λ = 0: top = own top margin
    assert np.isclose(R[2, 0], 6.0 + 11.0)  # λ = 1: top = Σ own bottom margins


# --------------------------------------------------------------------------- tie rule


def test_tie_rule_picks_largest_lambda() -> None:
    c = np.full(11, 2.0)
    assert pcr.select_lambda(c) == 10
    c = np.array([3.0, 1.0, 2.0, 1.0 + 5e-10, 5.0, 1.0, 9, 9, 9, 9, 9])
    assert pcr.select_lambda(c) == 5  # 1, 3, 5 tie within 1e-9 relative
    c[5] = 1.0 + 1e-6
    assert pcr.select_lambda(c) == 3
    c = np.array([np.nan, 2.0, 1.0] + [np.inf] * 8)
    assert pcr.select_lambda(c) == 2
    with pytest.raises(ValueError):
        pcr.select_lambda(np.full(11, np.nan))


# ---------------------------------------------------------------------------- leakage


def _inputs(h, base, H, F=None):
    if F is None:
        F = {"test": base["test"]["yhat"], "cross": base["val"]["yhat"],
             "in": base["val"]["yhat"] + 0.2}  # fmt: skip
    inp = pcr.route_inputs(F, base, h, H, np.ones(h.n))
    return inp, pcr.grid_sums(inp, h, np.full(h.n, np.inf))


def _choose(h, base, H, F=None):
    v1, v2, _ = rm_halves(base["val"]["origin_idx"], H)
    inp, gs = _inputs(h, base, H, F)
    ones = np.ones((2, len(core.QS), h.n))
    ref = {(k, 1): ones * n for k, n in (("test", 200), ("V1", v1.sum()), ("V2", v2.sum()))}
    rows = {lv: h.rows(lv) for lv in h.levels}
    return inp, gs, pcr.choose(gs, ref, 1, np.ones(h.n, bool), rows)


def test_test_actuals_do_not_enter_margins_or_lambda() -> None:
    h = hier3()
    base = base_block(h)
    inp0, _, ch0 = _choose(h, base, 10)
    base["test"]["y"] = base["test"]["y"] * 100 - 3
    inp1, _, ch1 = _choose(h, base, 10)
    for k in inp0["m"]:
        assert np.array_equal(inp0["m"][k], inp1["m"][k])
        assert np.array_equal(inp0["a"][k], inp1["a"][k])
    assert ch0 == ch1


@pytest.mark.parametrize("half", ["V1", "V2"])
def test_half_lambda_ignores_the_half_it_scores(half) -> None:
    # λ_V1 (chosen on V1 in-half) scores cv_V2: it must not depend on anything in V2
    h = hier3()
    base = base_block(h, seed=4)
    H = 10
    v1, v2, _ = rm_halves(base["val"]["origin_idx"], H)
    F = {"test": base["test"]["yhat"], "cross": base["val"]["yhat"].copy(),
         "in": base["val"]["yhat"] + 0.2}  # fmt: skip
    inp0, _, ch0 = _choose(h, base, H, {k: v.copy() for k, v in F.items()})
    scored = v2 if half == "V1" else v1
    base["val"]["y"][scored] += 40.0
    F["cross"][scored] -= 7.0
    F["in"][scored] += 3.0
    inp1, _, ch1 = _choose(h, base, H, F)
    assert ch0[half] == ch1[half]
    own = "V2" if half == "V1" else "V1"  # margins calibrated on `half` (key = scored half)
    assert np.array_equal(inp0["m"][own], inp1["m"][own])
    assert not np.array_equal(inp0["m"]["test"], inp1["m"]["test"])  # perturbation visible


def test_union_reference_matches_runner_reference_definition() -> None:
    # (V1 + V2 sums) / (n1 + n2) is the pooled validation mean used by runner.reference
    h = hier3()
    base = base_block(h)
    _, gs = _inputs(h, base, 10)
    g = pcr.union(gs, ("cv_V1", "cv_V2"))
    assert np.allclose(g["n"], gs["cv_V1"]["n"] + gs["cv_V2"]["n"])
    assert np.allclose(g["over"], gs["cv_V1"]["over"] + gs["cv_V2"]["over"])


def test_reference_route_normalises_to_one() -> None:
    rng = np.random.default_rng(0)
    c = np.abs(rng.normal(size=(11, 8))) + 0.1
    ref = c[3]
    rows = {"a": [0, 1, 2], "b": [3, 4, 5, 6, 7]}
    lv, eq = pcr.level_cost(c, ref, np.ones(8, bool), rows)
    assert np.allclose([lv["a"][3], lv["b"][3], eq[3]], 1.0)


# ------------------------------------------------------------- real partitions (data)


PARTS = [("timetrack", "cpu", "ridge", "prereg_v1.0", 1, 0),
         ("alibaba2018", "cpu", "ridge", "prereg_v1.1", 1, 0),
         ("alibaba2018", "cpu", "snaive", "prereg_v1.0", 1, 0)]  # ties  # fmt: skip


def _has(part) -> bool:
    try:
        return (dr.decision_dir(*part) / "nodes.parquet").exists() and (
            pcr.d040_dir(*part) / "nodes.parquet").exists()  # fmt: skip
    except Exception:
        return False


@pytest.mark.parametrize("part", PARTS, ids=["D1", "D2", "D2-ties"])
def test_endpoints_on_real_partitions(part) -> None:
    if not _has(part):
        pytest.skip("decision stores not available")
    import pandas as pd

    from decision_aware.models.store import partition_dir
    from decision_aware.reconcile.runner import hier_of, recon_dir, to_arrays, train_means

    ds, met, mod, var, f, s = part
    h = hier_of(ds, met)
    H = dr.max_lead(ds)
    rdir = recon_dir(*part)
    man = json.loads((rdir / "manifest.json").read_text())
    fb = train_means(ds, met, f)
    cfg = {"train_means": fb, "middle_level": dr.MIDDLE_LEVEL}
    arr = to_arrays(pd.read_parquet(partition_dir(ds, met, mod, f, s, var) / "part.parquet"), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    lead = man["leads"][0]
    base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
    top = h.level_of.index(h.levels[0])
    st4 = pcr._stored(dr.decision_dir(*part), ["m_bu", "m_td"])
    st40 = pcr._stored(pcr.d040_dir(*part), [pcr.D040_POLICY])
    for meth in ("independent", "bu", "td_fcst", "mint_shrink", "erm"):
        F = dr.route_forecasts(meth, base, h, rdir, lead, H, cfg, P, Q)
        inp = pcr.route_inputs(F, base, h, H, fb)
        # reservations: λ = 1 → Phase 4 M-BU; λ = 0 → Phase 4 M-TD (coherent) / D-040 variant
        m4 = dr.route_margins(base, F, H)["test"]
        a4 = core.td_allocate(m4, top, h.children, fb)
        m40 = dr.route_margins(base, {k: pcr.coherent(v, h.S) for k, v in F.items()}, H)["test"]
        a40 = core.td_allocate(m40, top, h.children, fb)
        bu = core.reservations(F["test"], m4, "m_bu", h.S, a4)
        td = (core.reservations(F["test"], m40, "m_td", h.S, a40) if meth == "independent"
              else core.reservations(F["test"], m4, "m_td", h.S, a4))  # fmt: skip
        for qi in range(len(core.QS)):
            R = pcr.rowset_res(inp, "test", qi, h)
            sc = np.maximum(1.0, np.abs(bu[qi]))
            assert (np.abs(R[-1] - bu[qi]) / sc).max() <= 1e-10, (meth, qi, "bu")
            sc = np.maximum(1.0, np.abs(td[qi]))
            assert (np.abs(R[0] - td[qi]) / sc).max() <= 1e-10, (meth, qi, "td")
            assert pcr.max_incoherence(R, h) <= 1e-8
        # and against the stored node sums
        gs = pcr.grid_sums(inp, h, dr.capacity(ds, met))
        st = st4[(st4.method == meth) & (st4.lead == lead)]
        assert pcr._endpoint_diff(st[st.policy == "m_bu"], gs["test"], 10, h.n) <= 1e-10
        if meth == "independent":
            s40 = st40[(st40.method == meth) & (st40.lead == lead)]
            assert pcr._endpoint_diff(s40, gs["test"], 0, h.n) <= 1e-10
        else:
            assert pcr._endpoint_diff(st[st.policy == "m_td"], gs["test"], 0, h.n) <= 1e-10
