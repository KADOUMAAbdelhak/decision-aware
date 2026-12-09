"""`da paper claims`: render the claims ledger (`docs/paper/CLAIMS.md`) and the numbers behind it
(`docs/paper/claims_numbers.json`) from the stored evaluation outputs. Every number in the
ledger is formatted from :func:`decision_aware.paper.numbers.numbers`; nothing is typed by hand,
so the ledger cannot drift from the data. `da paper check` re-renders and compares."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from decision_aware.paper import inputs
from decision_aware.paper.numbers import numbers

ROOT = Path(__file__).resolve().parents[3]
OUT_MD = ROOT / "docs" / "paper" / "CLAIMS.md"
OUT_JSON = ROOT / "docs" / "paper" / "claims_numbers.json"
DECISIONS = ROOT / "docs" / "design" / "DECISIONS.md"


# ------------------------------------------------------------------------------- formatting


def p(x: float, d: int = 1) -> str:
    """Percent value already in % units."""
    return f"{x:.{d}f} %".replace("-", "−")


def s(x: float, d: int = 1) -> str:
    """Share in [0, 1] → percent."""
    return p(100 * x, d)


def r(v: list[float], d: int = 1, scale: float = 1.0, unit: str = " %") -> str:
    """Range [lo, hi] → "lo–hi unit" (a single value when both round the same)."""
    a, b = (f"{scale * x:.{d}f}" for x in v)
    sep = " to " if "-" in a + b else "–"
    return ((a if a == b else f"{a}{sep}{b}") + unit).replace("-", "−")


def sg(x: float, d: int = 1) -> str:
    """Signed percent (explicit + for increases)."""
    return ("+" if x > 0 else "") + p(x, d)


def f(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace("-", "−")


def n(x: int) -> str:
    return f"{x:,}"


# ------------------------------------------------------------------------------- the claims


def claims(N: dict[str, Any]) -> list[dict[str, Any]]:
    c1, c2, c3, c4, c5 = N["c1"], N["c2"], N["c3"], N["c4"], N["c5"]
    c6, c7, c8, c9, c10, c11 = N["c6"], N["c7"], N["c8"], N["c9"], N["c10"], N["c11"]
    c12 = N["c12"]
    L = []

    rel = c1["d1cpu_cluster_median_rel_pct"]
    pb = c1["d1cpu_cluster_practical_better"]
    mr = c1["machine_median_rel_pct"]
    og = c1["other_cluster_gains"]
    nm = c1["machine_practical_better_any"]
    mach = f"{nm} cells" if nm else "no cell"
    L.append(
        {
            "id": "C1",
            "title": "Reconciliation accuracy (RQ-A)",
            "status": "confirmatory (F-REC, Holm within base model)",
            "wording": (
                "Point reconciliation helps accuracy only modestly, and mostly at the top level where "
                "the base forecasts are strongly incoherent. "
                f"At the D1 TimeTrack cpu cluster (base-forecast incoherence {r(c1['d1cpu_cluster_incoherence_pct'])}; "
                f"elsewhere ≤ {p(c1['other_cells_incoherence_max_pct'])}), BU, MinT-shrink, WLS-var and NN-MinT-shrink "
                f"lower the median test MASE by {p(-rel['bu'])}, {p(-rel['mint_shrink'])}, {p(-rel['wls_var'])} and "
                f"{p(-rel['nn_mint_shrink'])}. Of {c1['d1cpu_cluster_cells']} model × lead cells, they are significantly "
                f"better by > 5 % in {pb['bu']}, {pb['mint_shrink']}, {pb['wls_var']} and {pb['nn_mint_shrink']}. "
                f"Smaller gains also appear at the D1 mem cluster ({r(og['D1 mem']['median_rel_pct'])}; "
                f"{r(og['D1 mem']['practical_better'], 0, unit='')} of {og['D1 mem']['cells']} cells better by > 5 %) and the "
                f"D2 mem cluster ({r(og['D2 mem']['median_rel_pct'])}; {r(og['D2 mem']['practical_better'], 0, unit='')} of "
                f"{og['D2 mem']['cells']}), where base incoherence is small. At the machine level, these four methods "
                f"are significantly better by > 5 % in {mach}. "
                f"At the D1 cpu and mem clusters, BU already delivers the MinT-shrink gain (median BU share "
                f"{f(c1['bu_share_d1cpu_cluster'])} and {f(c1['bu_share_d1mem_cluster'])}); at D2 Alibaba 2018 parents "
                f"the share is {r(c1['bu_share_d2_parents'], 2, unit='')}. "
                f"On D2 cpu, BU, the WLS / MinT-shrink projections and NN-MinT-shrink change the median MASE by "
                f"{p(c1['d2cpu_parents_max_abs_median_rel_pct'])} at parents and {p(c1['d2cpu_machine_bu_wls_mint_max_abs_pct'])} "
                f"at machines. MinT-sample is worse by {r(c1['d2cpu_parents_mint_sample_pct'])} at parents. "
                f"At the machine level, methods that change the bottom series are worse: OLS by {r(mr['ols'])}, "
                f"WLS-struct by {r(mr['wls_struct'])} and TD-hist by {r(mr['td_hist'])}. "
                f"ERM is significantly worse in {c1['erm_frec']['worse']} of {c1['erm_frec']['cells']} F-REC cells "
                f"and better in {c1['erm_frec']['better']}."
            ),
            "scope": "Both datasets, all levels, primary base-forecast set, test split; MASE.",
            "evidence": "PHASE3_TABLES T1, T2, T5, T16a; PHASE3_REPORT §5.1–5.2.",
            "limits": "D1 cpu cluster is a constructed aggregate (L1). ERM fails out of sample (L6).",
        }
    )

    L.append(
        {
            "id": "C2",
            "title": "Base model first",
            "status": "descriptive (MCS 10 % membership)",
            "wording": (
                "The choice of base model matters more than the choice of reconciliation method. In "
                f"{c2['cells_model_share_below_method_share']} of {c2['cells']} dataset × metric × level × lead cells, "
                "the MCS keeps a smaller share of base models than of methods. Median shares, models vs methods: "
                f"D2 {s(c2['D2']['median_model_share'], 0)} vs {s(c2['D2']['median_method_share'], 0)}; "
                f"D1 {s(c2['D1']['median_model_share'], 0)} vs {s(c2['D1']['median_method_share'], 0)}."
            ),
            "scope": "Primary set, test split, MCS at 10 % over all model × method routes.",
            "evidence": "PHASE3_TABLES T9, T10; stored `phase3_mcs`.",
            "limits": "MCS is a set statement and not a ranking. PatchTST is reduced in size and under-trained on D1 (L3).",
        }
    )

    L.append(
        {
            "id": "C3",
            "title": "Margin policy vs point reconciliation",
            "status": "confirmatory (C4.1) — D2 only",
            "wording": (
                "On D2 Alibaba 2018, the choice of margin policy changes decision cost more than point "
                f"reconciliation does. This holds in {c3['D2']['coherent_policy_larger']} of {c3['D2']['cells']} parent "
                f"cells on coherent routes: median |rel| is {r(c3['D2']['policy_coherent_pct'])} for the policy and "
                f"{r(c3['D2']['recon_pct'])} for reconciliation. **It does not hold on D1 TimeTrack.** There, "
                f"reconciliation is larger in {c3['D1']['cells'] - c3['D1']['coherent_policy_larger']} of "
                f"{c3['D1']['cells']} cells (policy {r(c3['D1']['policy_coherent_pct'], 2)}, reconciliation "
                f"{r(c3['D1']['recon_pct'])}). Pooled: {c3['coherent'][0]} of {c3['coherent'][1]} on coherent routes, "
                f"{c3['all_routes'][0]} of {c3['all_routes'][1]} on all routes."
            ),
            "scope": "Parent levels, primary scenario, F-DEC1 vs F-DEC3; stated for D2 only.",
            "evidence": "PHASE4_TABLES T4; PHASE5_FOLLOWUP §1 (C4.1 coherent routes); stored `phase4_check2_c41`.",
            "limits": "D2 has 3 folds and a short history (L2).",
        }
    )

    fd = c4["fdec1_mbu"]
    L.append(
        {
            "id": "C4",
            "title": "M-BU over-covers parents",
            "status": "confirmatory (C3 rule, F-DEC1); mechanism exploratory",
            "wording": (
                "Summing child margins (M-BU) over-reserves at parent nodes. At the D2 parent levels, the M-BU "
                f"violation rate is {r(c4['d2_parent_viol_mbu_pct'])} against a 5 % target. M-BU is more expensive than "
                f"M-IND by {r(c4['primary_rel_parents_pct'])} in the primary scenario, and the ≥ 75 % scenario rule holds in "
                f"{c4['rule_parent_cells']['holds']} of {c4['rule_parent_cells']['with_direction']} parent cells with a "
                f"direction. F-DEC1 finds M-BU significantly worse than M-IND in {p(fd['worse_pct'])} of "
                f"{n(fd['cells'])} cells and better in {p(fd['better_pct'])}. "
                "*Exploratory mechanism:* residual quantiles are not additive. At D2 domains (q = 0.95), the sum of "
                f"child quantiles is {r(c4['nonadd_d2_domain_ratio_q95'], 2, unit='')}× the parent quantile. "
                f"Coverage of the summed margin is {r(c4['nonadd_d2_domain_cov_sum_q95'], 0, 100)}, against "
                f"{r(c4['nonadd_d2_domain_cov_own_q95'], 0, 100)} for the parent's own margin. "
                f"The median child correlation is {r(c4['nonadd_d2_domain_corr'], 2, unit='')}."
            ),
            "scope": "Parent levels; primary scenario plus the 12-scenario rule; F-DEC1 over all levels.",
            "evidence": "PHASE4_TABLES T2, T8, T12; PHASE4_REPORT §5 (D-047 note); PHASE5_FOLLOWUP FU4.",
            "limits": "The mechanism is descriptive and was not pre-registered. D2 aggregates are constructed (L1).",
        }
    )

    h1b, h1t, h2b, h2t, h2i, h4 = (
        c5[k] for k in ("h1_bu", "h1_td", "h2_bu", "h2_td", "h2_ind", "h4")
    )
    mv = c5["machine_viol_pct"]
    L.append(
        {
            "id": "C5",
            "title": "Coherence–calibration trade-off (PCR)",
            "status": "confirmatory (H1, H2, H4) — mostly not supported",
            "wording": (
                "PCR blends M-BU (λ = 1) and M-TD (λ = 0). "
                f"**H1 not supported:** PCR is better calibrated than M-BU in {h1b['holds_registered']} of {h1b['cells']} "
                f"dataset × metric cells (the opposite holds under the ≥ 75 % rule in {h1b['holds_opposite']}). Against "
                f"M-TD it is better in the primary scenario in {h1t['primary_registered_direction']} of {h1t['cells']} "
                f"cells, but the ≥ 75 % rule holds in {h1t['holds_registered']}. "
                f"**H2 holds against M-BU only:** PCR is cheaper in {h2b['holds_registered']} of {h2b['cells']} cells "
                f"(primary {r(c5['h2_bu_primary_pct'])}). Against M-TD the rule holds in {h2t['holds_registered']} "
                f"of {h2t['cells']} and against M-IND in {h2i['holds_registered']} of {h2i['cells']}. "
                f"**H4 not supported:** adding PCR to the selector holds in {h4['holds_registered']} of {h4['cells']} "
                f"cells ({h4['zero']} with an exactly zero contrast). "
                f"Under the SLA rule at r ≤ 10, λ* = 0 (M-TD-like) in {r(c5['lambda0_share_sla_r_le10'], 0, 100)} of "
                f"selections. D1 has λ* = 1 in {r(c5['lambda1_share_sla_r_le10']['D1'], 0, 100)}. "
                f"Machine-level violation rates (target 5 %) are PCR {p(mv['D2 cpu pcr'])} vs M-TD {p(mv['D2 cpu m_td'])} "
                f"on D2 cpu and {p(mv['D2 mem pcr'])} vs {p(mv['D2 mem m_td'])} on D2 mem. "
                "*Honesty note:* PCR was proposed after the Phase 4 results were seen. Its hypotheses were "
                "pre-registered before it was run (v1.3), and they are reported as they came out."
            ),
            "scope": "Five dataset × metric cells, 12 scenarios, primary scenario sla5_r10.",
            "evidence": "PHASE5_TABLES T2, T4, T6, T16; PHASE5_REPORT §3; D-048.",
            "limits": "PCR was proposed after Phase 4 (L9). Conditioning at q = 0.5 (L8).",
        }
    )

    h3 = c6["h3"]
    dc = c6["decomposition_median_over_leads"]
    c2r = c6["c2"]
    L.append(
        {
            "id": "C6",
            "title": "Decision-aware vs accuracy-aware selection",
            "status": "confirmatory (H3); decomposition descriptive",
            "wording": (
                "The decision-aware selector is cheaper than the accuracy-aware comparator c1 "
                f"in {h3['holds']} of {h3['with_direction']} cells (primary {r(h3['primary_pct'])}). "
                "The gain over c1 splits per lead into a margin-policy part (c1 − c2: MinT-shrink + M-BU vs "
                "independent + M-IND) and a route-selection part (c2 − selector). Medians over leads, in % of "
                "reactive cost (medians, so the parts need not add up): "
                + "; ".join(
                    f"{k} gain {p(v['gain_total_pct'])}, policy {p(v['part_mint_bu_vs_ind_mind_pct'])}, "
                    f"selection {p(v['part_selection_pct'])}"
                    for k, v in dc.items()
                )
                + "."
                + " On D2 the gain comes from the margin-policy part, i.e. from avoiding c1's "
                "MinT-shrink + M-BU; on D1 cpu and mem it comes from route selection. "
                "Against c2 (independent + M-IND), the selector is not consistently better on D2 "
                f"(cpu {p(c2r['D2 cpu']['pct'])}, mem {p(c2r['D2 mem']['pct'])}; the rule fails). On D1 it is better by "
                f"{r([-c2r['D1 disk']['pct'], -c2r['D1 cpu']['pct']])} and the rule holds. At the D1 cluster, MASE "
                f"and cost rankings barely agree (Kendall τ-b {r(c6['d1_cluster_tau_ind_td_range'], 2, unit='')} under "
                f"M-IND / M-TD, {r(c6['d1_cluster_tau_bu_range'], 2, unit='')} under M-BU)."
            ),
            "scope": "Five dataset × metric cells, primary scenario plus the 12-scenario rule.",
            "evidence": "PHASE5_TABLES T8, T9, T16, FU1, FU2; PHASE4_TABLES T10.",
            "limits": "c2 is a co-headline added in the follow-up and is descriptive.",
        }
    )

    L.append(
        {
            "id": "C7",
            "title": "The most accurate route is not the cheapest",
            "status": "descriptive (C4.7)",
            "wording": (
                "The route with the best MASE is not the route with the lowest decision cost in "
                f"{r(c7['share_best_differs_primary_pct'], 0)} of lead cells in the primary scenario, and in "
                f"{r(c7['share_best_differs_all_scen_pct'], 0)} over all 12 scenarios "
                f"({c7['cells']} dataset × metric × level cells)."
            ),
            "scope": "Model × method routes, all levels, test split.",
            "evidence": "PHASE4_TABLES T10; stored `phase4_agreement`.",
            "limits": "Counts the identity of the best route only, not the size of the cost gap.",
        }
    )

    h5, fdb, fdt = c8["h5"], c8["fdec2"]["m_bu"], c8["fdec2"]["m_td"]
    L.append(
        {
            "id": "C8",
            "title": "Dynamic vs static provisioning (RQ3)",
            "status": "confirmatory (H5, F-DEC2)",
            "wording": (
                "Dynamic provisioning is cheaper than the best static profile. **H5 holds** in "
                f"{h5['holds']} of {h5['with_direction']} cells (primary {r(h5['primary_pct'], 0)}). The exception is "
                f"{', '.join(h5['failing'])}: the rule holds in {s(h5['share_same_failing'][0], 0)} of scenarios there, "
                "because static profiles are competitive under tight SLAs; the selector picks a static profile in "
                f"{r(c8['d1cpu_sla1_static_share'], 0, 100)} of sla1 selections. "
                "**F-DEC2:** each base model's best route is compared with static p95 / p99. With M-TD it is significantly "
                f"better by > 5 % in {p(fdt['practical_pct'])} of {n(fdt['cells'])} cells (median {p(fdt['median_rel_pct'], 0)}). "
                f"With M-BU the figure is {p(fdb['practical_pct'])} (median {p(fdb['median_rel_pct'], 0)})."
            ),
            "scope": "Five cells (H5); all model × lead × level cells (F-DEC2); primary set.",
            "evidence": "PHASE5_TABLES T11, T16; PHASE4_TABLES T7, T7b.",
            "limits": "Reservations are unclipped and can exceed capacity (L7).",
        }
    )

    L.append(
        {
            "id": "C9",
            "title": "Calibration under shift",
            "status": "descriptive (C4.5)",
            "wording": (
                "Validation-calibrated margins mostly hold their target on test. Under M-IND, the median "
                f"violation rate per cell is {r(c9['sla5_r10']['median_pct'])} at a 5 % target (the 90th percentile "
                f"over routes reaches {p(c9['sla5_r10']['q90_max_pct'])}), {r(c9['sla1_r10']['median_pct'])} at 1 % "
                f"and {r(c9['cm_r1']['median_pct'], 0)} at 50 %. The exception is D1 fold 5, a distribution shift: "
                f"{r(c9['d1_fold5_viol_pct'])} at a 5 % target, against {r(c9['d1_other_folds_viol_pct'])} on the "
                "other folds."
            ),
            "scope": "M-IND, test split, all datasets and levels; per-fold on D1.",
            "evidence": "PHASE4_TABLES T8, T8b.",
            "limits": "D2 has 3 folds, so shift on D2 cannot be studied fold by fold (L2).",
        }
    )

    L.append(
        {
            "id": "C10",
            "title": "Rule stability",
            "status": "descriptive",
            "wording": (
                "The selector's choice is stable at the family level but not at the route level. Across "
                f"folds, the modal family is chosen in {s(c10['share_modal_family'], 0)} of selections, the modal "
                f"method × policy in {s(c10['share_modal_method_policy'], 0)} and the modal route in "
                f"{s(c10['share_modal_route'], 0)}. Of the {c10['nonmodal']} non-modal selections (out of "
                f"{c10['selections']}), {p(c10['nonmodal_test_within5_pct'], 0)} are within 5 % of the modal route's test "
                f"cost, and {p(c10['nonmodal_in_mcs_any_pct'], 0)} are in the MCS at some level."
            ),
            "scope": "Selector over folds, primary scenario.",
            "evidence": "PHASE5_TABLES T10; PHASE5_FOLLOWUP FU5.",
            "limits": "Few folds (8 on D1, 3 on D2).",
        }
    )

    a, d1b, d1m = c11["all bu"], c11["D1 bu"], c11["D1 mint_shrink"]
    L.append(
        {
            "id": "C11",
            "title": "Incoherence and decision gain",
            "status": "exploratory (not in any Holm family)",
            "wording": (
                "Where base forecasts are more incoherent, reconciliation lowers decision cost more "
                f"(Spearman ρ {f(a['rho'])} for BU and {f(c11['all mint_shrink']['rho'])} for MinT-shrink, "
                f"{a['cells']} parent cells). The association comes from D1 "
                f"(ρ {f(d1b['rho'])} and {f(d1m['rho'])}). On D2 it is not significant "
                f"(ρ {f(c11['D2 bu']['rho'])}, p = {f(c11['D2 bu']['p'])}; {f(c11['D2 mint_shrink']['rho'])}, "
                f"p = {f(c11['D2 mint_shrink']['p'])})."
            ),
            "scope": "Parent levels, primary scenario; correlation across base models and leads.",
            "evidence": "PHASE4_TABLES T9; stored `phase4_incoherence_gain`.",
            "limits": "A correlation, not a test of mechanism.",
        }
    )
    cf, mv, sp = c12["conflict_mind_pct"], c12["machine_viol_pct"], c12["d2_selector_policy"]
    fp, d3 = c12["fdec1_mtd_parents"], c12["fdec3_d1_cpu_cluster"]
    ind = [v["independent"] for v in cf.values()]
    L.append(
        {
            "id": "C12",
            "title": "Price of incoherence vs price of coherence",
            "status": "descriptive (Phase 7 revision, D-051; from stored Phase 4/5 outputs)",
            "wording": (
                "Under M-IND, the median reservation conflict |R_parent − Σ R_children| / R_parent at "
                f"parents is {r([min(ind), max(ind)])} across dataset × metric × parent level (D2 cpu domain "
                f"{p(cf['D2 cpu domain']['independent'])}, D1 cpu cluster {p(cf['D1 cpu cluster']['independent'])}). "
                "Point reconciliation with M-IND margins barely changes it "
                f"(D2 cpu domain {r(cf['D2 cpu domain']['reconciled'])} with BU, MinT-shrink or WLS-var) "
                f"except at the D1 cpu cluster ({r(cf['D1 cpu cluster']['reconciled'])}); coherent policies "
                "remove it by construction. Point reconciliation does not lower cost where the base "
                "forecasts are most incoherent: at the D1 cpu cluster, with M-IND margins (F-DEC3), BU and "
                f"MinT-shrink change cost by {sg(d3['bu']['median_rel_pct'])} and {sg(d3['mint_shrink']['median_rel_pct'])} "
                f"(median) and are significantly worse in {d3['bu']['worse']} and {d3['mint_shrink']['worse']} of "
                f"{d3['bu']['cells']} model × lead cells (better in {d3['bu']['better']} and {d3['mint_shrink']['better']}). "
                "Coherent top-down margins (M-TD) cost about the same as M-IND at "
                f"parents (F-DEC1 median rel {r(c12['mtd_vs_mind_parents_median_pct'])}; significantly worse in "
                f"{p(fp['worse_pct'])} and better in {p(fp['better_pct'])} of {n(fp['cells'])} parent cells) and "
                f"{r(c12['mtd_vs_mind_machines_median_pct'])} at machines, but they shift violations to the "
                f"machines: on D2 the machine violation rate is {p(mv['D2 cpu m_td'])} (cpu) and "
                f"{p(mv['D2 mem m_td'])} (mem) under M-TD against {p(mv['D2 cpu m_ind'])} and "
                f"{p(mv['D2 mem m_ind'])} under M-IND (target 5 %). On D2 the selector picks M-TD in "
                f"{sp.get('m_td', 0)} and M-IND in {sp.get('m_ind', 0)} of {sp['selections']} fold × lead "
                "selections (primary scenario)."
            ),
            "scope": "Parent levels for conflict (SLA τ = 5 %); F-DEC3 at the D1 cpu cluster; F-DEC1 M-TD vs M-IND at parents and machines; "
            "machine level for violations; primary scenario, test split, primary set.",
            "evidence": "PHASE4_TABLES T2, T5, T6; stored `phase4_parents`, `phase4_dm`, "
            "`phase4_route_table`, `phase5_selection`; T3 (F-DEC3).",
            "limits": "Descriptive, added after the results were known; no new test. Whether a conflict "
            "matters depends on whether reservations must partition a quota, which the cost does not price.",
        }
    )
    return L


def limitations(N: dict[str, Any]) -> list[tuple[str, str, str]]:
    ne = N["limits"]["mint_sample_not_estimable"]
    return [
        (
            "L1",
            "The aggregates are constructed: every D2 Alibaba 2018 level above the machine, and the D1 TimeTrack cpu cluster, are sums of the machine series and not native measurements.",
            "PHASE1_REPORT; `docs/reports/alibaba2018_hierarchy.md`, `timetrack_hierarchy.md`.",
        ),
        (
            "L2",
            "D2 has a short history: 6.13 days and 3 folds, with only 770 origins in the fold-3 test.",
            "PHASE1_REPORT; `docs/reports/alibaba2018_folds.md`.",
        ),
        ("L3", "PatchTST is reduced in size and under-trained on D1.", "PHASE3_REPORT §2 and §8."),
        (
            "L4",
            "Some cells are still at the edge of the search range or at the epoch cap after the single extension: Ridge on D1 disk, DLinear on D2 mem, PatchTST on D1 cpu / disk / mem.",
            "PHASE3_REPORT §2 and §8.",
        ),
        (
            "L5",
            f"MinT-sample is not estimable (condition number > 1e10) in {ne[0]} of {n(ne[1])} partition × lead cells. These cells are reported as not estimable and are not imputed.",
            "PHASE3_TABLES T18.",
        ),
        (
            "L6",
            "ERM fails out of sample (C1): it is significantly worse than independent in most F-REC cells.",
            "PHASE3_TABLES T2.",
        ),
        (
            "L7",
            "Reservations are unclipped. Some are negative or exceed physical capacity.",
            "PHASE4_TABLES T17.",
        ),
        (
            "L8",
            "The allocation rule is ill-conditioned at q = 0.5 (scenario cm_r1 only) in 66 partitions outside D-042, so those M-TD / PCR results depend on noise.",
            "D-044; PHASE5_FOLLOWUP FU3.",
        ),
        (
            "L9",
            "PCR was proposed after the Phase 4 results were seen. It was pre-registered (v1.3) before it was run.",
            "PREREGISTRATION v1.3; PHASE5_REPORT.",
        ),
        (
            "L10",
            "The M-TD allocation rule was amended to a positive-part rule (D-036) after the pre-registration was tagged. The registered rule is reported as a sensitivity analysis.",
            "D-036; PHASE4_TABLES T20; PHASE5_TABLES T14.",
        ),
        (
            "L11",
            "All runs used a single machine: a MacBook Air (Apple M3, 8 cores, 24 GB), run locally. There was no cluster and no GPU other than MPS.",
            "PHASE1_REPORT; `docs/reports/ENVIRONMENT.md`.",
        ),
    ]


def deviations() -> list[tuple[str, str]]:
    out = []
    for line in DECISIONS.read_text().splitlines():
        m = re.match(r"\| [0-9-]+ \| (D-\d{3}) \| (.+?) \|", line)
        if not m:
            continue
        txt = m.group(2)
        b = re.match(r"\*\*(.+?)\*\*", txt)
        plain = txt.replace("**", "")
        first = re.split(r"(?<!i\.e)(?<!e\.g)\.\s+(?=[A-Z*(`])", plain)
        one = b.group(1) if b and len(b.group(1)) > 30 else ". ".join(first[:2] if b else first[:1])
        one = one.strip().rstrip(".;:, ")
        if len(one) > 160:
            one = one[:157].rsplit(" ", 1)[0] + " …"
        out.append((m.group(1), one))
    return out


# ------------------------------------------------------------------------------- rendering


def render(N: dict[str, Any], hashes: dict[str, str]) -> str:
    o = ["# Claims ledger", "",
         "Generated by `da paper claims` from the stored evaluation outputs. **Do not edit by hand.**",
         "`da paper check` re-renders this file and fails on any difference. The numbers are also in",
         "`claims_numbers.json`, together with the SHA-256 of every input.", "",
         "Status labels: *confirmatory* means pre-registered and tested with Holm and / or the ≥ 75 % "
         "scenario rule (with the D-043 / D-047 zero convention). *Descriptive* means reported "
         "without a test. *Exploratory* means not pre-registered.", ""]  # fmt: skip
    for c in claims(N):
        o += [f"## {c['id']}. {c['title']}", "",
              f"- **Status:** {c['status']}", f"- **Scope:** {c['scope']}", "",
              c["wording"], "",
              f"- **Evidence:** {c['evidence']}", f"- **Limits:** {c['limits']}", ""]  # fmt: skip
    o += ["## Limitations", ""]
    o += [f"- **{i}.** {t} *Evidence:* {e}" for i, t, e in limitations(N)]
    o += ["", f"## Deviations (D-001 to {deviations()[-1][0]})", "",
          "One line per logged decision. The full text, with reason and effect, is in "
          "[DECISIONS.md](../design/DECISIONS.md).", ""]  # fmt: skip
    o += [f"- [{i}](../design/DECISIONS.md) {t}" for i, t in deviations()]
    o += ["", "## Inputs", "", "| file | sha256 |", "|---|---|"]
    o += [f"| `{k}` | `{v[:16]}…` |" for k, v in hashes.items()]
    return "\n".join(o) + "\n"


def build() -> tuple[str, dict[str, Any]]:
    inputs.reset()
    N = numbers()
    hashes = inputs.snapshot()
    return render(N, hashes), {"numbers": N, "inputs": hashes}


def write() -> tuple[Path, Path]:
    md, js = build()
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(js, indent=1, sort_keys=True) + "\n")
    return OUT_MD, OUT_JSON
