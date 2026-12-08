"""PHASE5_TABLES.md from the ``phase5_*`` evaluation outputs (``da decision pcr-tables``).

Conventions as Phase 4: normalised cost = route cost / reactive cost (persistence +
independent + M-IND), mean over valid nodes of a level; level-equal = mean over levels; < 1 is
cheaper than reacting. Primary scenario SLA τ = 5 %, r = 10; test split unless stated. Policies:
M-IND, M-BU, M-TD (Phase 4), PCR = PCR(λ*), PCR-0.5 (ablation). CE = mean over levels of
|violation rate − target| (F6).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

from decision_aware.decision import core
from decision_aware.eval.phase3 import PRACTICAL
from decision_aware.settings import DOCS_REPORTS

PRIMARY = core.PRIMARY
LV = {"cluster": 0, "domain": 1, "machine": 2}
POL = ["m_ind", "m_bu", "m_td", "pcr", "pcr_half"]
WHO = [
    "selector",
    "c1_acc_mint_bu",
    "c2_acc_ind_mind",
    "c3_acc_bu_mbu",
    "c4_best_static",
    "c4_static_p95_coh",
    "c4_static_p99_coh",
    "c5_no_pcr",
    "oracle",
]


def _load(d: Path, name: str) -> pd.DataFrame:
    return pd.read_parquet(d / f"phase5_{name}.parquet")


def _sort(df: pd.DataFrame) -> pd.DataFrame:
    k = [c for c in ("dataset", "metric", "level", "lead") if c in df]
    if not k:
        return df
    if "level" in df:
        df = df.assign(_l=df.level.map(LV).fillna(9)).sort_values(
            [c if c != "level" else "_l" for c in k]
        )
        return df.drop(columns="_l")
    return df.sort_values(k)


def _md(df: pd.DataFrame, fmt: str = ".3f") -> str:
    return _sort(df).to_markdown(index=False, floatfmt=fmt)


def _counts(dm: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = dm.groupby(by)
    return pd.DataFrame(
        {
            "cells": g.size(),
            "better_5pct": g.apply(lambda x: int((x.significant & (x.rel < -PRACTICAL)).sum())),
            "better": g.apply(lambda x: int((x.significant & (x.rel < 0)).sum())),
            "worse": g.apply(lambda x: int((x.significant & (x.rel > 0)).sum())),
            "worse_5pct": g.apply(lambda x: int((x.significant & (x.rel > PRACTICAL)).sum())),
            "median_rel_pct": g.rel.median() * 100,
        }
    ).reset_index()


def verification() -> str:
    from decision_aware.select.build import pcr_inventory

    inv = pcr_inventory()
    mans = [
        json.loads((Path(p) / "manifest.json").read_text()) for p in inv.pcr_dir[inv.pcr_present]
    ]
    ep = pd.DataFrame(
        [
            {k: (v if v is not None else np.nan) for k, v in m["endpoint_max_rel_diff"].items()}
            for m in mans
        ]
    )
    from decision_aware.decision.pcr import D042_DISCONTINUITY

    pres = inv[inv.pcr_present]
    td = pd.DataFrame([
        {"v": v or 0.0, "disc": (r.dataset, r.metric, r.model, r.variant, int(r.fold),
                                 int(r.seed)) in D042_DISCONTINUITY}
        for (_, r), m in zip(pres.iterrows(), mans, strict=True)
        for v in m["endpoint_by_method"].get("m_td", {}).values()
    ])  # fmt: skip
    vc = pd.DataFrame([{k: v or 0.0 for k, v in (m.get("endpoint_viol_max_rel_diff") or {}).items()}
                       for m in mans]).reindex(columns=["m_bu", "m_td", "m_td_d040"])  # fmt: skip
    rows = [
        {
            "check": "PCR partitions present / expected",
            "value": f"{int(inv.pcr_present.sum())} / {len(inv)}",
        },
        {
            "check": "max reservation incoherence (every λ, margin level, lead, route)",
            "value": f"{max(m['max_reservation_incoherence'] for m in mans):.2e}",
        },
        {"check": "λ = 1 vs stored M-BU (max rel. node-sum diff)", "value": f"{ep.m_bu.max():.2e}"},
        {
            "check": "λ = 0 vs stored M-TD, reconciled routes (D-042 tolerance ≤ 5e-9)",
            "value": f"{td.v[~td.disc].max():.2e} ({int((td.v[~td.disc] > 1e-10).sum())} route × "
            f"partition cases > 1e-10)",
        },
        {
            "check": "λ = 0 vs stored M-TD, D-042 allocation-discontinuity partitions (2, D2 "
            "persistence v1.0)",
            "value": f"{td.v[td.disc].max():.2e} "
            f"({int((td.v[td.disc] > 1e-10).sum())} route cases)",
        },
        {
            "check": "violation-count endpoint diff (rel.): M-BU / M-TD / D-040",
            "value": " / ".join(f"{vc[k].max():.2e}" for k in ("m_bu", "m_td", "m_td_d040")),
        },
        {
            "check": "λ = 0 vs D-040 variant, independent (primary set)",
            "value": f"{ep.m_td_d040.max():.2e} ({int(ep.m_td_d040.notna().sum())} partitions)",
        },
        {
            "check": "commits",
            "value": str(pd.Series([m["git_commit"][:7] for m in mans]).value_counts().to_dict()),
        },
        {"check": "dirty-tree partitions", "value": str(sum(bool(m["git_dirty"]) for m in mans))},
        {
            "check": "PCR compute (sum of partition seconds, h)",
            "value": f"{sum(m['seconds'] for m in mans) / 3600:.2f}",
        },
    ]
    return pd.DataFrame(rows).to_markdown(index=False)


def sections(d: Path) -> list[tuple[str, Callable[[], str]]]:
    rl = _load(d, "route_level")
    eq = _load(d, "route_eq")
    summ = _load(d, "selection_summary")
    sel = _load(d, "selection")
    pc = _load(d, "pcr_contrasts")
    fp = _load(d, "fpcr")
    fs = _load(d, "fsel")
    out: list[tuple[str, Callable[[], str]]] = []

    def t1() -> str:
        return verification()

    def t2() -> str:
        t = rl[(rl.split == "test") & (rl.scenario == PRIMARY) & rl.policy.isin(POL)]
        w = (t.groupby(["dataset", "metric", "level", "policy"]).viol.median() * 100).unstack()
        return (
            "Violation rate (%) per level, median over routes (model × method) and leads; "
            "target 5 %.\n\n" + _md(w[[p for p in POL if p in w]].reset_index(), ".2f")
        )

    def t3() -> str:
        t = eq[
            (eq.split == "test")
            & (eq.scenario == PRIMARY)
            & eq.policy.isin(POL)
            & (eq.model != "static")
        ]
        w = (t.groupby(["dataset", "metric", "lead", "policy"]).ce.median() * 100).unstack()
        return "Calibration error CE (percentage points), median over routes.\n\n" + _md(
            w[[p for p in POL if p in w]].reset_index(), ".2f"
        )

    def t4() -> str:
        x = fp[fp.set == "primary"].assign(reference=lambda v: v.reference.str.split("|").str[2])
        return (
            "F-PCR: PCR(λ*) vs the reference policy, same model and method; Holm per "
            "dataset × metric × level × lead; counts of cells significant (Holm 5 %), and "
            "beyond the 5 % practical threshold. rel < 0: PCR cheaper.\n\n"
            + _md(_counts(x, ["dataset", "metric", "level", "reference"]), ".1f")
        )

    def t5() -> str:
        a = (
            pc.groupby(["dataset", "metric", "scenario"])[
                ["pcr_vs_m_bu", "pcr_vs_m_td", "pcr_vs_m_ind", "pcr_vs_pcr_half"]
            ].median()
            * 100
        )
        b = (
            pc.groupby(["dataset", "metric", "scenario"])[
                ["ce_m_ind", "ce_m_bu", "ce_m_td", "ce_pcr"]
            ].median()
            * 100
        )
        return (
            "Scenario grid (level-equal test cost): median over routes and leads of PCR's "
            "relative cost (%) and of CE (pp).\n\n" + _md(a.join(b).reset_index(), ".2f")
        )

    def t6() -> str:
        ls = _load(d, "lambda_summary")
        p = ls[ls.scenario == PRIMARY][
            ["dataset", "metric", "lead", "n", "share_0", "share_interior", "share_1", "median"]
        ]
        lam = _load(d, "lambda")
        lam = lam[lam.set == "primary"]
        r = (
            lam.groupby(["dataset", "rule", "r"])
            .lam_test.agg(
                share_0=lambda x: (x == 0).mean(),
                share_interior=lambda x: ((x > 0) & (x < 1)).mean(),
                share_1=lambda x: (x == 1).mean(),
                median="median",
            )
            .reset_index()
        )
        return (
            "λ* (test) per dataset × metric × lead, primary scenario, all routes × folds × "
            "seeds:\n\n" + _md(p, ".2f") + "\n\nBy rule and cost ratio (all metrics and "
            "leads):\n\n" + r.to_markdown(index=False, floatfmt=".2f")
        )

    def t7() -> str:
        x = pc[pc.scenario == PRIMARY].groupby(["dataset", "metric", "lead"]).pcr_vs_pcr_half
        return "PCR(λ*) vs PCR-0.5 (λ fixed at 0.5): relative test cost (%), routes.\n\n" + _md(
            pd.DataFrame(
                {
                    "median_pct": x.median() * 100,
                    "share_pcr_cheaper": x.apply(lambda v: (v < 0).mean()),
                    "q10_pct": x.quantile(0.1) * 100,
                    "q90_pct": x.quantile(0.9) * 100,
                }
            ).reset_index(),
            ".2f",
        )

    def t8() -> str:
        s = summ[(summ.set == "primary") & (summ.scenario == PRIMARY)]
        w = s.pivot_table(index=["dataset", "metric", "lead"], columns="who", values="test")
        w = w[[c for c in WHO if c in w]]
        r = s[s.who == "selector"].set_index(["dataset", "metric", "lead"])
        w["selector_regret"] = r.regret
        return (
            "Test normalised cost (level-equal, fold mean) of the selector, comparators 1–5 "
            "and the oracle; selector regret = selector − oracle.\n\n" + _md(w.reset_index(), ".3f")
        )

    def t9() -> str:
        x = fs[fs.set == "primary"].assign(comparator=lambda v: v.reference)
        x = x[
            [
                "dataset",
                "metric",
                "lead",
                "comparator",
                "rel",
                "ci_lo",
                "ci_hi",
                "p_holm",
                "significant",
                "practical",
                "block",
                "n",
            ]
        ]
        return (
            "F-SEL: selector vs comparator (rel < 0: selector cheaper), per-origin "
            "level-equal normalised cost, test origins of all folds; Holm per dataset × "
            "metric × lead.\n\n" + _md(x, ".3f")
        )

    def t10() -> str:
        r = _load(d, "rules")
        r = r[r.set == "primary"]
        a = (
            r[r.scenario == PRIMARY]
            .groupby(["dataset", "metric"])
            .apply(
                lambda g: pd.Series(
                    {
                        "distinct_routes_primary": g[["model", "method", "policy"]]
                        .drop_duplicates()
                        .shape[0],
                        "policies": ", ".join(
                            f"{k}:{v}" for k, v in g.policy.value_counts().items()
                        ),
                        "methods": ", ".join(
                            f"{k}:{v}" for k, v in g.method.value_counts().items()
                        ),
                        "models": ", ".join(f"{k}:{v}" for k, v in g.model.value_counts().items()),
                    }
                ),
                include_groups=False,
            )
            .reset_index()
        )
        b = (
            r.groupby(["dataset", "metric"])
            .apply(
                lambda g: pd.Series(
                    {
                        "distinct_routes_all_scenarios": g[["model", "method", "policy"]]
                        .drop_duplicates()
                        .shape[0],
                        "policies_all": ", ".join(
                            f"{k}:{v}" for k, v in g.policy.value_counts().items()
                        ),
                    }
                ),
                include_groups=False,
            )
            .reset_index()
        )
        st = _load(d, "stability")
        s = st.groupby(["dataset", "metric"]).share_modal.agg(["mean", "min"]).reset_index()
        s0 = st[st.scenario == PRIMARY].groupby(["dataset", "metric"]).share_modal.mean()
        s = s.join(s0.rename("mean_primary"), on=["dataset", "metric"])
        return (
            "Rule table summary (primary scenario over leads):\n\n"
            + a.to_markdown(index=False)
            + "\n\nAll 12 scenarios:\n\n"
            + b.to_markdown(index=False)
            + "\n\nFold-wise stability: share of folds whose selected (method, policy) "
            "equals the modal per-fold choice (mean / min over cells; primary scenario "
            "mean):\n\n" + s.to_markdown(index=False, floatfmt=".2f")
        )

    def t11() -> str:
        s = sel[(sel.set == "primary") & (sel.who == "selector")]
        a = (
            s.groupby(["dataset", "metric", "scenario"])
            .apply(lambda g: (g.model == "static").mean(), include_groups=False)
            .rename("share_static")
        )
        a = a.reset_index().pivot_table(
            index=["dataset", "metric"], columns="scenario", values="share_static"
        )
        w = summ[summ.set == "primary"].pivot_table(
            index=["dataset", "metric", "lead", "scenario"], columns="who", values="test"
        )
        rel = (w.selector / w.c4_best_static - 1).rename("rel").reset_index()
        b = rel[rel.scenario == PRIMARY].drop(columns="scenario")
        b["rel"] *= 100
        return (
            "Share of per-fold selections that are a static profile, per scenario:\n\n"
            + a.reset_index().to_markdown(index=False, floatfmt=".2f")
            + "\n\nSelector vs best static on validation (comparator 4), relative test "
            "cost (%), primary scenario:\n\n" + _md(b, ".1f")
        )

    def t12() -> str:
        t = _load(d, "transfer")
        t = t.assign(rel=100 * t.rel)
        return (
            "Transfer (secondary, primary scenario): source rule (method, policy) per lead "
            "rank, applied with the target's accuracy-selected base model; rel (%) vs the "
            "target's own selector.\n\n" + t.to_markdown(index=False, floatfmt=".3f")
        )

    def t13() -> str:
        parts = []
        for ds, m in (("timetrack", "disk"), ("alibaba2018", "mem")):
            s = summ[
                (summ.set == "primary")
                & (summ.scenario == PRIMARY)
                & (summ.dataset == ds)
                & (summ.metric == m)
            ]
            w = s.pivot_table(index="lead", columns="who", values="test")
            w = w[[c for c in WHO if c in w]]
            parts.append(
                f"**{ds} · {m}** — selector vs comparators (test cost):\n\n"
                + w.reset_index().to_markdown(index=False, floatfmt=".3f")
            )
            x = fp[(fp.set == "primary") & (fp.dataset == ds) & (fp.metric == m)]
            x = x.assign(reference=x.reference.str.split("|").str[2])
            parts.append(
                f"F-PCR counts ({ds} · {m}):\n\n" + _md(_counts(x, ["level", "reference"]), ".1f")
            )
        return "\n\n".join(parts)

    def t14() -> str:
        parts = []
        # v1.0 set
        s = summ[(summ.set == "v1.0")].pivot_table(
            index=["dataset", "metric", "lead"], columns="who", values="test"
        )
        s = s[[c for c in WHO if c in s]]
        parts.append(
            "**v1.0 base-forecast set** (primary scenario): selector vs comparators "
            "(test cost)\n\n" + _md(s.reset_index(), ".3f")
        )
        pc10 = _load(d, "pcr_contrasts_v10")
        a = (
            pc10.groupby(["dataset", "metric"])[
                ["pcr_vs_m_bu", "pcr_vs_m_td", "pcr_vs_m_ind"]
            ].median()
            * 100
        )
        b = (
            pc.loc[pc.scenario == PRIMARY]
            .groupby(["dataset", "metric"])[["pcr_vs_m_bu", "pcr_vs_m_td", "pcr_vs_m_ind"]]
            .median()
            * 100
        )
        parts.append(
            "PCR relative cost (%), median over routes and leads, primary vs v1.0 set:"
            "\n\n"
            + b.join(a, rsuffix="_v10").reset_index().to_markdown(index=False, floatfmt=".2f")
        )
        # fold-wise
        p = sel[(sel.set == "primary") & (sel.scenario == PRIMARY)]
        w = p.pivot_table(index=["dataset", "metric", "lead", "fold"], columns="who", values="test")
        f = pd.DataFrame(
            {
                f"share_folds_selector_below_{c}": (w.selector < w[c])
                for c in ("c1_acc_mint_bu", "c4_best_static", "c5_no_pcr")
            }
        )
        f = f.groupby(["dataset", "metric"]).mean()
        parts.append(
            "**Fold-wise**: share of (lead, fold) cells where the selector's test cost "
            "is below the comparator's:\n\n"
            + f.reset_index().to_markdown(index=False, floatfmt=".2f")
        )
        # seeds
        ps = pd.read_parquet(d / "phase5_pcr_seeds.parquet")
        ps = ps[(ps.set == "primary") & (ps.policy == "pcr")]
        g = ps.groupby(["dataset", "metric", "model", "method", "lead", "fold"], observed=True)
        cv = (g.cost_norm.std() / g.cost_norm.mean()).rename("cv").reset_index()
        cv = cv[cv.cv.notna()]
        parts.append(
            "**Seeds** (neural models, PCR(λ*) test cost): coefficient of variation "
            "over the 3 seeds per route × lead × fold (%):\n\n"
            + (
                cv.groupby(["dataset", "metric", "model"], observed=True).cv.agg(["median", "max"])
                * 100
            )
            .reset_index()
            .to_markdown(index=False, floatfmt=".2f")
        )
        # hour 181
        h = _load(d, "hour181")
        h = h[h.policy.isin(["m_ind", "m_bu", "m_td", "pcr"])]
        parts.append(
            "**D2 hour-181 exclusion**: change of mean test per-origin cost (%), "
            "routes:\n\n"
            + (h.groupby(["metric", "policy"]).change.agg(["median", "min", "max"]) * 100)
            .reset_index()
            .to_markdown(index=False, floatfmt=".2f")
        )
        # registered rule inside PCR
        e = eq[
            (eq.split == "test") & (eq.scenario == PRIMARY) & eq.policy.isin(["pcr", "pcr_regtd"])
        ]
        w = e.pivot_table(
            index=["dataset", "metric", "model", "method", "lead"], columns="policy", values="cost"
        ).dropna()
        r = (w.pcr_regtd / w.pcr - 1).rename("rel").reset_index()
        parts.append(
            "**Registered M-TD allocation inside PCR (D-036)**: PCR cost with the "
            "registered rule relative to the amended rule (%), routes × leads:\n\n"
            + (
                r.groupby(["dataset", "metric"]).rel.agg(
                    [
                        "median",
                        lambda v: v.quantile(0.99),
                        "max",
                        lambda v: (v.abs() > PRACTICAL).mean(),
                    ]
                )
                * 100
            )
            .set_axis(["median", "p99", "max", "share_>5pct"], axis=1)
            .reset_index()
            .to_markdown(index=False, floatfmt=".2f")
        )
        return "\n\n".join(parts)

    def t15() -> str:
        m = _load(d, "mcs")
        m = m.assign(pcr=m.policy == "pcr")
        g = m.groupby(["dataset", "metric", "level", "pcr"]).in_mcs.mean().unstack() * 100
        g.columns = ["share_in_mcs_other_pct", "share_in_mcs_pcr_pct"]
        pol = m.groupby(["dataset", "metric", "policy"]).in_mcs.mean().unstack() * 100
        return (
            "MCS (10 %) over all candidates incl. PCR(λ*), per dataset × metric × level × "
            "lead; share of routes retained (%), mean over leads:\n\n"
            + _md(g.reset_index(), ".1f")
            + "\n\nBy policy (all levels and leads):\n\n"
            + pol.reset_index().to_markdown(index=False, floatfmt=".1f")
        )

    def t16() -> str:
        s = _load(d, "direction_summary")
        s = s.assign(primary=s.primary * 100)
        return (
            "≥ 75 % rule (E8/F7): share of the 12 scenarios whose median contrast has the "
            "primary scenario's sign. H1 in percentage points of CE, H2–H5 in % relative "
            "cost; negative = PCR / selector better. A primary contrast of exactly 0 (e.g. "
            "the selector picks the same route with and without PCR) has no direction: "
            "`direction` = none and the rule is not met (D-043).\n\n"
            + s.sort_values(["claim", "dataset", "metric"]).to_markdown(index=False, floatfmt=".2f")
        )

    def a1() -> str:
        r = _load(d, "rules")
        r = r[(r.set == "primary")]
        return (
            "Rule table (primary set): dataset × metric × lead × scenario → route chosen on "
            "fold-averaged validation cost.\n\n"
            + _md(
                r[
                    [
                        "dataset",
                        "metric",
                        "lead",
                        "scenario",
                        "model",
                        "method",
                        "policy",
                        "val",
                        "test",
                    ]
                ],
                ".3f",
            )
        )

    out += [
        ("T1. Verification: completeness, coherence, endpoints", t1),
        ("T2 (C3.1). Violation rate per level vs target, primary scenario", t2),
        ("T3 (C3.1). Calibration error by lead, primary scenario", t3),
        ("T4 (C3.1, F-PCR). PCR vs M-BU / M-TD / M-IND", t4),
        ("T5 (C3.1). Scenario grid", t5),
        ("T6 (C3.2). λ* distribution", t6),
        ("T7 (C3.2). PCR-0.5 ablation", t7),
        ("T8 (C3.3). Selector vs comparators, test cost by lead", t8),
        ("T9 (C3.3, F-SEL). DM-HLN, selector vs comparators", t9),
        ("T10 (C3.4). Rule table summary, simplicity and stability", t10),
        ("T11 (C3.5). Dynamic vs static via the selector", t11),
        ("T12 (C3.6). Transfer across datasets (secondary)", t12),
        ("T13 (C3.7). Contrast cases: D1 disk, D2 memory", t13),
        ("T14 (C3.8). Sensitivity: v1.0 set, folds, seeds, hour 181, registered rule", t14),
        ("T15. MCS membership", t15),
        ("T16. Headline claims and the ≥ 75 % scenario rule", t16),
        ("A1 (appendix). Full rule table", a1),
    ]
    return out


def followup_sections(d: Path) -> list[tuple[str, Callable[[], str]]]:
    """Phase 5 follow-up tables (descriptive; `da decision pcr-followup`); present only when
    the follow-up outputs exist. No primary number is changed."""
    if not (d / "phase5_fu_c2_summary.parquet").exists():
        return []

    def fu(name: str) -> pd.DataFrame:
        return pd.read_parquet(d / f"phase5_fu_{name}.parquet")

    def f1() -> str:
        s = fu("c2_summary")
        return (
            "Selector vs comparator 2 (accuracy-selected model, independent + M-IND), "
            "descriptive co-headline (no new Holm family). Median over leads of selector / c2 "
            "− 1 (%), primary scenario; ≥ 75 % scenario rule with the D-043 zero convention; "
            "F-SEL (primary family) counts for c2 over the 4 leads.\n\n"
            + _md(s, ".2f")
            + "\n\nPer cell (F-SEL, selector vs c2; rel < 0: selector cheaper):\n\n"
            + _md(fu("c2_cells"), ".3f")
        )

    def f2() -> str:
        return (
            "Decomposition of the selector's gain over comparator 1, primary scenario, test, "
            "in % of reactive cost: total = c1 − selector = (c1 − c2) [MinT-shrink + M-BU vs "
            "independent + M-IND, same accuracy-selected model] + (c2 − selector) "
            "[decision-aware selection].\n\n" + _md(fu("c1_decomposition"), ".3f")
        )

    def f3() -> str:
        by = fu("cond_by_route")
        ill = fu("cond_ill_partitions")
        return (
            "D-044 allocation-rule conditioning (log only). Counts of partition × lead × "
            "route × parent (any margin level, any of the test / V1 / V2 margin sets) with "
            "tol = 1e-9 · max(1, |m_parent|): `literal` = Σ max(m_c, 0) < tol or every |m_c| "
            "≤ tol (the brief's condition); `a_zero` = Σ max(m_c, 0) = 0 (all children ≤ 0: "
            "the well-defined fallback branch unless also near 0); `a_tiny` = 0 < Σ max(m_c, 0) "
            "< tol (shares decided by rounding-size positive parts); `b_near0` = every child "
            "margin within tol of 0; `ill` = a_tiny or b_near0. basis p4_m_td = Phase 4 M-TD "
            "margins (route's own forecast), pcr = PCR margins (S·ŷ_bottom).\n\n"
            + by.groupby(["basis", "dataset", "metric"])[
                ["literal", "a_zero", "a_tiny", "b_near0", "ill"]
            ]
            .sum()
            .reset_index()
            .to_markdown(index=False)
            + "\n\nRoutes with ill-conditioned cases (all at margin level q = 0.5):\n\n"
            + by[by.ill > 0]
            .sort_values(["basis", "dataset", "metric", "model", "method"])
            .to_markdown(index=False)
            + "\n\nPartitions with ill-conditioned cases:\n\n"
            + ill.to_markdown(index=False)
        )

    def f4() -> str:
        return (
            "**Exploratory.** Quantile non-additivity at parent nodes on validation residuals "
            "of S·ŷ_bottom (PCR's residuals), test margins, all routes × folds × seeds: ratio "
            "Σ children's margins / parent margin (median, IQR), median pairwise correlation "
            "of the children's calibration residuals, test coverage at the parent of Σ "
            "children's own reservations and of the parent's own reservation (target q). "
            "Figure: `figures/phase5_nonadditivity.png`.\n\n" + _md(fu("nonadd_summary"), ".3f")
        )

    def f5() -> str:
        return (
            "Rule-table stability, primary scenario: per-fold selected route vs the modal "
            "route of the cell (ties → lexical); test and validation gaps of non-modal "
            "selections relative to the modal route in the same fold (%; negative = the "
            "fold's choice is cheaper); share of selections in the 10 % MCS at every level "
            "and at any level of the lead; stability at route, (method, policy) and "
            "margin-policy-family level.\n\n" + _md(fu("stability_cells"), ".3f")
        )

    return [
        ("FU1 (follow-up 2a). Comparator 2 as co-headline (descriptive)", f1),
        ("FU2 (follow-up 2b). Selector gain over comparator 1, decomposed", f2),
        ("FU3 (follow-up 3, D-044). Allocation-rule conditioning", f3),
        ("FU4 (follow-up 4). Quantile non-additivity at parents (exploratory)", f4),
        ("FU5 (follow-up 5). Rule-table stability and MCS", f5),
    ]


def write(d: Path) -> Path:
    lines = [
        "# Phase 5 — tables",
        "",
        "Generated by `da decision pcr-tables` from the `phase5_*` evaluation outputs. "
        "Normalised cost = route cost / reactive cost (persistence + independent + M-IND, "
        "same scenario, lead and split), mean over valid nodes of a level; level-equal = mean "
        "over levels. Primary scenario SLA τ = 5 %, r = 10; test split; primary base-forecast "
        "set unless stated.",
        "",
    ]
    secs = sections(d)
    secs = secs[:-1] + followup_sections(d) + secs[-1:]  # follow-up tables before appendix A1
    for title, fn in secs:
        lines += [f"## {title}", "", fn(), ""]
    p = DOCS_REPORTS / "PHASE5_TABLES.md"
    p.write_text("\n".join(lines))
    return p
