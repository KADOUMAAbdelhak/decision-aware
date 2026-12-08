"""Synthetic smoke (Phase 6 B2, CI variant): the whole decision chain on a generated hierarchy,
with no data and no neural models. It runs on every CI runner (`da reproduce --synthetic`).

Chain: base forecasts (persistence, seasonal mean, ridge-like AR(1) fit) → reconciliation
(independent, BU, MinT-shrink, WLS-var) → quantile margins from validation residuals →
reservations (M-IND, M-BU, M-TD) → PCR λ grid with λ* chosen on validation → normalised cost
per level → per-fold selector. The chain runs twice and the two outputs must be byte-identical
(determinism). It also checks invariants the real pipeline relies on: every coherent route is
coherent, PCR λ = 1 / λ = 0 reproduce M-BU / M-TD bit for bit, and M-IND keeps the own margin.
Values are not compared with committed numbers, because BLAS differs across runners."""

from __future__ import annotations

import hashlib
import io
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.decision import core, pcr
from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.reconcile import methods as rm
from decision_aware.select import core as sc

METHODS = ["independent", "bu", "mint_shrink", "wls_var"]
POLICIES = ["m_ind", "m_bu", "m_td", "pcr"]
COHERENT = {"m_bu", "m_td", "pcr"}
UNDER = 10.0  # cost of one unit of unmet demand relative to one unit reserved (r = 10)


def hier() -> rm.Hier:
    bottoms = [f"m{i:02d}" for i in range(12)]
    dom = {b: f"d{int(b[1:]) % 4}" for b in bottoms}
    spec = HierarchySpec(name="syn", metric="cpu", unit="u", bottoms=bottoms,
                         levels={"cluster": dict.fromkeys(bottoms, "c"), "domain": dom})  # fmt: skip
    return rm.Hier.from_spec(spec)


def series(h: rm.Hier, T: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(T)[:, None]
    b = 20 + 5 * np.sin(2 * np.pi * t / 24 + rng.uniform(0, 6, h.m)) + rng.gamma(2.0, 1.0, (T, h.m))
    return b @ h.S.T


def base(Y: np.ndarray, model: str, lead: int, season: int = 24) -> np.ndarray:
    """Point forecast for row t from rows < t − lead + 1 (rows before the first origin: NaN)."""
    F = np.full_like(Y, np.nan)
    if model == "persistence":
        F[lead:] = Y[:-lead]
    elif model == "seasonal_mean":
        for t in range(3 * season, len(Y)):
            F[t] = Y[[t - k * season for k in (1, 2, 3)]].mean(0)
    elif model == "ar1":
        mu = Y[: len(Y) // 3].mean(0)
        x, y = Y[:-lead] - mu, Y[lead:] - mu
        phi = (x * y).sum(0) / np.maximum((x * x).sum(0), 1e-12)
        F[lead:] = mu + phi * (Y[:-lead] - mu)
    else:
        raise ValueError(model)
    return F


def cost(R: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Per-node cost sum: reserved capacity plus UNDER × unmet demand. R (..., T, n)."""
    return (np.maximum(R, 0.0) + UNDER * np.maximum(Y - R, 0.0)).sum(axis=-2)


def chain(seed: int = 0, T: int = 960, folds: int = 2, leads: tuple[int, ...] = (1, 6)
          ) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:  # fmt: skip
    h = hier()
    Y = series(h, T, seed)
    rows = {lv: h.rows(lv) for lv in h.levels}
    valid = np.ones(h.n, bool)
    inv = {"coherence_max": 0.0, "pcr_endpoints_bit_exact": True, "m_ind_own_margin": True}
    recs = []
    block = T // (folds + 2)
    for k in range(1, folds + 1):
        tr = slice(0, block * (k + 1) - block // 2)
        va = slice(tr.stop, block * (k + 1))
        te = slice(va.stop, va.stop + block)
        for model in ("persistence", "seasonal_mean", "ar1"):
            for lead in leads:
                Fall = base(Y, model, lead)
                ok_tr = np.isfinite(Fall[tr]).all(1)
                Ytr, Ftr = Y[tr][ok_tr], Fall[tr][ok_tr]
                # reference route: persistence + its own train-residual top margin (M-IND)
                P = base(Y, "persistence", lead)
                mp = core.quantile_margins((Y - P)[tr][np.isfinite(P[tr]).all(1)])[-1]
                ref_v, ref_t = cost(P[va] + mp, Y[va]), cost(P[te] + mp, Y[te])
                for meth in METHODS:
                    r = rm.make(meth).fit(
                        Ytr - Ftr,
                        Ytr,
                        Ftr,
                        h.S,
                        {"hier": h, "train_means": Ytr.mean(0), "middle_level": "domain"},
                    )
                    Fv, Ft = r.apply(Fall[va]), r.apply(Fall[te])
                    m = core.quantile_margins(Y[va] - Fv)
                    a = core.td_allocate(m, 0, h.children, Ytr.mean(0))
                    for pol in POLICIES:
                        if pol == "pcr":
                            if meth == "independent":
                                continue
                            Rv = pcr.pcr_reservations(Fv, m[-1], a[-1], h.S)
                            Rt = pcr.pcr_reservations(Ft, m[-1], a[-1], h.S)
                            bu = core.reservations(Ft, m, "m_bu", h.S, a)[-1]
                            td = core.reservations(Ft, m, "m_td", h.S, a)[-1]
                            inv["pcr_endpoints_bit_exact"] &= bool(
                                np.array_equal(Rt[-1], bu) and np.array_equal(Rt[0], td)
                            )
                            _, cv = pcr.level_cost(cost(Rv, Y[va]), ref_v, valid, rows)
                            li = pcr.select_lambda(cv)
                            Rv, Rt = Rv[li], Rt[li]
                        else:
                            Rv = core.reservations(Fv, m, pol, h.S, a)[-1]
                            Rt = core.reservations(Ft, m, pol, h.S, a)[-1]
                            if pol == "m_ind":
                                inv["m_ind_own_margin"] &= bool(np.array_equal(Rt, Ft + m[-1]))
                        if pol in COHERENT:
                            c = core.conflict(Rt, h.children)
                            rel = c / np.maximum(1.0, np.abs(Rt[..., list(h.children)]))
                            inv["coherence_max"] = max(inv["coherence_max"], float(rel.max()))
                        _, cv = pcr.level_cost(cost(Rv, Y[va]), ref_v, valid, rows)
                        _, ct = pcr.level_cost(cost(Rt, Y[te]), ref_t, valid, rows)
                        recs.append({"dataset": "syn", "metric": "cpu", "lead": lead,
                                     "scenario": "sla_r10", "fold": k, "model": model,
                                     "method": meth, "policy": pol, "val": float(cv),
                                     "test": float(ct)})  # fmt: skip
    cand = pd.DataFrame(recs)
    return cand, sc.per_fold(cand), inv


def digest(*frames: pd.DataFrame) -> str:
    h = hashlib.sha256()
    for f in frames:
        b = io.StringIO()
        f.to_csv(b, index=False, float_format="%.17g")
        h.update(b.getvalue().encode())
    return h.hexdigest()


def run(seed: int = 0) -> dict[str, Any]:
    c1, s1, inv = chain(seed)
    c2, s2, _ = chain(seed)
    d1, d2 = digest(c1, s1), digest(c2, s2)
    checks = {
        "deterministic (two runs byte-identical)": d1 == d2,
        "coherent routes coherent (≤ 1e-8)": inv["coherence_max"] <= 1e-8,
        "PCR λ=1 / λ=0 equal M-BU / M-TD bit for bit": inv["pcr_endpoints_bit_exact"],
        "M-IND keeps the own margin": inv["m_ind_own_margin"],
        "selector picks one route per cell": len(s1) == c1.groupby([*sc.CELL, "fold"]).ngroups,
    }
    return {"checks": checks, "digest": d1, "candidates": len(c1), "cells": len(s1),
            "routes_chosen": {f"{a}/{b}": int(v) for (a, b), v in s1.groupby(["method", "policy"]).size().items()}}  # fmt: skip
