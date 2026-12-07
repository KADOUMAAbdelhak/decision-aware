"""Decision layer verification (Phase 4 B2, prereg v1.2 E5–E10) on synthetic hierarchies."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats as st

from decision_aware.decision import core
from decision_aware.decision import runner as dr
from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.reconcile import methods as rm


def hier3() -> rm.Hier:
    """cluster -> 3 domains -> 8 machines."""
    bottoms = [f"m{i}" for i in range(8)]
    dom = {b: f"d{int(b[1:]) % 3}" for b in bottoms}
    spec = HierarchySpec(
        name="syn", metric="cpu", unit="u", bottoms=bottoms,
        levels={"cluster": dict.fromkeys(bottoms, "c"), "domain": dom},
    )  # fmt: skip
    return rm.Hier.from_spec(spec)


def incoherence(h: rm.Hier, R: np.ndarray) -> float:
    c = core.conflict(R, h.children)
    absR = np.abs(R[..., list(h.children)])
    return float((c / np.maximum(1.0, absR)).max())


def incoherent_inputs(h: rm.Hier, T: int = 300, seed: int = 0):
    rng = np.random.default_rng(seed)
    F = 50 + rng.normal(size=(T, h.n)) * 5  # independent, incoherent point forecasts
    m = np.abs(rng.normal(size=(len(core.QS), h.n))) * 3
    return F, m


# ------------------------------------------------------------------------------ coherence


@pytest.mark.parametrize("policy", ["m_bu", "m_td"])
def test_bu_and_td_reservations_are_coherent(policy) -> None:
    h = hier3()
    F, m = incoherent_inputs(h)
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    R = core.reservations(F, m, policy, h.S, a)
    assert incoherence(h, R) <= 1e-8


def test_m_ind_reproduces_own_margin_exactly() -> None:
    h = hier3()
    F, m = incoherent_inputs(h)
    R = core.reservations(F, m, "m_ind", h.S)
    assert np.array_equal(R, F[None] + m[:, None, :])


def test_td_on_coherent_points_keeps_top_margin() -> None:
    h = hier3()
    rng = np.random.default_rng(1)
    b = 10 + rng.normal(size=(50, h.m))
    F = b @ h.S.T  # coherent points
    m = np.abs(rng.normal(size=(len(core.QS), h.n)))
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    R = core.reservations(F, m, "m_td", h.S, a)
    assert np.allclose(R[:, :, 0], F[None, :, 0] + m[:, None, 0], rtol=0, atol=1e-10)
    Rb = core.reservations(F, m, "m_bu", h.S)
    assert np.allclose(R[:, :, -h.m :], F[None, :, -h.m :] + a[:, None, -h.m :])
    assert np.allclose(Rb[:, :, -h.m :], F[None, :, -h.m :] + m[:, None, -h.m :])


# ------------------------------------------------------------------------- M-TD allocation


def test_td_children_sum_to_parent_margin() -> None:
    h = hier3()
    _, m = incoherent_inputs(h)
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    for p, ch in h.children.items():
        assert np.allclose(a[:, ch].sum(axis=1), a[:, p], rtol=0, atol=1e-12)


def test_td_positive_part_and_fallback() -> None:
    # D-036: shares from max(m_c, 0); fallback only when every child margin is <= 0
    children = {0: [1, 2]}
    fb = np.array([0.0, 3.0, 1.0])
    m = np.array([[4.0, -1.0, 3.0],  # positive parts 0, 3: all to child 2
                  [4.0, -2.0, 1.0],  # positive parts 0, 1: all to child 2 (registered: fallback)
                  [4.0, 0.0, 0.0],   # all <= 0: fallback 3:1
                  [4.0, -1.0, -5.0],  # all <= 0: fallback 3:1
                  [4.0, 1.0, 3.0]])  # all positive: 1:3  # fmt: skip
    a = core.td_allocate(m, 0, children, fb)
    assert np.allclose(a[:, 1:], [[0.0, 4.0], [0.0, 4.0], [3.0, 1.0], [3.0, 1.0], [1.0, 3.0]])
    assert (a[:, 1:] >= 0).all()


def test_td_registered_rule_is_unbounded_with_mixed_signs() -> None:
    # the registered rule (kept for the D-036 sensitivity analysis) explodes when mixed-sign
    # child margins have a small positive sum; the amended rule stays within [0, parent]
    children = {0: [1, 2]}
    m = np.array([[1.0, -1.0, 1.0 + 1e-9]])
    reg = core.td_allocate(m, 0, children, np.ones(3), registered=True)
    assert np.abs(reg[0, 1:]).max() > 1e8
    assert np.allclose(reg[0, 1:].sum(), 1.0, atol=1e-6)
    new = core.td_allocate(m, 0, children, np.ones(3))
    assert np.allclose(new[0, 1:], [0.0, 1.0])


def test_td_recursive_three_levels_by_hand() -> None:
    # top 0 -> {1, 2}; 1 -> {3, 4}; 2 -> {5}
    children = {0: [1, 2], 1: [3, 4], 2: [5]}
    m = np.array([[10.0, 3.0, 1.0, 1.0, 3.0, 7.0]])
    a = core.td_allocate(m, 0, children, np.ones(6))
    exp = np.array([10.0, 7.5, 2.5, 7.5 * 0.25, 7.5 * 0.75, 2.5])
    assert np.allclose(a[0], exp)


# --------------------------------------------------------------------------- calibration


@pytest.mark.parametrize("qi", range(len(core.QLEVELS)))
def test_violation_rate_within_binomial_bounds(qi) -> None:
    rng = np.random.default_rng(qi)
    n = 3
    Ecal = rng.normal(size=(200_000, n))
    m = core.quantile_margins(Ecal)
    Teval = 20_000
    y = rng.normal(size=(Teval, n))  # ŷ = 0, so e = y
    R = core.reservations(np.zeros((Teval, n)), m, "m_ind", np.eye(n))
    viol = (y[None] > R).mean(axis=1)[qi]
    tau = core.TARGET_VIOL[qi]
    lo, hi = st.binom.ppf([0.005, 0.995], Teval, tau) / Teval
    assert ((viol >= lo) & (viol <= hi)).all(), (viol, lo, hi)


# ------------------------------------------------------------------------------- leakage


def base_block(h: rm.Hier, Tv: int = 400, Tt: int = 200, seed: int = 0):
    rng = np.random.default_rng(seed)

    def mk(T: int, o: int) -> dict[str, np.ndarray]:
        y, f = rng.normal(size=(T, h.n)) + 5, rng.normal(size=(T, h.n)) + 5
        return {"origin_idx": np.arange(o, o + T), "y": y, "yhat": f}

    return {"val": mk(Tv, 0), "test": mk(Tt, 10_000)}


def test_test_margins_ignore_test_actuals() -> None:
    h = hier3()
    base = base_block(h)
    F = {"cross": base["val"]["yhat"], "in": base["val"]["yhat"]}
    m0 = dr.route_margins(base, F, H=10)
    base["test"]["y"] = base["test"]["y"] * 100 + 7
    m1 = dr.route_margins(base, F, H=10)
    for k in m0:
        assert np.array_equal(m0[k], m1[k])


@pytest.mark.parametrize("half", ["V1", "V2"])
def test_validation_margins_ignore_evaluated_half(half) -> None:
    h = hier3()
    base = base_block(h)
    H = 10
    v1, v2, _ = rm_halves(base["val"]["origin_idx"], H)
    F = {"cross": base["val"]["yhat"].copy(), "in": base["val"]["yhat"] + 0.3}
    m0 = dr.route_margins(base, F, H)
    mask = v1 if half == "V1" else v2
    base["val"]["y"][mask] += 50.0
    F["cross"][mask] -= 9.0
    F["in"][mask] += 4.0
    m1 = dr.route_margins(base, F, H)
    assert np.array_equal(m0[half], m1[half])
    other = "V2" if half == "V1" else "V1"
    assert not np.array_equal(m0[other], m1[other])  # the perturbation was visible


def rm_halves(o, H):
    from decision_aware.reconcile.runner import halves

    return halves(o, H)


def test_static_baselines_use_outer_train_only() -> None:
    h = hier3()
    rng = np.random.default_rng(3)
    y = rng.normal(size=(1000, h.n)) + 20
    block = (100, 600)
    s0 = dr.static_profile(y, block, h.S)
    y2 = y.copy()
    y2[:100] += 1e6
    y2[600:] -= 1e6
    s1 = dr.static_profile(y2, block, h.S)
    for k in s0:
        assert np.array_equal(s0[k], s1[k])
    assert np.allclose(s0["static_p95_ind"], np.quantile(y[100:600], 0.95, axis=0))
    assert np.allclose(s0["static_p99_coh"], h.S @ np.quantile(y[100:600], 0.99, axis=0)[-h.m :])


# --------------------------------------------------------------- cost and normalisation


def test_cost_by_hand() -> None:
    R = np.array([[[10.0, 5.0]]])
    y = np.array([[7.0, 9.0]])
    o, u = core.cost_parts(R, y)
    assert np.array_equal(o, [[[3.0, 0.0]]]) and np.array_equal(u, [[[0.0, 4.0]]])
    assert np.array_equal(core.cost(o, u, 10.0), [[[3.0, 40.0]]])


def test_normalisation_excludes_zero_scale_node_but_keeps_it_in_sums() -> None:
    c = np.array([[2.0, 6.0, 100.0], [4.0, 2.0, 100.0]])
    ref = np.array([2.0, 4.0, 0.0])
    valid = np.array([True, True, False])
    v = core.level_mean_norm(c, np.where(ref > 0, ref, 1.0), [0, 1, 2], valid)
    assert np.allclose(v, [(1.0 + 1.5) / 2, (2.0 + 0.5) / 2])
    # M-BU parent includes the excluded bottom's reservation
    S = np.array([[1.0, 1.0], [1.0, 0.0], [0.0, 1.0]])
    F = np.array([[1.0, 2.0, 3.0]])
    m = np.array([[0.0, 1.0, 5.0]])
    R = core.reservations(F, m, "m_bu", S)
    assert R[0, 0, 0] == (2 + 1) + (3 + 5)


def test_persistence_reference_normalises_to_one() -> None:
    rng = np.random.default_rng(5)
    y = rng.normal(size=(500, 4)) + 3
    F = y + rng.normal(size=y.shape)
    m = core.quantile_margins(rng.normal(size=(300, 4)))
    R = core.reservations(F, m, "m_ind", np.eye(4))
    o, u = core.cost_parts(R, y)
    for s in core.scenarios():
        c = core.cost(o[s.qidx], u[s.qidx], s.r)
        ref = c.mean(axis=0)
        assert np.array_equal(c.mean(axis=0) / ref, np.ones(4))
        assert np.isclose(core.level_mean_norm(c, ref, [0, 1, 2, 3], np.ones(4, bool)).mean(), 1)


def test_scenario_grid() -> None:
    sc = core.scenarios()
    assert len(sc) == 12 and core.PRIMARY in {s.sid for s in sc}
    p = next(s for s in sc if s.sid == core.PRIMARY)
    assert core.QLEVELS[p.qidx][:2] == ("sla", 0.05) and p.r == 10
    for s in sc:
        if s.rule == "cm":
            assert np.isclose(core.QS[s.qidx], s.r / (1 + s.r))


# ------------------------------------------------------------------------------- pooling


def test_td_pools_risk_with_independent_child_noise() -> None:
    h = hier3()
    rng = np.random.default_rng(7)
    eb = rng.normal(size=(20_000, h.m))
    E = eb @ h.S.T  # coherent residuals, independent children
    m = core.quantile_margins(E)
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    gap = core.pooling_gap(m, a, h.S, list(h.children))
    sla = [i for i, (r, _, _) in enumerate(core.QLEVELS) if r == "sla"]
    assert (gap[sla] > 0).all()  # M-TD parent margin < M-BU parent margin
    F = np.zeros((10, h.n))
    Rbu = core.reservations(F, m, "m_bu", h.S)
    Rtd = core.reservations(F, m, "m_td", h.S, a)
    assert (Rtd[sla][:, :, 0] < Rbu[sla][:, :, 0]).all()


# ------------------------------------------------------------- real store (data needed)


def _has_store() -> bool:
    try:
        from decision_aware.reconcile.runner import recon_dir

        d = recon_dir("timetrack", "cpu", "ridge", "prereg_v1.0", 1, 0)
        return (d / "manifest.json").exists()
    except Exception:
        return False


@pytest.mark.skipif(not _has_store(), reason="reconciliation store not available")
def test_route_forecasts_match_phase3_store() -> None:
    import json

    import pandas as pd

    from decision_aware.models.store import partition_dir
    from decision_aware.reconcile.runner import (
        hier_of,
        load_reconciled,
        recon_dir,
        to_arrays,
        train_means,
    )

    ds, met, mod, var, f, s = "timetrack", "cpu", "ridge", "prereg_v1.0", 1, 0
    h = hier_of(ds, met)
    rdir = recon_dir(ds, met, mod, var, f, s)
    man = json.loads((rdir / "manifest.json").read_text())
    arr = to_arrays(pd.read_parquet(partition_dir(ds, met, mod, f, s, var) / "part.parquet"), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    cfg = {"train_means": train_means(ds, met, f), "middle_level": "domain"}
    lead = man["leads"][0]
    base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
    for meth in man["methods"]:
        if f"{meth}__{lead}" in man["not_estimable"]:
            continue
        F = dr.route_forecasts(meth, base, h, rdir, lead, man["max_lead"], cfg, P, Q)
        for split, k in (("test", "test"), ("val", "cross")):
            ref = load_reconciled(ds, met, mod, var, f, s, meth, split, lead).to_numpy()
            ok = np.isfinite(ref).all(axis=1)
            assert np.allclose(F[k][ok], ref[ok], rtol=0, atol=1e-9), (meth, split)
        assert np.isfinite(F["in"][np.isfinite(ref).all(axis=1)]).all(), meth


def _has_d2_hierarchy() -> bool:
    try:
        from decision_aware.settings import data_paths

        return (data_paths().processed / "alibaba2018" / "hierarchy_cpu.json").exists()
    except Exception:
        return False


@pytest.mark.skipif(not _has_d2_hierarchy(), reason="D2 processed data not available")
@pytest.mark.parametrize(("metric", "per_machine"), [("cpu", 96.0), ("mem", 100.0)])
def test_d2_capacity_per_node(metric, per_machine) -> None:
    # Phase 4 follow-up (T17): machine = 96 cores / 100 memory units; domain = n_machines ×
    # that; cluster = 205 × that. The per-machine value must equal each selected machine's
    # cpu_num / mem_size, the weight that turns util % into the panel's unit.
    import json

    from decision_aware.decision.runner import capacity
    from decision_aware.reconcile.runner import hier_of
    from decision_aware.settings import data_paths

    h = hier_of("alibaba2018", metric)
    meta = json.loads(
        (data_paths().processed / "alibaba2018" / f"hierarchy_{metric}.json").read_text()
    )
    assert set(meta["weights"].values()) == {per_machine}
    assert h.m == 205 and h.n == 220
    cap = capacity("alibaba2018", metric)
    n_machines = h.S.sum(axis=1)
    assert cap[0] == 205 * per_machine
    np.testing.assert_array_equal(cap, n_machines * per_machine)
    np.testing.assert_array_equal(cap[-h.m :], np.full(h.m, per_machine))


def test_td_parent_margins_come_from_own_parent_residuals() -> None:
    # PHASE4_CHECK2 / D-040: pins the primary Phase 4 behaviour. For an incoherent route the
    # runner calibrates every margin on y − ŷ of the route's own forecasts (``route_margins``
    # → ``calibrate``), so the M-TD top margin is a quantile of y_top − ŷ_top, while the M-TD
    # point part at the top is Σ ŷ_bottom (R = S·R_bottom).
    h = hier3()
    rng = np.random.default_rng(3)
    T = 400
    yb = 10 + rng.normal(size=(T, h.m))
    y = yb @ h.S.T
    F = y + rng.normal(size=(T, h.n))  # incoherent forecasts, independent errors
    F[:, 0] += 5.0  # the route's own top forecast is biased; Σ ŷ_bottom is not
    v1 = np.arange(T) < T // 2
    v2 = ~v1
    m = dr.calibrate(y, F, F, v1, v2)["test"]
    a = core.td_allocate(m, 0, h.children, np.ones(h.n))
    R = core.reservations(F[:2], m, "m_td", h.S, a)
    own = np.quantile(y[:, 0] - F[:, 0], core.QS)  # residuals of ŷ_top
    coh = np.quantile(y[:, 0] - F[:, -h.m :].sum(axis=1), core.QS)  # residuals of Σ ŷ_bottom
    np.testing.assert_allclose(m[:, 0], own, rtol=0, atol=1e-12)
    np.testing.assert_allclose(R[:, :, 0], F[:2, -h.m :].sum(axis=1)[None] + own[:, None],
                               rtol=0, atol=1e-9)  # fmt: skip
    assert np.abs(own - coh).min() > 3.0  # the mismatch is real here (top bias of 5)
