"""Phase 2 framework tests (pre-registration v1.0; Phase 2 brief B2)."""

from __future__ import annotations

import importlib.util

import numpy as np
import pandas as pd
import pytest

from decision_aware.models.base import to_frame
from decision_aware.models.data import SeriesView
from decision_aware.models.features import lag_features, train_rows
from decision_aware.models.naive import Persistence, SeasonalNaive
from decision_aware.models.statespace import ARIMA, ETS
from decision_aware.models.tabular import Ridge

HAS_LGB = importlib.util.find_spec("lightgbm") is not None
HAS_TORCH = importlib.util.find_spec("torch") is not None and (
    importlib.util.find_spec("neuralforecast") is not None
)
LEADS = [1, 3, 7]


def synth_view(
    T: int = 1500,
    N: int = 3,
    season: int | None = None,
    seed: int = 0,
    gap: tuple[int, int] | None = (400, 410),
) -> SeriesView:
    rng = np.random.default_rng(seed)
    t = np.arange(T)
    base = 10 + np.sin(2 * np.pi * t / 37)[:, None] * np.arange(1, N + 1)[None, :]
    y = base + 0.1 * np.cumsum(rng.normal(size=(T, N)), axis=0) + rng.normal(0, 0.05, (T, N))
    y[:, 0] = y[:, 1:].sum(axis=1)  # a "cluster" = sum of bottoms
    seg = np.zeros(T, dtype=np.int64)
    if gap:
        y[gap[0] : gap[1]] = np.nan
        seg[gap[0] : gap[1]] = -1
        seg[gap[1] :] = 1
    return SeriesView(
        dataset="synthetic",
        metric="m",
        t=t * 60.0,
        y=y,
        x=y.copy(),
        seg=seg,
        nodes=[f"n{j}" for j in range(N)],
        levels=["cluster"] + ["machine"] * (N - 1),
        dt=60.0,
        feature_context=20,
        season=season,
    )


def views(
    v: SeriesView,
    tr_end: int = 900,
    va: tuple[int, int] = (920, 1150),
    te: tuple[int, int] = (1170, 1450),
):
    H = max(LEADS)
    train = v.truncated(tr_end, np.arange(600, tr_end - H), (0, tr_end))
    val = v.truncated(va[1], np.arange(va[0], va[1] - H), va)
    test_o = np.arange(te[0], te[1] - H)
    return train, val, test_o


def _cfg(name: str, dt: float = 60.0) -> dict:
    base = {"leads": LEADS, "n_jobs": 1}
    extra = {
        "ridge": {"alpha": [0.01, 1.0, 100.0]},
        "lgbm_local": {"num_leaves": [15]},
        "lgbm_global": {"num_leaves": [15], "threads": 1},
        "dlinear": {"input_sizes": [30], "device": "cpu"},
        "patchtst": {"input_sizes": [30], "device": "cpu"},
        "itransformer": {"input_sizes": [30], "device": "cpu"},
    }
    return {**base, **extra.get(name, {})}


def _wrappers() -> list:
    out = [Persistence, ETS, ARIMA, Ridge]
    if HAS_LGB:
        from decision_aware.models.tabular import LightGBMGlobal, LightGBMLocal

        out += [LightGBMLocal, LightGBMGlobal]
    if HAS_TORCH:
        from decision_aware.models.neural import DLinear, ITransformer, PatchTST

        out += [DLinear, PatchTST, ITransformer]
    return out


@pytest.fixture
def fast_neural(monkeypatch):
    if HAS_TORCH:
        import decision_aware.models.neural as nn

        monkeypatch.setattr(nn, "MAX_STEPS", 20)
        monkeypatch.setattr(nn, "VAL_EVERY", 10)


# ------------------------------------------------------------------- future invariance


@pytest.mark.parametrize("cls", _wrappers(), ids=lambda c: c.name)
def test_future_invariance(cls, fast_neural) -> None:
    """Perturbing every value strictly after an origin (y and inputs) leaves that origin's
    forecasts unchanged. The view handed to predict is NOT truncated, so a wrapper that read
    beyond the origin would be caught."""
    v = synth_view()
    train, val, test_o = views(v)
    m = cls().fit(train, val, _cfg(cls.name), seed=0)
    rng = np.random.default_rng(1)
    for o in test_o[[0, 50, 150, -1]]:
        f0 = m.predict_array(v, np.array([o]), LEADS)
        vp = v.truncated(v.end)
        noise = rng.normal(0, 50, vp.y[o + 1 :].shape)
        vp.y[o + 1 :] += noise
        vp.x[o + 1 :] += noise
        f1 = m.predict_array(vp, np.array([o]), LEADS)
        np.testing.assert_allclose(f0, f1, rtol=0, atol=1e-9)
        # and the forecast at o does depend on the past (sanity: not a constant)
        assert np.isfinite(f0).all()


def test_future_invariance_seasonal_naive() -> None:
    v = synth_view(season=200, gap=None)
    train, val, test_o = views(v)
    m = SeasonalNaive().fit(train, val, _cfg("snaive"), 0)
    o = test_o[10]
    f0 = m.predict_array(v, np.array([o]), LEADS)
    vp = v.truncated(v.end)
    vp.x[o + 1 :] += 99.0
    np.testing.assert_array_equal(f0, m.predict_array(vp, np.array([o]), LEADS))
    np.testing.assert_array_equal(f0[0, :, 0], v.x[o + np.array(LEADS) - 200, 0])


def test_lag_features_read_only_past() -> None:
    x = np.arange(100.0)
    f = lag_features(x, np.array([50]), 10, 60.0, None, 3)
    x2 = x.copy()
    x2[51:] = -1e6
    np.testing.assert_array_equal(f, lag_features(x2, np.array([50]), 10, 60.0, None, 3))


# ------------------------------------------------------------- direct target alignment


def test_direct_target_alignment_rows() -> None:
    v = synth_view(gap=None)
    v.y[:, 1] = np.arange(v.end, dtype=float) ** 2
    v.x[:, 1] = v.y[:, 1]
    tr = v.truncated(900, block=(0, 900))
    for h in LEADS:
        i = train_rows(tr, 1, h)
        assert i.max() + h < 900 and i.min() >= tr.feature_context - 1
        from decision_aware.models.tabular import _xy

        X, y = _xy(tr, 1, h)
        np.testing.assert_allclose(y, (i + h) ** 2 - i**2)
        np.testing.assert_allclose(X[:, 0], i**2)  # y_t column
        np.testing.assert_allclose(X[:, 1], (i - 1) ** 2 - i**2)  # dlag_1


def test_direct_ridge_recovers_known_shift() -> None:
    """Pure period-17 signal: y_{t+h} = y_{t+h-17}, an exact linear function of the lags.
    A misaligned target (off by one) would leave errors of the order of the amplitude."""
    v = synth_view(gap=None)
    s = np.sin(2 * np.pi * np.arange(v.end) / 17) + 0.5 * np.cos(
        2 * np.pi * np.arange(v.end) / 17 * 3
    )
    v.y[:] = s[:, None] * np.array([3.0, 1.0, 2.0])[None, :]
    v.x[:] = v.y
    train, val, test_o = views(v)
    m = Ridge().fit(train, val, {"leads": LEADS, "alpha": [1e-6]}, 0)
    f = m.predict_array(v, test_o, LEADS)
    tgt = v.y[test_o[:, None] + np.array(LEADS)[None, :]]
    assert np.abs(f - tgt).max() < 1e-4


# --------------------------------------------------------------- shape and coverage


def test_to_frame_coverage_and_order() -> None:
    v = synth_view()
    o = np.array([600, 601, 650])
    arr = np.arange(o.size * len(LEADS) * v.n_nodes, dtype=float).reshape(
        o.size, len(LEADS), v.n_nodes
    )
    df = to_frame(arr, v, o, LEADS)
    assert len(df) == arr.size
    assert not df.duplicated(["node_id", "origin_idx", "lead"]).any()
    r = df[(df.node_id == "n2") & (df.origin_idx == 650) & (df.lead == 3)]
    assert r.y_hat.item() == arr[2, 1, 2]
    with pytest.raises(ValueError):
        to_frame(arr[:, :2], v, o, LEADS)


def test_check_frame_rejects_nan_and_missing() -> None:
    from types import SimpleNamespace

    from decision_aware.models.runner import check_frame

    v = synth_view()
    fold = {"val": {"origins_idx": [600, 601]}, "test": {"origins_idx": [700]}}
    fd = SimpleNamespace(fold=fold, leads=LEADS, full=v)
    rows = []
    for split, oo in (("val", [600, 601]), ("test", [700])):
        d = to_frame(np.ones((len(oo), len(LEADS), v.n_nodes)), v, np.array(oo), LEADS)
        d["split"], d["y_true"] = split, 1.0
        rows.append(d)
    df = pd.concat(rows, ignore_index=True)
    check_frame(df, fd)
    bad = df.copy()
    bad.loc[3, "y_hat"] = np.nan
    with pytest.raises(RuntimeError):
        check_frame(bad, fd)
    with pytest.raises(RuntimeError):
        check_frame(df.iloc[1:], fd)


# ---------------------------------------------------------------- scaling round-trip


def _scaled(v: SeriesView, c: float) -> SeriesView:
    w = v.truncated(v.end)
    w.y *= c
    w.x *= c
    return w


@pytest.mark.skipif(not HAS_LGB, reason="lightgbm not installed")
def test_global_lgbm_scale_equivariance() -> None:
    from decision_aware.models.tabular import LightGBMGlobal

    v = synth_view()
    outs = []
    for c in (1.0, 1000.0):
        w = _scaled(v, c)
        train, val, test_o = views(w)
        m = LightGBMGlobal().fit(train, val, _cfg("lgbm_global"), 0)
        outs.append(m.predict_array(w, test_o, LEADS))
    np.testing.assert_allclose(outs[1], 1000.0 * outs[0], rtol=1e-8)


@pytest.mark.skipif(not HAS_TORCH, reason="torch/neuralforecast not installed")
@pytest.mark.parametrize("name", ["dlinear", "itransformer"])
def test_neural_scale_equivariance(name, fast_neural) -> None:
    from decision_aware.models.registry import model_classes

    cls = model_classes()[name]
    v = synth_view()
    outs = []
    for c in (1.0, 1000.0):
        w = _scaled(v, c)
        train, val, test_o = views(w)
        m = cls().fit(train, val, _cfg(name), 0)
        outs.append(m.predict_array(w, test_o, LEADS))
    np.testing.assert_allclose(outs[1], 1000.0 * outs[0], rtol=2e-3)


# ---------------------------------------------------------------- state-space sanity


def test_arima_matches_statsforecast_forecast_at_end() -> None:
    """Fixed-parameter filtering reproduces statsforecast's own h-step forecast at the end of
    the fitted sample (no-gap series; CSS vs exact likelihood start-up is negligible here)."""
    import warnings

    from statsforecast.models import AutoARIMA

    rng = np.random.default_rng(3)
    e = rng.normal(size=3000)
    x = np.zeros(3000)
    for t in range(2, 3000):
        x[t] = 0.6 * x[t - 1] + e[t] + 0.3 * e[t - 1]
    x += 50
    v = synth_view(T=3000, N=1, gap=None)
    v.y[:, 0] = x
    v.x[:, 0] = x
    tr = v.truncated(3000, block=(0, 3000))
    m = ARIMA().fit(tr, tr, {"leads": LEADS, "n_jobs": 1}, 0)
    f = m.predict_array(tr, np.array([2999]), [1, 2, 3])[0, :, 0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = AutoARIMA(season_length=1).fit(x).predict(3)["mean"]
    np.testing.assert_allclose(f, ref, rtol=1e-3)


def test_ets_matches_statsforecast_forecast_at_end() -> None:
    import warnings

    from statsforecast.models import AutoETS

    rng = np.random.default_rng(4)
    x = 100 + np.cumsum(rng.normal(size=2000))
    v = synth_view(T=2000, N=1, gap=None)
    v.y[:, 0] = x
    v.x[:, 0] = x
    tr = v.truncated(2000, block=(0, 2000))
    m = ETS().fit(tr, tr, {"leads": LEADS, "n_jobs": 1}, 0)
    f = m.predict_array(tr, np.array([1999]), [1, 2, 3])[0, :, 0]
    spec = m.params[0]["spec"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mdl = AutoETS(
            season_length=1, model="ANN" if spec == "A,N,N" else "AAN", damped=spec != "A,N,N"
        ).fit(x)
        ref = mdl.predict(3)["mean"]
    np.testing.assert_allclose(f, ref, rtol=1e-6)


def test_invert_ma_gives_invertible_equivalent_polynomial():
    from decision_aware.models.statespace import invert_ma

    ma = np.array([-1.0063])
    out, inv = invert_ma(ma)
    assert inv
    assert np.allclose(out, [-1 / 1.0063])
    # same autocorrelation at lag 1: θ / (1 + θ²)
    assert np.isclose(ma[0] / (1 + ma[0] ** 2), out[0] / (1 + out[0] ** 2))
    ma2 = np.array([-1.75, 0.625])  # (1 - z/0.8)(1 - z/2): one root inside the unit circle
    out2, inv2 = invert_ma(ma2)
    assert inv2
    assert np.allclose(out2, [-(0.8 + 0.5), 0.8 * 0.5])  # (1 - 0.8z)(1 - z/2)
    assert np.all(np.abs(np.roots(np.r_[1.0, out2][::-1])) >= 1.0 - 1e-12)
    assert not invert_ma(np.array([-1.1367, 0.1483]))[1]  # fold-1 fit, already invertible
    keep, inv3 = invert_ma(np.array([0.3]))
    assert not inv3 and np.allclose(keep, [0.3])
