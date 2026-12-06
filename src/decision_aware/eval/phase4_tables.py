"""PHASE4_TABLES.md from the ``phase4_*`` evaluation outputs (``da decision tables``).

Conventions: normalised cost = route cost / reactive cost (persistence + independent + M-IND),
mean over valid nodes of a level; < 1 is cheaper than reacting with persistence. rel = relative
change of mean per-origin normalised cost vs the reference route of the comparison. Primary
scenario: SLA rule, τ = 5 %, r = 10 (prereg v1.2 E8). Test split unless stated.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

from decision_aware.decision import core
from decision_aware.eval.phase3 import PRACTICAL
from decision_aware.settings import DOCS_REPORTS

PRIMARY = core.PRIMARY
LV = {"cluster": 0, "domain": 1, "machine": 2}
CELL = ["dataset", "metric", "level"]


def _load(d: Path, name: str) -> pd.DataFrame:
    return pd.read_parquet(d / f"phase4_{name}.parquet")


def _sort(df: pd.DataFrame) -> pd.DataFrame:
    k = [c for c in ("dataset", "metric", "level", "lead") if c in df]
    if "level" in df:
        df = df.assign(_l=df.level.map(LV)).sort_values([c if c != "level" else "_l" for c in k])
        return df.drop(columns="_l")
    return df.sort_values(k)


def _md(df: pd.DataFrame, fmt: str = ".3f") -> str:
    return _sort(df).to_markdown(index=False, floatfmt=fmt)


def _counts(dm: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = dm.groupby(by)
    return pd.DataFrame(
        {
            "cells": g.size(),
            "better_5pct": g.apply(lambda x: int((x.significant & (x.rel < -0.05)).sum())),
            "better": g.apply(lambda x: int((x.significant & (x.rel < 0)).sum())),
            "worse": g.apply(lambda x: int((x.significant & (x.rel > 0)).sum())),
            "median_rel_pct": g.rel.median() * 100,
        }
    ).reset_index()


def sections(d: Path) -> list[tuple[str, Callable[[], str]]]:
    t = _load(d, "route_table")
    tp = t[(t.set == "primary") & (t.split == "test")]
    tpp = tp[tp.scenario == PRIMARY]
    dm = _load(d, "dm")
    dmp = dm[dm.set == "primary"]
    mcs = _load(d, "mcs")
    out: list[tuple[str, Callable[[], str]]] = []

    def t1() -> str:
        dyn = tpp[tpp.model != "static"]
        a = dyn.pivot_table(
            index=CELL, columns="policy", values="cost_norm", aggfunc="median"
        ).reset_index()
        s = (
            tpp[tpp.model == "static"]
            .pivot_table(index=CELL, columns="method", values="cost_norm")
            .reset_index()
        )
        return _md(a.merge(s, on=CELL))

    out.append(
        (
            "T1. Normalised test cost, primary scenario: median over base models × methods "
            "× leads per margin policy, and static profiles (mean over leads)",
            t1,
        )
    )

    def t1b() -> str:
        bd = _load(d, "best_dynamic")
        x = tpp.merge(bd, on=["dataset", "metric", "policy", "lead", "model", "method"])
        x = x.groupby([*CELL, "policy"], as_index=False)[["cost_norm", "viol", "over_rel"]].mean()
        p = x.pivot_table(index=CELL, columns="policy", values="cost_norm").reset_index()
        s = tpp[tpp.model == "static"].groupby([*CELL, "method"]).cost_norm.mean().unstack()
        return _md(p.merge(s.reset_index(), on=CELL))

    out.append(
        (
            "T1b. Best dynamic route per policy (chosen on validation normalised cost per "
            "lead) vs static profiles: test normalised cost, mean over leads",
            t1b,
        )
    )

    def t2() -> str:
        x = dmp[dmp.family == "F-DEC1"]
        return _md(_counts(x, [*CELL, "policy"]))

    out.append(
        (
            "T2. F-DEC1: M-BU / M-TD vs M-IND (same model and method); model × method × lead "
            "cells significantly better by > 5 % / better / worse (Holm within base model)",
            t2,
        )
    )

    def t3() -> str:
        x = dmp[dmp.family == "F-DEC3"]
        return _md(_counts(x, [*CELL, "method"]))

    out.append(
        (
            "T3. F-DEC3: reconciled point forecasts (BU, MinT-shrink) vs independent, margins "
            "held at M-IND",
            t3,
        )
    )

    def t4() -> str:
        a = (
            dmp[dmp.family == "F-DEC1"]
            .groupby([*CELL, "lead"])
            .rel.apply(lambda r: np.median(np.abs(r)))
            * 100
        )
        b = (
            dmp[dmp.family == "F-DEC3"]
            .groupby([*CELL, "lead"])
            .rel.apply(lambda r: np.median(np.abs(r)))
            * 100
        )
        x = pd.concat(
            [a.rename("median_abs_rel_policy_pct"), b.rename("median_abs_rel_reconciliation_pct")],
            axis=1,
        ).reset_index()
        x["policy_larger"] = x.median_abs_rel_policy_pct > x.median_abs_rel_reconciliation_pct
        return _md(x, ".2f")

    out.append(
        (
            "T4 (C4.1). Margin policy (F-DEC1) vs point reconciliation (F-DEC3): median |rel| "
            "(%) per cell",
            t4,
        )
    )

    def t5() -> str:
        p = _load(d, "parents")
        p = p[(p.split == "test") & (p.qidx == 1)]
        x = p.groupby([*CELL, "method"]).conf_rel.median().unstack() * 100
        keep = [
            c
            for c in ("independent", "bu", "mint_shrink", "wls_var", "ols", "td_hist", "erm")
            if c in x
        ]
        return _md(x[keep].reset_index(), ".2f")

    out.append(
        (
            "T5 (C4.2). Reservation conflict under M-IND: median |R_parent − Σ R_children| / "
            "|R_parent| (%), SLA τ = 5 %, by point-forecast method",
            t5,
        )
    )

    def t6() -> str:
        p = _load(d, "parents")
        p = p[(p.split == "test") & (p.qidx == 1)]
        g = (p.groupby([*CELL, "lead"]).gap_rel.median() * 100).rename("pooling_gap_pct")
        pv = (
            tpp[tpp.model != "static"]
            .pivot_table(
                index=["dataset", "metric", "model", "method", "level", "lead"],
                columns="policy",
                values=["cost_norm", "viol"],
            )
            .reset_index()
        )
        pv["td_vs_bu_cost_pct"] = (pv[("cost_norm", "m_td")] / pv[("cost_norm", "m_bu")] - 1) * 100
        pv["viol_bu"] = pv[("viol", "m_bu")] * 100
        pv["viol_td"] = pv[("viol", "m_td")] * 100
        pv.columns = [
            c[0]
            if isinstance(c, tuple) and c[1] == ""
            else (c if isinstance(c, str) else "_".join(c))
            for c in pv.columns
        ]
        m = pv.groupby([*CELL, "lead"])[["td_vs_bu_cost_pct", "viol_bu", "viol_td"]].median()
        return _md(m.join(g, how="left").reset_index(), ".2f")

    out.append(
        (
            "T6 (C4.3). Risk pooling: M-BU − M-TD reservation gap at parents (% of level), "
            "M-TD vs M-BU cost change (%), violation rates (%) of both — medians over routes",
            t6,
        )
    )

    def t7() -> str:
        bd = _load(d, "best_dynamic")
        x = tpp.merge(bd, on=["dataset", "metric", "policy", "lead", "model", "method"])
        x = x.groupby(["dataset", "metric", "policy", "lead"], as_index=False)[
            ["cost_norm", "viol", "over_rel"]
        ].mean()
        s = (
            tpp[tpp.model == "static"]
            .groupby(["dataset", "metric", "method", "lead"], as_index=False)[
                ["cost_norm", "viol", "over_rel"]
            ]
            .mean()
        )
        s = s.rename(columns={"method": "policy"})
        y = pd.concat([x, s], ignore_index=True)
        y["viol"] *= 100
        y["over_rel"] *= 100
        return _md(y.sort_values(["dataset", "metric", "lead", "policy"]), ".3f")

    out.append(
        (
            "T7 (C4.4). Dynamic (best route per policy, chosen on validation) vs static "
            "profiles by lead: normalised cost, violation rate (%), over-provisioning (% of "
            "level); equal level weights",
            t7,
        )
    )

    def t7b() -> str:
        x = dmp[dmp.family == "F-DEC2"].copy()
        x["static"] = x.reference.str.split("|").str[1]
        return _md(_counts(x, [*CELL, "policy", "static"]))

    out.append(
        (
            "T7b. F-DEC2 (thesis RQ3): each base model's best-validation-MASE route with "
            "M-TD / M-BU vs static p95 / p99 (coherent, independent)",
            t7b,
        )
    )

    def t8() -> str:
        x = tp[(tp.model != "static") & (tp.policy == "m_ind")]
        x = x[x.scenario.isin(["sla1_r10", "sla5_r10", "cm_r1", "cm_r20"])]
        g = x.groupby([*CELL, "lead", "scenario"], as_index=False).agg(
            target=("target", "first"),
            viol_median=("viol", "median"),
            viol_q10=("viol", lambda v: v.quantile(0.1)),
            viol_q90=("viol", lambda v: v.quantile(0.9)),
        )
        for c in ("target", "viol_median", "viol_q10", "viol_q90"):
            g[c] *= 100
        return _md(g, ".2f")

    out.append(
        (
            "T8 (C4.5). Calibration under shift: test violation rate (%) vs target, M-IND, "
            "median and 10–90 % range over routes",
            t8,
        )
    )

    def t8b() -> str:
        f = _load(d, "fold_table")
        f = f[
            (f.set == "primary")
            & (f.split == "test")
            & (f.dataset == "timetrack")
            & (f.policy == "m_ind")
            & (f.model != "static")
        ]
        g = f.groupby(["metric", "level", "fold"]).viol.median().unstack() * 100
        return _md(g.reset_index(), ".2f")

    out.append(
        ("T8b. D1 violation rate (%) per fold (target 5 %), M-IND, median over routes × leads", t8b)
    )

    def t9() -> str:
        ig = _load(d, "incoherence_gain")
        ig = ig[ig.level != "machine"]
        rows = []
        for scope, g in [("all", ig), *list(ig.groupby("dataset"))]:
            for me in ("bu", "mint_shrink"):
                gg = g[[me, "coh_rel"]].dropna()
                rho, p = st.spearmanr(gg.coh_rel, gg[me])
                rows.append(
                    {"scope": scope, "method": me, "cells": len(gg), "spearman_rho": rho, "p": p}
                )
        return pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3g")

    out.append(
        (
            "T9 (C4.6, EXPLORATORY — not in any Holm family). Spearman ρ between the "
            "validation incoherence of the independent forecasts and the Phase 3 test rel "
            "(parent levels; base model × lead cells)",
            t9,
        )
    )

    def t10() -> str:
        a = _load(d, "agreement")
        a = a[a.set == "primary"]
        p = a[a.scenario == PRIMARY]
        x = p.groupby([*CELL, "policy"]).tau.median().unstack()
        x.columns = [f"tau_{c}" for c in x.columns]
        dif = (
            a.groupby(CELL)
            .apply(lambda g: g.drop_duplicates(["lead", "scenario"]).differ.mean())
            .rename("share_best_differs_all_scen")
        )
        dif0 = (
            p.groupby(CELL)
            .apply(lambda g: g.drop_duplicates("lead").differ.mean())
            .rename("share_best_differs_primary")
        )
        return _md(x.join(dif0).join(dif).reset_index(), ".2f")

    out.append(
        (
            "T10 (C4.7). Accuracy–decision agreement: median Kendall τ-b (MASE vs normalised "
            "cost rankings of model × method routes) per policy, primary scenario; share of "
            "lead (× scenario) cells where the best-MASE route ≠ the best-cost route",
            t10,
        )
    )

    def t10b() -> str:
        c = _load(d, "agree_ci")
        return _md(
            c[[*CELL, "lead", "policy", "tau_origin_mean", "ci_lo", "ci_hi", "n_routes"]], ".2f"
        )

    out.append(
        (
            "T10b. Kendall τ-b with moving-block bootstrap 95 % CI (test origins resampled "
            "jointly for MASE losses and costs), primary scenario",
            t10b,
        )
    )

    def t11() -> str:
        m = mcs[mcs.set == "primary"]
        g = m.groupby([*CELL, "lead"])
        x = pd.DataFrame(
            {
                "routes": g.size(),
                "in_mcs": g.in_mcs.sum(),
                "models_in": g.apply(lambda z: z[z.in_mcs].model.nunique()),
                "policies_in": g.apply(lambda z: ",".join(sorted(z[z.in_mcs].policy.unique()))),
                "static_in": g.apply(lambda z: int((z.in_mcs & (z.model == "static")).sum())),
                "best": g.apply(
                    lambda z: "|".join(z.loc[z.mean_cost.idxmin(), ["model", "method", "policy"]])
                ),
            }
        ).reset_index()
        return _md(x)

    out.append(("T11. MCS (10 %) over all routes and static profiles, primary scenario", t11))

    def t11b() -> str:
        m = mcs[(mcs.set == "primary") & (mcs.model != "static")]
        x = m.groupby([*CELL, "policy"]).in_mcs.mean().unstack() * 100
        return _md(x.reset_index(), ".1f")

    out.append(("T11b. Share (%) of model × method × lead routes in the MCS, by policy", t11b))

    def t12() -> str:
        s = _load(d, "direction_summary")
        s = s.assign(primary_rel_pct=s.primary_rel * 100)
        return _md(s[["claim", *CELL, "primary_rel_pct", "share_same", "holds_75"]], ".2f")

    out.append(
        (
            "T12 (C3). Direction of each headline contrast across the 12 scenarios "
            "(median over routes × leads); ≥ 75 % rule",
            t12,
        )
    )

    def t13() -> str:
        f = _load(d, "fold_table")
        f = f[(f.set == "primary") & (f.split == "test") & (f.model != "static")]
        pv = f.pivot_table(
            index=["dataset", "metric", "model", "method", "level", "lead", "fold"],
            columns="policy",
            values="cost_norm",
        ).reset_index()
        pv["td_better"] = pv.m_td < pv.m_ind
        pv["bu_better"] = pv.m_bu < pv.m_ind
        g = pv.groupby(CELL)[["td_better", "bu_better"]].mean() * 100
        return _md(g.reset_index(), ".1f")

    out.append(
        (
            "T13. Fold-wise: share (%) of model × method × lead × fold cells where M-TD / "
            "M-BU is cheaper than M-IND (primary scenario)",
            t13,
        )
    )

    def t14() -> str:
        x = tpp[tpp.n_seeds > 1]
        x = x.assign(cv=x.cost_norm_seed_std / x.cost_norm * 100)
        return _md(x.groupby([*CELL, "model"]).cv.median().unstack().reset_index(), ".2f")

    out.append(("T14. Neural seeds: median seed std / mean of normalised cost (%)", t14))

    def t15() -> str:
        h = _load(d, "hour181")
        g = h.groupby(["metric", "level"]).change
        return _md(
            pd.DataFrame(
                {
                    "median_change_pct": g.median() * 100,
                    "max_abs_change_pct": g.apply(lambda c: c.abs().max()) * 100,
                }
            ).reset_index(),
            ".2f",
        )

    out.append(
        (
            "T15. D2 without the hour-181 test origins: change of mean normalised cost per "
            "route (%)",
            t15,
        )
    )

    def t16() -> str:
        k = [
            "dataset",
            "metric",
            "level",
            "lead",
            "family",
            "model",
            "method",
            "policy",
            "reference",
        ]
        a = dm[dm.set == "primary"][[*k, "rel", "significant"]]
        b = dm[dm.set == "v1.0"][[*k, "rel", "significant"]]
        j = a.merge(b, on=k, suffixes=("_v11", "_v10"))
        j["same_dir"] = np.sign(j.rel_v11) == np.sign(j.rel_v10)
        g = j.groupby("family")
        return (
            pd.DataFrame(
                {
                    "comparisons": g.size(),
                    "direction_agreement": g.same_dir.mean(),
                    "significance_agreement": g.apply(
                        lambda z: (z.significant_v11 == z.significant_v10).mean()
                    ),
                }
            )
            .reset_index()
            .to_markdown(index=False, floatfmt=".3f")
        )

    out.append(
        (
            "T16. v1.0 base-forecast set (primary scenario): agreement of F-DEC results with "
            "the primary set",
            t16,
        )
    )

    def t17() -> str:
        x = (
            tpp.groupby([*CELL, "policy"])
            .agg(
                neg_share_max=("neg_share", "max"),
                cap_share_median=("cap_share", "median"),
                cap_share_max=("cap_share", "max"),
            )
            .reset_index()
        )
        x[["neg_share_max", "cap_share_median", "cap_share_max"]] *= 100
        return _md(x, ".3f")

    out.append(
        (
            "T17. Unclipped reservations: max share of negative reservations and share above "
            "physical capacity (%) (capacity: D1 CPU, D2 CPU and memory only)",
            t17,
        )
    )

    def t18() -> str:
        b = _load(d, "blocks")
        b = b[b.set == "primary"]
        return _md(b.groupby(CELL).block.agg(["min", "median", "max"]).reset_index(), ".0f")

    out.append(("T18. Block lengths (validation cost differentials, floored at the max lead)", t18))

    def t19() -> str:
        i = _load(d, "inventory")
        return pd.DataFrame(
            [
                {
                    "partitions": len(i),
                    "present": int(i.present.sum()),
                    "commits": ", ".join(sorted(set(i.git_commit.dropna()))),
                    "dirty": int(i.git_dirty.fillna(False).sum()),
                    "max_coherent_reservation_incoherence": i.max_res_incoh.max(),
                    "hours": i.seconds.sum() / 3600,
                }
            ]
        ).to_markdown(index=False)

    def t20() -> str:
        x = _load(d, "td_sensitivity")
        if x.empty:
            return "_registered-rule store absent_"
        x = x[x.set == "primary"]
        x["ratio"] = x.cost_norm_registered / x.cost_norm
        prim = x[x.scenario == PRIMARY]
        a = prim.groupby(["dataset", "metric", "level"], observed=True).agg(
            amended=("cost_norm", "median"),
            registered=("cost_norm_registered", "median"),
            ratio_median=("ratio", "median"),
            ratio_max=("ratio", "max"),
            viol_amended=("viol", "mean"),
            viol_registered=("viol_registered", "mean"),
        )
        b = x.groupby("scenario", observed=True).agg(
            ratio_median=("ratio", "median"),
            ratio_p99=("ratio", lambda v: v.quantile(0.99)),
            ratio_max=("ratio", "max"),
            routes_changed_5pct=("ratio", lambda v: 100 * ((v - 1).abs() > PRACTICAL).mean()),
        )
        return (
            "Primary scenario, median over model × method × lead routes of M-TD normalised "
            "cost (registered / amended ratio):\n\n"
            + _md(a.reset_index())
            + "\n\nAll 12 scenarios (ratio of registered to amended M-TD normalised cost; "
            "share of routes changed by more than 5 %):\n\n" + _md(b.reset_index(), ".3g")
        )

    out.append(
        ("T19. Completeness, coherence of M-BU / M-TD / coherent static reservations, runtime", t19)
    )
    out.append(
        (
            "T20 (D-036). M-TD sensitivity: registered allocation rule (shares m_c / Σ m_c) "
            "vs amended positive-part rule",
            t20,
        )
    )
    return out


def write(d: Path) -> Path:
    lines = [
        "# Phase 4 — tables",
        "",
        "Generated by `da decision tables` from the `phase4_*` evaluation outputs. "
        "Normalised cost = route cost / reactive cost (persistence + independent + M-IND, "
        "same scenario, lead and split), mean over valid nodes of a level; primary scenario "
        "SLA τ = 5 %, r = 10; test split unless stated.",
        "",
    ]
    for title, fn in sections(d):
        lines += [f"## {title}", "", fn(), ""]
    p = DOCS_REPORTS / "PHASE4_TABLES.md"
    p.write_text("\n".join(lines))
    return p
