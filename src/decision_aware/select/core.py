"""Selector logic on candidate tables (prereg v1.3 F4); pure pandas, no store access.

A *candidate table* has one row per (dataset, metric, lead, scenario, fold, model, method,
policy) with the seed-averaged, level-equal normalised cost on validation (``val``) and test
(``test``). Static profiles are candidates with model ``static``, method = profile name and
policy ``static``; PCR(λ*) is policy ``pcr``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CELL = ["dataset", "metric", "lead", "scenario"]
ROUTE = ["model", "method", "policy"]
TIE_RTOL = 1e-12
PCR = "pcr"


def seed_level_equal(lv: pd.DataFrame, by: list[str], col: str = "cost_norm") -> pd.DataFrame:
    """Level table (one row per ... × level × seed) → mean over seeds per level, then the
    equal-weight mean over levels (E9, F3 'neural routes scored as the mean over seeds')."""
    per_level = lv.groupby([*by, "level"], as_index=False, observed=True)[col].mean()
    return per_level.groupby(by, as_index=False, observed=True)[col].mean()


def _pick(g: pd.DataFrame, col: str) -> pd.Series:
    """Row with the lowest ``col``; ties within TIE_RTOL relative → lexical (model, method,
    policy). Rows with a missing cost are not eligible."""
    g = g[np.isfinite(g[col])]
    best = g[col].min()
    tol = TIE_RTOL * max(abs(best), np.finfo(float).tiny)
    tied = g[g[col] <= best + tol]
    return tied.sort_values(ROUTE).iloc[0]


def select(c: pd.DataFrame, on: str = "val", keys: list[str] | None = None) -> pd.DataFrame:
    """Per cell (and fold), the candidate with the lowest ``on`` cost. Returns the chosen route
    with its val and test costs."""
    keys = keys or [*CELL, "fold"]
    rows = [_pick(g, on) for _, g in c.groupby(keys, observed=True, sort=True)]
    return pd.DataFrame(rows).reset_index(drop=True)


def per_fold(c: pd.DataFrame) -> pd.DataFrame:
    """Primary selector: per fold, argmin validation cost, applied to that fold's test."""
    return select(c, "val")


def oracle(c: pd.DataFrame) -> pd.DataFrame:
    """Ex-post test oracle per fold (regret reference only)."""
    return select(c, "test")


def rule_table(c: pd.DataFrame) -> pd.DataFrame:
    """Readable rule: per cell, the candidate with the lowest validation cost averaged over
    folds (candidates must exist in every fold of the cell)."""
    nf = c.groupby(CELL, observed=True).fold.nunique().rename("n_folds")
    m = c.groupby([*CELL, *ROUTE], as_index=False, observed=True).agg(
        val=("val", "mean"), test=("test", "mean"), folds=("fold", "nunique"))  # fmt: skip
    m = m.join(nf, on=CELL)
    m = m[m.folds == m.n_folds]
    return select(m, "val", CELL).drop(columns=["folds", "n_folds"])


def fixed_route(c: pd.DataFrame, choice: pd.DataFrame, method: str, policy: str) -> pd.DataFrame:
    """Comparators 1–3: per (dataset, metric, lead, fold) the base model in ``choice`` with a
    fixed (method, policy); one row per cell × fold (NaN costs where the route is missing)."""
    k = ["dataset", "metric", "lead", "fold"]
    base = c[[*CELL, "fold"]].drop_duplicates().merge(choice[[*k, "model"]], on=k, how="left")
    base = base.assign(method=method, policy=policy)
    return base.merge(c, on=[*CELL, "fold", *ROUTE], how="left")


def accuracy_model(p3_fold: pd.DataFrame, sset: str = "primary") -> pd.DataFrame:
    """Comparator 1's base model: per dataset × metric × lead × fold, the model with the lowest
    validation MASE of its independent base forecasts (level-equal mean; Phase 3 fold table,
    already seed-averaged). Ties → lexical model name."""
    v = p3_fold[(p3_fold.set == sset) & (p3_fold.split == "val")
                & (p3_fold.method == "independent")]  # fmt: skip
    v = v.groupby(["dataset", "metric", "lead", "fold", "model"], as_index=False)["mase"].mean()
    v = v.sort_values(["dataset", "metric", "lead", "fold", "mase", "model"])
    return v.groupby(["dataset", "metric", "lead", "fold"], as_index=False).first()


def best_static(c: pd.DataFrame) -> pd.DataFrame:
    """Comparator 4: per fold, the static profile with the lowest validation cost."""
    return select(c[c.model == "static"], "val")


def comparators(c: pd.DataFrame, p3_fold: pd.DataFrame, sset: str = "primary"
                ) -> pd.DataFrame:  # fmt: skip
    """Selector, comparators 1–5 (and the p95/p99-coherent statics) and the oracle, one row per
    cell × fold × ``who`` with the chosen route and its val / test cost."""
    acc = accuracy_model(p3_fold, sset)
    parts = {
        "selector": per_fold(c),
        "c1_acc_mint_bu": fixed_route(c, acc, "mint_shrink", "m_bu"),
        "c2_acc_ind_mind": fixed_route(c, acc, "independent", "m_ind"),
        "c3_acc_bu_mbu": fixed_route(c, acc, "bu", "m_bu"),
        "c4_best_static": best_static(c),
        "c4_static_p95_coh": c[c.method == "static_p95_coh"],
        "c4_static_p99_coh": c[c.method == "static_p99_coh"],
        "c5_no_pcr": per_fold(c[c.policy != PCR]),
        "oracle": oracle(c),
    }
    cols = [*CELL, "fold", *ROUTE, "val", "test"]
    out = pd.concat([d[cols].assign(who=w) for w, d in parts.items()], ignore_index=True)
    orc = parts["oracle"][[*CELL, "fold", "test"]].rename(columns={"test": "oracle_test"})
    out = out.merge(orc, on=[*CELL, "fold"], how="left")
    out["regret"] = out.test - out.oracle_test
    out["regret_rel"] = out.regret / out.oracle_test
    return out


def summary(sel: pd.DataFrame) -> pd.DataFrame:
    """Mean over folds per cell × who (the selector's test cost is the fold mean, F4)."""
    return sel.groupby([*CELL, "who"], as_index=False, observed=True).agg(
        test=("test", "mean"), val=("val", "mean"), regret=("regret", "mean"),
        oracle_test=("oracle_test", "mean"), folds=("fold", "nunique"),
        missing=("test", lambda s: int(s.isna().sum())),
    )  # fmt: skip


def stability(sel: pd.DataFrame) -> pd.DataFrame:
    """Share of folds whose selected (method, policy) equals the modal per-fold choice."""
    s = sel[sel.who == "selector"].assign(mp=lambda d: d.method.astype(str) + "|" + d.policy)
    g = s.groupby(CELL, observed=True).mp
    return pd.DataFrame({"modal": g.agg(lambda x: x.value_counts().index[0]),
                         "share_modal": g.agg(lambda x: x.value_counts().iloc[0] / len(x)),
                         "folds": g.size()}).reset_index()  # fmt: skip
