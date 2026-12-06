"""Reconciliation layer verification (Phase 3 B3) on synthetic hierarchies."""

from __future__ import annotations

import numpy as np
import pytest

from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.reconcile import methods as rm

UNBIASED = ["independent", "bu", "ols", "wls_struct", "wls_var", "mint_sample", "mint_shrink",
            "mint_robust"]  # fmt: skip


def hier3() -> rm.Hier:
    """cluster -> 3 domains -> 8 machines (D2-like 3-level structure)."""
    bottoms = [f"m{i}" for i in range(8)]
    dom = {b: f"d{int(b[1:]) % 3}" for b in bottoms}
    spec = HierarchySpec(
        name="syn", metric="cpu", unit="u", bottoms=bottoms,
        levels={"cluster": dict.fromkeys(bottoms, "c"), "domain": dom},
    )  # fmt: skip
    return rm.Hier.from_spec(spec)


def data(h: rm.Hier, T: int = 400, noise: float = 1.0, seed: int = 0, top_noise: float = 1.0):
    rng = np.random.default_rng(seed)
    b = 10 + np.abs(rng.normal(size=(T, h.m))).cumsum(0) * 0.05 + rng.normal(size=(T, h.m))
    Y = b @ h.S.T
    sd = np.full(h.n, noise)
    sd[0] = top_noise
    Yh = Y + rng.normal(size=Y.shape) * sd
    return Y, Yh


def fit(name: str, h: rm.Hier, Y, Yh, **cfg):
    cfg = {"hier": h, "train_means": Y.mean(0), "middle_level": "domain", **cfg}
    return rm.make(name).fit(Y - Yh, Y, Yh, h.S, cfg)


def incoherence(h: rm.Hier, X: np.ndarray) -> float:
    worst = 0.0
    for p, ch in h.children.items():
        r = np.abs(X[:, p] - X[:, ch].sum(1)) / np.maximum(1.0, np.abs(X[:, p]))
        worst = max(worst, float(r.max()))
    return worst


@pytest.mark.parametrize("name", [m for m in rm.METHODS if m != "independent"])
def test_every_method_returns_coherent_forecasts(name) -> None:
    h = hier3()
    Y, Yh = data(h)
    _, Yt = data(h, seed=1)
    r = fit(name, h, Y, Yh)
    assert incoherence(h, r.apply(Yt)) <= 1e-8


def test_bottom_up_is_exact_sum_of_base_bottoms() -> None:
    h = hier3()
    _, Yh = data(h)
    out = fit("bu", h, *data(h)).apply(Yh)
    np.testing.assert_array_equal(out[:, h.n_agg :], Yh[:, h.n_agg :])
    np.testing.assert_allclose(out, Yh[:, h.n_agg :] @ h.S.T, rtol=0, atol=1e-12)


@pytest.mark.parametrize("name", UNBIASED)
def test_sgs_equals_s_and_coherent_inputs_are_preserved(name) -> None:
    h = hier3()
    Y, Yh = data(h)
    r = fit(name, h, Y, Yh)
    np.testing.assert_allclose(r.P @ h.S, h.S, atol=1e-10)
    coh = np.random.default_rng(3).normal(size=(50, h.m)) @ h.S.T
    np.testing.assert_allclose(r.apply(coh), coh, atol=1e-9)


@pytest.mark.parametrize("name", ["wls_var", "mint_sample", "mint_shrink"])
def test_projection_form_equals_textbook_gls(name) -> None:
    h = hier3()
    Y, Yh = data(h)
    r = fit(name, h, Y, Yh)
    S, Wi = h.S, np.linalg.inv(r.W)
    P_ref = S @ np.linalg.solve(S.T @ Wi @ S, S.T @ Wi)
    np.testing.assert_allclose(r.P, P_ref, rtol=1e-9, atol=1e-11)


def test_shrinkage_matches_hierarchicalforecast(tmp_path) -> None:
    """The library's estimator is compiled with OpenMP; LightGBM (loaded by other tests) ships
    its own libomp, and the two deadlock in one process (D-024 e). Run it in a subprocess."""
    import subprocess
    import sys

    E = np.random.default_rng(0).normal(size=(300, 9)) @ np.random.default_rng(1).normal(
        size=(9, 9)
    )
    E = E * 1e3 + 2.0
    np.save(tmp_path / "e.npy", E)
    code = (
        "import numpy as np, sys\n"
        "from hierarchicalforecast.utils import _shrunk_covariance_schaferstrimmer_no_nans as f\n"
        "E = np.load(sys.argv[1]); np.save(sys.argv[2], f(E.T.copy(), 0.0))\n"
    )
    subprocess.run(
        [sys.executable, "-c", code, str(tmp_path / "e.npy"), str(tmp_path / "w.npy")],
        check=True,
        timeout=300,
    )
    W, _ = rm.shrink_cov(E)
    np.testing.assert_allclose(W, np.load(tmp_path / "w.npy"), rtol=1e-8)


def test_mint_sample_not_estimable_when_rank_deficient() -> None:
    h = hier3()
    Y, Yh = data(h, T=6)  # fewer residual rows than series
    with pytest.raises(rm.NotEstimableError):
        fit("mint_sample", h, Y, Yh)


def test_zero_variance_series_keeps_its_base_forecast() -> None:
    h = hier3()
    Y, Yh = data(h)
    Yh[:, -1] = Y[:, -1]  # perfectly forecast bottom (like m_3603 under persistence)
    for name in ("wls_var", "mint_shrink", "nn_mint_shrink"):
        r = fit(name, h, Y, Yh)
        _, Yt = data(h, seed=4)
        out = r.apply(Yt)
        np.testing.assert_allclose(out[:, -1], Yt[:, -1], rtol=1e-12)
        assert incoherence(h, out) <= 1e-8


@pytest.mark.parametrize("name", ["nn_ols", "nn_wls_var", "nn_mint_shrink"])
def test_nonnegative_variants(name) -> None:
    h = hier3()
    Y, Yh = data(h)
    r = fit(name, h, Y, Yh)
    # already non-negative unconstrained solution -> identical to the linear method
    pos = Yh[:50] + 5.0
    np.testing.assert_array_equal(r.apply(pos), pos @ r.P.T)
    assert r.qp_rows.size == 0
    # push bottoms negative: constrained output is non-negative and coherent
    neg = Yh[:50].copy()
    neg[:, h.n_agg : h.n_agg + 2] = -40.0
    out = r.apply(neg)
    assert r.qp_rows.size > 0
    assert (out >= 0).all()
    assert incoherence(h, out) <= 1e-8
    # KKT: the QP solution is no worse than clipping the unconstrained bottoms
    Wi = np.linalg.inv(r.base.W)
    for t in r.qp_rows[:10]:
        clip = np.clip((neg[t] @ r.P.T)[h.n_agg :], 0, None) @ h.S.T
        f = lambda x, t=t: (neg[t] - x) @ Wi @ (neg[t] - x)  # noqa: E731
        assert f(out[t]) <= f(clip) + 1e-9 * abs(f(clip))


def test_td_forecast_proportions_matches_hierarchicalforecast() -> None:
    from hierarchicalforecast.methods import _get_child_nodes, _reconcile_fcst_proportions

    h = hier3()
    _, Yh = data(h)
    tags = {lv: np.array(h.rows(lv)) for lv in h.levels}
    nodes = _get_child_nodes(h.S, tags)
    ref = np.stack(
        [_reconcile_fcst_proportions(h.S, Yh[t][:, None], tags, nodes, [0])[:, 0]
         for t in range(20)]
    )  # fmt: skip
    out = fit("td_fcst", h, *data(h)).apply(Yh[:20])
    np.testing.assert_allclose(out, ref, rtol=1e-12)


def test_middle_out_keeps_middle_level_and_sums_above() -> None:
    h = hier3()
    _, Yh = data(h)
    out = fit("mo", h, *data(h)).apply(Yh)
    dom = h.rows("domain")
    np.testing.assert_allclose(out[:, dom], Yh[:, dom], rtol=1e-12)
    np.testing.assert_allclose(out[:, 0], Yh[:, dom].sum(1), rtol=1e-12)


def test_td_hist_uses_train_mean_shares() -> None:
    h = hier3()
    Y, Yh = data(h)
    r = fit("td_hist", h, Y, Yh)
    out = r.apply(Yh)
    p = Y.mean(0)[h.n_agg :] / Y.mean(0)[0]
    np.testing.assert_allclose(out[:, h.n_agg :], Yh[:, [0]] * p, rtol=1e-12)


def test_erm_closed_form_reproduces_least_squares() -> None:
    h = hier3()
    Y, Yh = data(h)
    r = fit("erm", h, Y, Yh)
    B = Y[:, h.n_agg :]  # true bottoms: closed form regresses them on all base forecasts
    G = np.linalg.lstsq(Yh, B, rcond=None)[0].T
    np.testing.assert_allclose(r.P, h.S @ G, rtol=1e-6, atol=1e-8)


def test_erm_coherent_when_ill_conditioned() -> None:
    """D-033: nearly coherent base forecasts make the ERM regressors nearly collinear, so G
    has huge cancelling coefficients (~1e9 here); computing each row of ŷ Pᵀ separately then
    breaks coherence (~6e-7, as on D2 mem DLinear). Applying via the bottoms must meet B3."""
    h = hier3()
    Y, _ = data(h, T=300)
    rng = np.random.default_rng(3)

    def near_coherent():
        b = Y[:, h.n_agg :] + rng.normal(size=(300, h.m))
        return b @ h.S.T + 1e-10 * rng.normal(size=Y.shape)

    r = fit("erm", h, Y, near_coherent())
    X = near_coherent()
    out = r.apply(X)
    assert np.abs(r.P).max() > 1e8  # the ill-conditioned regime is actually exercised
    for p, ch in h.children.items():
        assert np.all(
            np.abs(out[:, p] - out[:, ch].sum(1)) <= 1e-8 * np.maximum(1, np.abs(out[:, p]))
        )
    np.testing.assert_allclose(out, X @ r.P.T, rtol=1e-5, atol=1e-5 * np.abs(out).max())


def test_mint_shrink_beats_independent_on_noisy_top_in_expectation() -> None:
    """Known noisy base forecasts at the top: MinT-shrink lowers top-level MSE on average
    over 200 simulations."""
    h = hier3()
    gain = []
    for s in range(200):
        Y, Yh = data(h, T=300, noise=0.5, top_noise=4.0, seed=s)
        Yt, Yht = data(h, T=100, noise=0.5, top_noise=4.0, seed=10_000 + s)
        out = fit("mint_shrink", h, Y, Yh).apply(Yht)
        gain.append(np.mean((Yht[:, 0] - Yt[:, 0]) ** 2) - np.mean((out[:, 0] - Yt[:, 0]) ** 2))
    gain = np.asarray(gain)
    assert gain.mean() > 0 and gain.mean() > 3 * gain.std() / np.sqrt(gain.size)


# ------------------------------------------------------------------------------ runner


def _cell(h, seed=0):
    Y, Yh = data(h, T=300, seed=seed)
    o = np.arange(1000, 1300)
    return {"origin_idx": o, "y": Y, "yhat": Yh}


def test_reconciled_test_output_ignores_test_actuals_and_val_is_cross_fitted() -> None:
    from decision_aware.reconcile.runner import halves, reconcile_cell

    h = hier3()
    val, test = _cell(h, 0), _cell(h, 1)
    cfg = {"train_means": val["y"].mean(0), "middle_level": "domain"}
    names = list(rm.METHODS)
    a = reconcile_cell(val, test, h, cfg, H=10, methods=names)
    test2 = {**test, "y": test["y"] + np.random.default_rng(9).normal(0, 100, test["y"].shape)}
    b = reconcile_cell(val, test2, h, cfg, H=10, methods=names)
    v1, v2, _ = halves(val["origin_idx"], 10)
    assert (~v1 & ~v2).sum() == 10
    for n in names:
        np.testing.assert_array_equal(a["methods"][n]["test"], b["methods"][n]["test"])
        vo = a["methods"][n]["val"]
        assert np.isnan(vo[~v1 & ~v2]).all() and np.isfinite(vo[v1 | v2]).all()
    # cross-fitting: V2 output of a fitted method depends only on V1 data
    val3 = {**val, "y": val["y"].copy()}
    val3["y"][v2] += np.random.default_rng(7).normal(0, 5.0, val3["y"][v2].shape)
    c = reconcile_cell(val3, test, h, cfg, H=10, methods=["mint_shrink", "erm"])
    for n in ("mint_shrink", "erm"):
        np.testing.assert_array_equal(c["methods"][n]["val"][v2], a["methods"][n]["val"][v2])
        assert not np.allclose(c["methods"][n]["val"][v1], a["methods"][n]["val"][v1])


def test_matrix_metrics_equal_phase2_metrics() -> None:
    import pandas as pd

    from decision_aware.eval.matrix_metrics import node_table, origin_loss
    from decision_aware.eval.metrics import node_metrics, per_origin_scaled_loss

    h = hier3()
    c = _cell(h, 2)
    rng = np.random.default_rng(5)
    sm = np.abs(rng.normal(1, 0.2, h.n))
    sm[3] = 0.0  # zero-scale node (D-027)
    q90, q95 = np.quantile(c["y"], 0.6, axis=0), np.quantile(c["y"], 0.8, axis=0)
    T = c["y"].shape[0]
    df = pd.DataFrame({
        "node_id": np.tile(h.nodes, T), "level": np.tile(h.level_of, T),
        "origin_idx": np.repeat(c["origin_idx"], h.n), "origin_ts": 0.0, "lead": 1,
        "split": "test", "y_hat": c["yhat"].ravel(), "y_true": c["y"].ravel(),
    })  # fmt: skip
    sc = pd.DataFrame({"node_id": h.nodes, "lead": 1, "scale_mae": sm, "scale_mse": sm**2,
                       "q90": q90, "q95": q95})  # fmt: skip
    ref = node_metrics(df, sc).set_index("node_id").loc[h.nodes]
    got = node_table(c["y"], c["yhat"], h.nodes, h.level_of, sm, sm**2, q90, q95)
    got = got.set_index("node_id")
    for col in got.columns:
        if col in ("level", "n"):
            continue
        np.testing.assert_allclose(
            got[col].to_numpy(float), ref[col].to_numpy(float), rtol=1e-12, equal_nan=True
        )
    ro = per_origin_scaled_loss(df, sc).sort_values(["level", "origin_idx"])
    go = origin_loss(c["y"], c["yhat"], h.level_of, sm, c["origin_idx"])
    go = go.sort_values(["level", "origin_idx"])
    np.testing.assert_allclose(go.loss.to_numpy(), ro.loss.to_numpy(), rtol=1e-12)
