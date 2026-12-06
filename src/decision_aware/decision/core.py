"""Decision layer (Phase 4, prereg v1.2 E5–E10): margins, margin policies, static profiles,
costs, reservation conflicts and pooling gaps. Pure functions on arrays in S node order
(aggregates first, bottoms last), vectorised over margin levels × origins × nodes.

Shapes: k = margin levels (``QLEVELS``), T = origins, n = nodes, m = bottoms.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# (rule, parameter, quantile of the residual e = y − ŷ, target violation rate P(y > R))
QLEVELS: list[tuple[str, float, float]] = [
    ("sla", 0.01, 0.99),
    ("sla", 0.05, 0.95),
    ("cm", 1.0, 1 / 2),
    ("cm", 5.0, 5 / 6),
    ("cm", 10.0, 10 / 11),
    ("cm", 20.0, 20 / 21),
]
QS = np.array([q for _, _, q in QLEVELS])
TARGET_VIOL = 1 - QS
RATIOS = (1.0, 5.0, 10.0, 20.0)
POLICIES = ("m_ind", "m_bu", "m_td")
STATIC = ("static_p95_ind", "static_p95_coh", "static_p99_ind", "static_p99_coh")


@dataclass(frozen=True)
class Scenario:
    sid: str
    rule: str
    qidx: int  # index into QLEVELS
    r: float


def scenarios() -> list[Scenario]:
    """12 scenarios (E8): SLA τ ∈ {1 %, 5 %} × r ∈ {1, 5, 10, 20}, and cost-matched at each r."""
    out = []
    for qi, (rule, par, _) in enumerate(QLEVELS):
        if rule == "sla":
            for r in RATIOS:
                out.append(Scenario(f"sla{int(par * 100)}_r{int(r)}", "sla", qi, r))
        else:
            out.append(Scenario(f"cm_r{int(par)}", "cm", qi, par))
    return out


PRIMARY = "sla5_r10"


def quantile_margins(E: np.ndarray, qs: np.ndarray = QS) -> np.ndarray:
    """Per-node residual quantiles (type 7). E: (T, n) residuals y − ŷ → (k, n)."""
    E = np.asarray(E, dtype=np.float64)
    if not np.isfinite(E).all():
        raise ValueError("non-finite calibration residuals")
    return np.quantile(E, qs, axis=0)


def td_allocate(
    m: np.ndarray,
    top: int,
    children: dict[int, list[int]],
    fallback: np.ndarray,
    registered: bool = False,
) -> np.ndarray:
    """M-TD allocation (E6 as amended by D-036): the top node keeps its own margin; each
    parent's allocated margin goes to its children in proportion to the **positive parts** of
    their own margins, max(m_c, 0), or — when every child margin is ≤ 0 — in proportion to
    ``fallback`` (outer-train mean levels). Shares are therefore in [0, 1]. Recursive from the
    top (``children`` is ordered top level first). m: (k, n) → allocated a: (k, n).

    The registered rule (shares m_c / Σ m_c, fallback only when Σ m_c ≤ 0) is kept as
    ``registered=True`` for the D-036 sensitivity analysis: with mixed-sign child margins
    and a small positive sum its shares are unbounded."""
    m = np.asarray(m, dtype=np.float64)
    a = np.full_like(m, np.nan)
    a[:, top] = m[:, top]
    for p, ch in children.items():
        mc = m[:, ch] if registered else np.maximum(m[:, ch], 0.0)
        s = mc.sum(axis=1, keepdims=True)
        fb = np.asarray(fallback, dtype=np.float64)[ch]
        fb = fb / fb.sum() if fb.sum() > 0 else np.full(len(ch), 1 / len(ch))
        pos = s > 0
        w = np.where(pos, mc / np.where(pos, s, 1.0), fb[None, :])
        a[:, ch] = a[:, [p]] * w
    return a


def reservations(F: np.ndarray, m: np.ndarray, policy: str, S: np.ndarray,
                 a: np.ndarray | None = None) -> np.ndarray:  # fmt: skip
    """R (k, T, n) for point forecasts F (T, n) and margins m (k, n).
    M-IND: R = F + m. M-BU / M-TD: bottom R = F_b + m_b (own) or + a_b (allocated); every
    node R = S · R_bottom (built from the bottoms, E6 — coherent for every route)."""
    F = np.asarray(F, dtype=np.float64)
    nb = S.shape[1]
    if policy == "m_ind":
        return F[None, :, :] + m[:, None, :]
    if policy == "m_bu":
        mb = m[:, -nb:]
    elif policy == "m_td":
        if a is None:
            raise ValueError("M-TD needs allocated margins")
        mb = a[:, -nb:]
    else:
        raise ValueError(policy)
    Rb = F[None, :, -nb:] + mb[:, None, :]
    return Rb @ S.T


def static_levels(y_train: np.ndarray, qs: tuple[float, ...] = (0.95, 0.99)) -> np.ndarray:
    """Outer-train quantiles of y per node over joint-observed rows → (len(qs), n)."""
    y = np.asarray(y_train, dtype=np.float64)
    y = y[np.isfinite(y).all(axis=1)]
    return np.quantile(y, qs, axis=0)


def static_reservations(qlev: np.ndarray, S: np.ndarray) -> dict[str, np.ndarray]:
    """Static profiles (E7): independent (every node its own quantile) and coherent (bottoms
    their own quantile, parents = Σ). qlev: (2, n) for p95, p99 → name → R (n,)."""
    nb = S.shape[1]
    out = {}
    for i, q in enumerate(("p95", "p99")):
        out[f"static_{q}_ind"] = qlev[i].copy()
        out[f"static_{q}_coh"] = S @ qlev[i, -nb:]
    return out


def cost_parts(R: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Over- and under-provisioning max(R − y, 0), max(y − R, 0); R (..., T, n), y (T, n)."""
    d = R - y
    return np.maximum(d, 0.0), np.maximum(-d, 0.0)


def cost(over: np.ndarray, under: np.ndarray, r: float) -> np.ndarray:
    """Per-origin cost with c_over = 1, c_under = r (E8)."""
    return over + r * under


def conflict(R: np.ndarray, children: dict[int, list[int]]) -> np.ndarray:
    """|R_parent − Σ R_children| per parent: R (..., T, n) → (..., T, n_parents)."""
    cols = [R[..., p] - R[..., ch].sum(axis=-1) for p, ch in children.items()]
    return np.abs(np.stack(cols, axis=-1))


def pooling_gap(m: np.ndarray, a: np.ndarray, S: np.ndarray, parents: list[int]) -> np.ndarray:
    """R^{M-BU} − R^{M-TD} at each parent; both are built from the bottoms with the same
    point forecasts, so the gap is Σ_{b under p} (m_b − a_b), constant over origins → (k, P)."""
    nb = S.shape[1]
    return (m[:, -nb:] - a[:, -nb:]) @ S[parents].T


def level_mean_norm(c: np.ndarray, ref: np.ndarray, rows: list[int], valid: np.ndarray
                    ) -> np.ndarray:  # fmt: skip
    """Per-origin normalised cost averaged over the valid nodes of one level.
    c (T, n) costs, ref (n,) mean reactive cost per node → (T,)."""
    sel = [i for i in rows if valid[i]]
    if not sel:
        return np.full(c.shape[0], np.nan)
    return (c[:, sel] / ref[sel]).mean(axis=1)
