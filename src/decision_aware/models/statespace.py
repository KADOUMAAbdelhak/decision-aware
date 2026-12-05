"""ETS and ARIMA: parameters fitted on the train block, then **held fixed**; the state is
filtered through the whole history and h-step forecasts are made at every origin (no refit).

Filters restart at the start of every gap segment (ETS: level = first value, trend = 0;
ARIMA: residuals 0, differencing restarted). Fitting uses the most recent train segment.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from joblib import Parallel, delayed
from numba import njit

from decision_aware.models.base import Forecaster
from decision_aware.models.data import SeriesView


def last_train_segment(view: SeriesView) -> tuple[int, int]:
    """[a, b) of the most recent gap segment inside the train block."""
    start, end = view.block
    seg = view.seg
    last = end - 1
    while last >= start and seg[last] < 0:
        last -= 1
    s = seg[last]
    a = last
    while a - 1 >= start and seg[a - 1] == s:
        a -= 1
    return a, last + 1


# ------------------------------------------------------------------------------------ ETS


@njit(cache=True)
def _ets_filter(x, seg, alpha, beta, phi):  # pragma: no cover - numba
    T = x.shape[0]
    L = np.full(T, np.nan)
    B = np.full(T, np.nan)
    lvl = 0.0
    tr = 0.0
    prev_seg = -2
    for t in range(T):
        s = seg[t]
        if s < 0 or not np.isfinite(x[t]):
            continue
        if s != prev_seg:
            lvl = x[t]
            tr = 0.0
            prev_seg = s
        else:
            f = lvl + phi * tr
            e = x[t] - f
            lvl = f + alpha * e
            tr = phi * tr + beta * e
        L[t] = lvl
        B[t] = tr
    return L, B


def _fit_ets_node(x: np.ndarray) -> dict[str, Any]:
    from statsforecast.models import AutoETS

    best: dict[str, Any] | None = None
    for spec, damped in (("ANN", False), ("AAN", True)):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = AutoETS(season_length=1, model=spec, damped=damped).fit(x)
        except Exception as exc:
            if best is None:
                best = {"error": repr(exc)}
            continue
        md = m.model_
        par = np.asarray(md["par"], dtype="float64")
        cand = {
            "spec": "A,Ad,N" if damped else "A,N,N",
            "alpha": float(par[0]),
            "beta": float(par[1]) if damped else 0.0,
            "phi": float(par[3]) if damped else 1.0,
            "aicc": float(md["aicc"]),
        }
        if best is None or "aicc" not in best or cand["aicc"] < best["aicc"]:
            best = cand
    assert best is not None
    if "aicc" not in best:
        raise RuntimeError(f"ETS fit failed: {best}")
    return best


class ETS(Forecaster):
    name = "ets"

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        a, b = last_train_segment(train)
        xs = [train.x[a:b, j] for j in range(train.n_nodes)]
        self.params = Parallel(n_jobs=config.get("n_jobs", -1))(
            delayed(_fit_ets_node)(x) for x in xs
        )
        self.info["fit_segment"] = [int(a), int(b)]
        self.info["specs"] = {
            s: sum(p["spec"] == s for p in self.params) for s in ("A,N,N", "A,Ad,N")
        }
        self.chosen = {"selection": "AICc per node between A,N,N and A,Ad,N"}
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        out = np.empty((origins.size, len(leads), history.n_nodes))
        seg = history.seg.astype(np.int64)
        for j, p in enumerate(self.params):
            L, B = _ets_filter(history.x[:, j].copy(), seg, p["alpha"], p["beta"], p["phi"])
            for li, h in enumerate(leads):
                damp = sum(p["phi"] ** k for k in range(1, h + 1))
                out[:, li, j] = L[origins] + damp * B[origins]
        if not np.isfinite(out).all():
            raise ValueError("ETS produced non-finite forecasts")
        return out


# ---------------------------------------------------------------------------------- ARIMA


@njit(cache=True)
def _arima_forecast(x, seg, origins, leads_max, ar, ma, d, mu):  # pragma: no cover - numba
    """CSS filter with fixed coefficients, then h-step forecasts (1..leads_max) at origins.
    Returns (n_origins, leads_max) level forecasts."""
    T = x.shape[0]
    p = ar.shape[0]
    q = ma.shape[0]
    W = np.full(T, np.nan)  # d-th difference
    E = np.zeros(T)  # residuals
    Dlast = np.full((T, d + 1), np.nan)  # differences of order 0..d at t
    prev_seg = -2
    n_in_seg = 0
    for t in range(T):
        s = seg[t]
        if s < 0 or not np.isfinite(x[t]):
            continue
        if s != prev_seg:
            prev_seg = s
            n_in_seg = 0
        Dlast[t, 0] = x[t]
        ok = True
        for k in range(1, d + 1):
            if n_in_seg < k:
                ok = False
                break
            Dlast[t, k] = Dlast[t, k - 1] - Dlast[t - 1, k - 1]
        n_in_seg += 1
        if not ok:
            continue
        W[t] = Dlast[t, d]
        pred = mu
        for i in range(1, p + 1):
            if t - i >= 0 and np.isfinite(W[t - i]) and seg[t - i] == s:
                pred += ar[i - 1] * (W[t - i] - mu)
        for j in range(1, q + 1):
            if t - j >= 0 and seg[t - j] == s:
                pred += ma[j - 1] * E[t - j]
        E[t] = W[t] - pred
    n = origins.shape[0]
    out = np.full((n, leads_max), np.nan)
    wbuf = np.zeros(p + leads_max)
    ebuf = np.zeros(q + leads_max)
    for r in range(n):
        o = origins[r]
        s = seg[o]
        for i in range(p):
            ti = o - (p - 1 - i)
            wbuf[i] = (W[ti] - mu) if (ti >= 0 and seg[ti] == s and np.isfinite(W[ti])) else 0.0
        for j in range(q):
            tj = o - (q - 1 - j)
            ebuf[j] = E[tj] if (tj >= 0 and seg[tj] == s) else 0.0
        for k in range(leads_max):
            ebuf[q + k] = 0.0
        lvls = Dlast[o].copy()
        for k in range(leads_max):
            dev = 0.0
            for i in range(1, p + 1):
                dev += ar[i - 1] * wbuf[p + k - i]
            for j in range(1, q + 1):
                dev += ma[j - 1] * ebuf[q + k - j]
            wbuf[p + k] = dev
            new = np.empty(d + 1)
            new[d] = mu + dev
            for m in range(d - 1, -1, -1):
                new[m] = lvls[m] + new[m + 1]
            lvls = new
            out[r, k] = lvls[0]
    return out


def invert_ma(ma: np.ndarray) -> tuple[np.ndarray, bool]:
    """Invertible representation of an MA polynomial 1 + θ1 z + … + θq z^q (D-028).

    Roots inside the unit circle are replaced by their reciprocals and the polynomial is
    renormalised to a unit constant term; the process has the same autocovariances (an
    observationally equivalent Gaussian model) but the CSS residual recursion used by
    ``_arima_forecast`` is stable. statsforecast may return non-invertible MA estimates;
    its own Kalman forecast tolerates them, a long fixed-coefficient CSS filter does not.
    """
    if ma.size == 0:
        return ma, False
    roots = np.roots(np.r_[1.0, ma][::-1])
    bad = np.abs(roots) < 1.0
    if not bad.any():
        return ma, False
    roots = np.where(bad, 1.0 / np.conj(roots), roots)
    poly = np.real(np.poly(roots))[::-1]  # coefficients of prod (z - r), ascending powers
    poly = poly / poly[0]
    return poly[1:].astype("float64"), True


def _fit_arima_node(x: np.ndarray) -> dict[str, Any]:
    from statsforecast.models import AutoARIMA

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = AutoARIMA(season_length=1).fit(x)
    md = m.model_
    p, q, _P, _Q, _m, d, _D = (int(v) for v in md["arma"])
    coef = {k: float(v) for k, v in md["coef"].items()}
    ar = np.array([coef.get(f"ar{i}", 0.0) for i in range(1, p + 1)])
    ma = np.array([coef.get(f"ma{i}", 0.0) for i in range(1, q + 1)])
    ma, inverted = invert_ma(ma)
    mu = coef.get("intercept", 0.0) if d == 0 else (coef.get("drift", 0.0) if d == 1 else 0.0)
    return {
        "p": p,
        "d": d,
        "q": q,
        "ar": ar.tolist(),
        "ma": ma.tolist(),
        "mu": mu,
        "order": f"({p},{d},{q})",
        "has_drift": "drift" in coef,
        "ma_inverted": inverted,
    }


class ARIMA(Forecaster):
    name = "arima"

    def fit(self, train: SeriesView, val: SeriesView, config: dict[str, Any], seed: int):
        a, b = last_train_segment(train)
        max_len = config.get("max_fit_len")
        if max_len:
            a = max(a, b - int(max_len))
        xs = [train.x[a:b, j] for j in range(train.n_nodes)]
        self.params = Parallel(n_jobs=config.get("n_jobs", -1))(
            delayed(_fit_arima_node)(x) for x in xs
        )
        self.info["fit_segment"] = [int(a), int(b)]
        orders: dict[str, int] = {}
        for prm in self.params:
            orders[prm["order"]] = orders.get(prm["order"], 0) + 1
        self.info["orders"] = orders
        self.info["ma_inverted"] = int(sum(prm["ma_inverted"] for prm in self.params))
        self.chosen = {"selection": "AutoARIMA stepwise (AICc) per node, non-seasonal"}
        return self

    def predict_array(self, history: SeriesView, origins: np.ndarray, leads: list[int]):
        H = max(leads)
        li = np.asarray(leads) - 1
        out = np.empty((origins.size, len(leads), history.n_nodes))
        seg = history.seg.astype(np.int64)
        for j, p in enumerate(self.params):
            f = _arima_forecast(
                history.x[:, j].copy(),
                seg,
                origins.astype(np.int64),
                H,
                np.asarray(p["ar"], dtype="float64"),
                np.asarray(p["ma"], dtype="float64"),
                int(p["d"]),
                float(p["mu"]),
            )
            out[:, :, j] = f[:, li]
        if not np.isfinite(out).all():
            raise ValueError("ARIMA produced non-finite forecasts")
        return out
