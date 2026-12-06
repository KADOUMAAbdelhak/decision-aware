"""Forecast reconciliation methods (pre-registration v1.0 §7, amendment v1.1 C9).

One interface for every method::

    r = make(name).fit(val_residuals, val_y, val_yhat, S, config)
    reconciled = r.apply(yhat)          # (T, n) -> (T, n)

Matrices are (origins × nodes); node order is S row order (aggregates top-down, bottoms last).
Linear methods expose ``r.P`` (n × n, reconciled = yhat @ P.T) so that reconciled forecasts can
be recomputed deterministically from the stored projection. float64 throughout.

Projection methods (OLS, WLS-struct, WLS-var, MinT-sample, MinT-shrink, robust MinT) use
P = S·G = I − W·U·(U′WU)⁻¹·U′ with U′ = [I_agg, −S_agg] (Wickramasuriya et al. 2019), equal to
S(S′W⁻¹S)⁻¹S′W⁻¹ when W is invertible and its limit when a series has zero residual variance.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, ClassVar

import numpy as np

COND_MAX = 1e10  # MinT-sample: "not estimable" at or above this condition number (C9)
TD_ZERO = 1e-8  # forecast proportions: equal split if |Σ siblings' base| < this (library rule)


class NotEstimableError(ValueError):
    """A method cannot be fitted on this cell (recorded, never replaced by a fallback)."""


# ------------------------------------------------------------------------------ hierarchy


@dataclass
class Hier:
    """Summing matrix with node metadata. ``levels`` top first; ``children[p]`` lists the row
    indices of p's children at the next level down."""

    S: np.ndarray  # (n, m) float64
    nodes: list[str]
    level_of: list[str]
    levels: list[str]
    children: dict[int, list[int]] = field(default_factory=dict)

    @property
    def n(self) -> int:
        return self.S.shape[0]

    @property
    def m(self) -> int:
        return self.S.shape[1]

    @property
    def n_agg(self) -> int:
        return self.n - self.m

    def rows(self, level: str) -> list[int]:
        return [i for i, lv in enumerate(self.level_of) if lv == level]

    @classmethod
    def from_spec(cls, spec: Any) -> Hier:
        Sdf = spec.summing_matrix()
        S = Sdf.to_numpy(dtype=np.float64)
        level_of = [lv for lv, _ in Sdf.index]
        nodes = [nd for _, nd in Sdf.index]
        h = cls(S=S, nodes=nodes, level_of=level_of, levels=list(spec.level_names))
        h.children = _children(S, level_of, h.levels)
        return h


def _children(S: np.ndarray, level_of: list[str], levels: list[str]) -> dict[int, list[int]]:
    out: dict[int, list[int]] = {}
    for up, lo in itertools.pairwise(levels):
        lo_rows = [i for i, lv in enumerate(level_of) if lv == lo]
        for p in (i for i, lv in enumerate(level_of) if lv == up):
            mask = S[p] > 0
            out[p] = [c for c in lo_rows if (S[c] > 0)[mask].any() and not (S[c] > 0)[~mask].any()]
    return out


def u_matrix(S: np.ndarray) -> np.ndarray:
    """U (n × n_agg) with U′S = 0: U′ = [I_agg, −S_agg]."""
    n, m = S.shape
    k = n - m
    return np.concatenate([np.eye(k), -S[:k]], axis=1).T


def projection(S: np.ndarray, W: np.ndarray) -> np.ndarray:
    """P = I − W U (U′WU)⁻¹ U′ (n × n)."""
    U = u_matrix(S)
    WU = W @ U
    A = U.T @ WU
    try:
        X = np.linalg.solve(A, WU.T)  # (k, n) = (U′WU)⁻¹ U′W  (W symmetric)
    except np.linalg.LinAlgError as e:
        raise NotEstimableError(f"U'WU singular: {e}") from e
    return np.eye(S.shape[0]) - X.T @ U.T


# ----------------------------------------------------------------------------- covariances


def shrink_cov(E: np.ndarray) -> tuple[np.ndarray, float]:
    """Schäfer–Strimmer shrinkage of the centred sample covariance (ddof 1) towards its
    diagonal. E: (T, n) residuals. Series with zero variance get zero correlations."""
    T = E.shape[0]
    X = E - E.mean(axis=0)
    S = X.T @ X / (T - 1)
    sd = np.sqrt(np.diag(S))
    ok = sd > 0
    Xs = np.zeros_like(X)
    Xs[:, ok] = X[:, ok] / sd[ok]
    # Var̂(r_ij) = T/(T−1)³ Σ_t (w_tij − w̄_ij)², w_tij = x_ti x_tj (standardised)
    wbar = Xs.T @ Xs / T
    w2 = (Xs**2).T @ (Xs**2) / T  # mean of w_tij²
    var_r = T / (T - 1) ** 3 * T * (w2 - wbar**2)
    R = wbar * T / (T - 1)
    off = ~np.eye(S.shape[0], dtype=bool)
    den = float((R[off] ** 2).sum())
    lam = 1.0 if den == 0 else float(np.clip(var_r[off].sum() / den, 0.0, 1.0))
    W = S.copy()
    W[off] *= 1.0 - lam
    return W, lam


def winsorise(E: np.ndarray, lo: float = 1.0, hi: float = 99.0) -> np.ndarray:
    a, b = np.percentile(E, [lo, hi], axis=0)
    return np.clip(E, a, b)


# ------------------------------------------------------------------------------- methods


class Reconciler:
    name: ClassVar[str]
    linear: ClassVar[bool] = True
    fitted: ClassVar[bool] = False  # uses validation data
    P: np.ndarray | None = None

    def __init__(self) -> None:
        self.info: dict[str, Any] = {}

    def fit(
        self,
        val_residuals: np.ndarray | None,
        val_y: np.ndarray | None,
        val_yhat: np.ndarray | None,
        S: np.ndarray,
        config: dict[str, Any],
    ) -> Reconciler:
        self.S = np.asarray(S, dtype=np.float64)
        self.hier: Hier | None = config.get("hier")
        self._fit(val_residuals, val_y, val_yhat, config)
        return self

    def _fit(self, E, Y, Yh, config) -> None:
        raise NotImplementedError

    def apply(self, yhat: np.ndarray) -> np.ndarray:
        assert self.P is not None
        return np.asarray(yhat, dtype=np.float64) @ self.P.T


class Independent(Reconciler):
    name = "independent"

    def _fit(self, E, Y, Yh, config) -> None:
        self.P = np.eye(self.S.shape[0])


class BottomUp(Reconciler):
    name = "bu"

    def _fit(self, E, Y, Yh, config) -> None:
        n, m = self.S.shape
        J = np.concatenate([np.zeros((m, n - m)), np.eye(m)], axis=1)
        self.P = self.S @ J


class TopDownHist(Reconciler):
    """Bottom j = p_j ŷ_top with p_j = mean(y_j)/mean(y_top) over the outer-train block."""

    name = "td_hist"

    def _fit(self, E, Y, Yh, config) -> None:
        tm = np.asarray(config["train_means"], dtype=np.float64)  # (n,) S order
        n, m = self.S.shape
        top = int(np.argmax(self.S.sum(axis=1)))
        p = tm[n - m :] / tm[top]
        G = np.zeros((m, n))
        G[:, top] = p
        self.P = self.S @ G
        self.info["proportions_sum"] = float(p.sum())


class TopDownFcst(Reconciler):
    """Forecast proportions (Athanasopoulos et al. 2009), top down; per origin (non-linear)."""

    name = "td_fcst"
    linear = False

    def _fit(self, E, Y, Yh, config) -> None:
        assert self.hier is not None
        self.start_level = self.hier.levels[0]

    def apply(self, yhat: np.ndarray) -> np.ndarray:
        assert self.hier is not None
        h = self.hier
        yhat = np.asarray(yhat, dtype=np.float64)
        rec = np.zeros_like(yhat)
        k0 = h.levels.index(self.start_level)
        for i in h.rows(self.start_level):
            rec[:, i] = yhat[:, i]
        for lvl in h.levels[k0:-1]:
            for p in h.rows(lvl):
                ch = h.children[p]
                tot = yhat[:, ch].sum(axis=1)
                small = np.abs(tot) < TD_ZERO
                safe = np.where(small, 1.0, tot)
                prop = np.where(small[:, None], 1.0 / len(ch), yhat[:, ch] / safe[:, None])
                rec[:, ch] = rec[:, [p]] * prop
        # levels above the start level: bottom-up from the reconciled bottoms
        bottoms = rec[:, h.n_agg :]
        full = bottoms @ self.S.T
        return full


class MiddleOut(TopDownFcst):
    """D2: base forecasts at the middle level (fd1); forecast proportions below, sums above."""

    name = "mo"

    def _fit(self, E, Y, Yh, config) -> None:
        assert self.hier is not None
        self.start_level = config["middle_level"]
        if self.start_level not in self.hier.levels[1:-1]:
            raise NotEstimableError(f"no middle level {self.start_level!r} in {self.hier.levels}")


class _Projection(Reconciler):
    fitted = True

    def _cov(self, E, config) -> np.ndarray:
        raise NotImplementedError

    def _fit(self, E, Y, Yh, config) -> None:
        self.W = self._cov(E, config)
        self.P = projection(self.S, self.W)


class OLS(_Projection):
    name = "ols"
    fitted = False

    def _cov(self, E, config) -> np.ndarray:
        return np.eye(self.S.shape[0])


class WLSStruct(_Projection):
    name = "wls_struct"
    fitted = False

    def _cov(self, E, config) -> np.ndarray:
        return np.diag(self.S.sum(axis=1))


class WLSVar(_Projection):
    name = "wls_var"

    def _cov(self, E, config) -> np.ndarray:
        return np.diag(np.mean(np.asarray(E, dtype=np.float64) ** 2, axis=0))


class MinTSample(_Projection):
    name = "mint_sample"

    def _cov(self, E, config) -> np.ndarray:
        E = np.asarray(E, dtype=np.float64)
        W = np.cov(E.T, ddof=1)
        rank = int(np.linalg.matrix_rank(W))
        cond = float(np.linalg.cond(W)) if rank == W.shape[0] else float("inf")
        self.info.update(rank=rank, cond=cond)
        if rank < W.shape[0] or not cond < COND_MAX:
            raise NotEstimableError(f"sample covariance rank {rank}/{W.shape[0]}, cond {cond:.3g}")
        return W


class MinTShrink(_Projection):
    name = "mint_shrink"

    def _cov(self, E, config) -> np.ndarray:
        W, lam = shrink_cov(np.asarray(E, dtype=np.float64))
        self.info["lambda"] = lam
        return W


class RobustMinT(_Projection):
    name = "mint_robust"

    def _cov(self, E, config) -> np.ndarray:
        W, lam = shrink_cov(winsorise(np.asarray(E, dtype=np.float64)))
        self.info["lambda"] = lam
        return W


class ERM(Reconciler):
    """Ben Taieb & Koo (2019) via hierarchicalforecast ``ERM(method="closed")`` fitted on the
    whole fitting set (the library otherwise keeps only the last ``y_hat.shape[1]`` points)."""

    name = "erm"
    fitted = True

    def _fit(self, E, Y, Yh, config) -> None:
        from hierarchicalforecast.methods import ERM as _ERM

        Y = np.asarray(Y, dtype=np.float64)
        Yh = np.asarray(Yh, dtype=np.float64)
        T = Y.shape[0]
        G, _ = _ERM(method="closed")._get_PW_matrices(
            S=self.S, y_hat=np.zeros((self.S.shape[0], T)), y_insample=Y.T, y_hat_insample=Yh.T
        )
        self.P = self.S @ np.asarray(G, dtype=np.float64)

    def apply(self, yhat: np.ndarray) -> np.ndarray:
        assert self.P is not None
        return apply_via_bottom(yhat, self.P, self.S)


def apply_via_bottom(yhat: np.ndarray, P: np.ndarray, S: np.ndarray) -> np.ndarray:
    """ỹ = S (P_bottom ŷ): mathematically ŷ Pᵀ for any P = S G, but the aggregates are exact
    sums of the reconciled bottoms. Used for ERM, whose unregularised G can have large,
    nearly cancelling coefficients, so that computing every row of ŷ Pᵀ separately leaves
    incoherence above the B3 tolerance (D-033)."""
    m = S.shape[1]
    return (np.asarray(yhat, dtype=np.float64) @ P[-m:].T) @ S.T


class NonNegative(Reconciler):
    """argmin_b (ŷ − Sb)′W⁻¹(ŷ − Sb), b ≥ 0, per origin; base forecasts not clipped.

    The unconstrained solution is used wherever it is already non-negative (it is then the
    constrained optimum). Other origins are solved exactly by NNLS (Lawson–Hanson) on the
    whitened system; bottoms with zero residual variance are held at their base forecast
    (limit W_ii → 0, C9). ``qp_rows`` lists the origins that needed the QP."""

    linear = False
    fitted = True
    base_cls: ClassVar[type[_Projection]]

    def _fit(self, E, Y, Yh, config) -> None:
        self.base = self.base_cls().fit(E, Y, Yh, self.S, config)
        self.P = self.base.P
        W = self.base.W
        n, m = self.S.shape
        d = np.diag(W)
        self.pos = d > 0
        zero = np.where(~self.pos)[0]
        if (zero < n - m).any():
            raise NotEstimableError("an aggregate series has zero residual variance")
        self.fixed_b = zero - (n - m)  # bottom columns held at their base forecast
        self.free_b = np.setdiff1d(np.arange(m), self.fixed_b)
        Wp = W[np.ix_(self.pos, self.pos)]
        scale = float(np.mean(np.diag(Wp)))
        self.C = np.linalg.cholesky(Wp / scale)  # whitening: C⁻¹(ŷ − Sb)
        self.qp_rows: np.ndarray = np.zeros(0, dtype=int)

    def apply(self, yhat: np.ndarray) -> np.ndarray:
        from scipy.linalg import solve_triangular
        from scipy.optimize import nnls

        yhat = np.asarray(yhat, dtype=np.float64)
        n, m = self.S.shape
        rec = yhat @ self.P.T
        neg = np.where((rec[:, n - m :] < 0).any(axis=1))[0]
        self.qp_rows = neg
        if neg.size == 0:
            return rec
        Sp = self.S[self.pos]
        A = solve_triangular(self.C, Sp[:, self.free_b], lower=True)
        for t in neg:
            y = yhat[t]
            b = np.zeros(m)
            b[self.fixed_b] = y[n - m + self.fixed_b]
            if (b[self.fixed_b] < 0).any():
                raise NotEstimableError("a zero-variance bottom has a negative base forecast")
            r = y[self.pos] - Sp[:, self.fixed_b] @ b[self.fixed_b]
            c = float(np.max(np.abs(r))) or 1.0
            sol, _ = nnls(A, solve_triangular(self.C, r / c, lower=True), maxiter=50 * m)
            b[self.free_b] = sol * c
            rec[t] = self.S @ b
        return rec


class NonNegOLS(NonNegative):
    name = "nn_ols"
    base_cls = OLS


class NonNegWLSVar(NonNegative):
    name = "nn_wls_var"
    base_cls = WLSVar


class NonNegMinTShrink(NonNegative):
    name = "nn_mint_shrink"
    base_cls = MinTShrink


METHODS: dict[str, type[Reconciler]] = {
    c.name: c
    for c in (
        Independent,
        BottomUp,
        TopDownHist,
        TopDownFcst,
        MiddleOut,
        OLS,
        WLSStruct,
        WLSVar,
        MinTSample,
        MinTShrink,
        NonNegOLS,
        NonNegWLSVar,
        NonNegMinTShrink,
        RobustMinT,
        ERM,
    )
}


def make(name: str) -> Reconciler:
    return METHODS[name]()


def methods_for(dataset: str) -> list[str]:
    """Middle-out only where a middle level exists (D2, middle = fd1)."""
    return [m for m in METHODS if m != "mo" or dataset == "alibaba2018"]
