"""`da paper macros`: write ``paper/numbers.tex``, one ``\\newcommand`` per number the manuscript
uses (Phase 7). Every result number comes from ``docs/paper/claims_numbers.json`` (the claims
ledger), formatted as in ``CLAIMS.md``. Structural numbers come from the data and configuration
(hierarchy specs, lead steps, the Fig. 1 counts) or from pre-registered constants. The PCR-frontier
endpoints come from the compact Fig. 5 sidecar, which ``da paper check`` also recomputes.

``da paper check`` regenerates this file and fails on any difference. It also scans the
manuscript sources for result-like digit patterns outside ``numbers.tex``, tables and figures
(:func:`scan_sources`)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from decision_aware.paper import style

ROOT = style.ROOT
PAPER_DIR = ROOT / "paper"
OUT = PAPER_DIR / "numbers.tex"
NUMBERS = ROOT / "docs" / "paper" / "claims_numbers.json"
FIG = ROOT / "docs" / "paper" / "figures"

# pre-registered constants (PREREGISTRATION §4, §11, E5, E8, F2); not results
PREREG = {"practical_pct": 5, "mcs_pct": 10, "tau_primary_pct": 5, "r_primary": 10,
          "q_nonadd": 0.95, "q_median": 0.5, "n_lambda": 11, "lambda_step": 0.1,
          "taus_pct": (1, 5), "ratios": (1, 5, 10, 20), "rule_pct": 75, "n_seeds": 3,
          "context_steps": 512, "embargo_min": 90,
          "d2_window_s": (161_440, 691_190)}  # fmt: skip


# ------------------------------------------------------------------------------- LaTeX formats


def _minus(s: str) -> str:
    return s.replace("-", "$-$")


def num(x: float, d: int = 1) -> str:
    return _minus(f"{x:.{d}f}")


def pct(x: float, d: int = 1) -> str:
    """Percent value already in % units."""
    return num(x, d) + r"\,\%"


def spct(x: float, d: int = 1) -> str:
    """Signed percent: explicit + for increases."""
    return ("+" if x > 0 else "") + pct(x, d)


def share(x: float, d: int = 0) -> str:
    """Share in [0, 1] → percent."""
    return pct(100 * x, d)


def rng(v: list[float], d: int = 1, scale: float = 1.0, unit: str = r"\,\%") -> str:
    """Range [lo, hi] → "lo--hi" (" to " when a bound is negative), as the ledger's r()."""
    a, b = (f"{scale * x:.{d}f}" for x in v)
    if a == b:
        return _minus(a) + unit
    sep = " to " if "-" in a + b else "--"
    return f"{_minus(a)}{sep}{_minus(b)}" + unit


def integer(x: int) -> str:
    return f"{int(x):,}".replace(",", "{,}")


# ------------------------------------------------------------------------------- sources


def _n() -> dict[str, Any]:
    return json.loads(NUMBERS.read_text())["numbers"]


def _sidecar(name: str) -> dict[str, Any]:
    return json.loads((FIG / f"{name}.json").read_text())


def _structure() -> dict[str, Any]:
    from decision_aware.hierarchy.spec import HierarchySpec
    from decision_aware.settings import data_paths

    proc = data_paths().processed
    cnt = {}
    for ds in ("timetrack", "alibaba2018"):
        spec = HierarchySpec.from_dict(json.loads((proc / ds / "hierarchy_cpu.json").read_text()))
        cnt[ds] = spec.counts()
    leads = yaml.safe_load((ROOT / "configs" / "leads.yaml").read_text())["steps"]
    fig1 = _sidecar("fig1_design")["tables"]["counts"][0]
    grid = {ds: json.loads((proc / ds / "splits.json").read_text())["grid"]
            for ds in ("timetrack", "alibaba2018")}  # fmt: skip
    return {"counts": cnt, "leads": leads, "fig1": fig1, "grid": grid}


def _frontier() -> dict[tuple[str, str, str, float], dict[str, float]]:
    rows = _sidecar("fig5_pcr_frontier_compact")["tables"]["frontier"]
    return {(r["dataset"], r["metric"], r["level"], round(r["lam"], 1)): r for r in rows}


def _lead_list(ds: str, leads: dict[str, dict[str, int]]) -> str:
    """Lead minutes: whole minutes when every lead is (D2), else one decimal (D1, dt = 42.29 s)."""
    m = [style.lead_min(ds, s) for s in leads[ds].values()]
    whole = all(abs(x - round(x)) < 1e-9 for x in m)
    v = [f"{x:.0f}" if whole else f"{x:.1f}" for x in m]
    return ", ".join(v[:-1]) + " and " + v[-1]


# ------------------------------------------------------------------------------- the macros


def macros() -> list[tuple[str, str, str]]:
    """(name, LaTeX value, source) for every macro, in a stable order."""
    N = _n()
    S = _structure()
    F = _frontier()
    c1, c2, c3, c4, c5 = N["c1"], N["c2"], N["c3"], N["c4"], N["c5"]
    c6, c7, c8, c9, c10, c11 = N["c6"], N["c7"], N["c8"], N["c9"], N["c10"], N["c11"]
    dec = c6["decomposition_median_over_leads"]
    M: list[tuple[str, str, str]] = []

    def add(name: str, value: str, src: str) -> None:
        if not re.fullmatch(r"[A-Za-z]+", name):
            raise ValueError(f"macro name must be letters only: {name}")
        M.append((name, value, src))

    # --- structure (data / config / pre-registration)
    d1, d2 = S["counts"]["timetrack"], S["counts"]["alibaba2018"]
    add("NMachDOne", integer(d1["machine"]), "hierarchy spec D1")
    add("NMachDTwo", integer(d2["machine"]), "hierarchy spec D2")
    add("NDomDTwo", integer(d2["domain"]), "hierarchy spec D2")
    add("NNodesDTwo", integer(sum(d2.values())), "hierarchy spec D2")
    add("NFoldsDOne", integer(S["fig1"]["folds_D1"]), "fig1 sidecar")
    add("NFoldsDTwo", integer(S["fig1"]["folds_D2"]), "fig1 sidecar")
    add("NModelsDOne", integer(S["fig1"]["models_D1"]), "fig1 sidecar")
    add("NModelsDTwo", integer(S["fig1"]["models_D2"]), "fig1 sidecar")
    add("NMethods", integer(S["fig1"]["methods"]), "fig1 sidecar")
    add("NScenarios", integer(S["fig1"]["scenarios"]), "fig1 sidecar")
    add("NComparators", integer(S["fig1"]["comparators"]), "fig1 sidecar")
    add("LeadsDOne", _lead_list("timetrack", S["leads"]), "configs/leads.yaml × dt")
    add("LeadsDTwo", _lead_list("alibaba2018", S["leads"]), "configs/leads.yaml × dt")
    a, b = PREREG["d2_window_s"]
    add("DTwoDays", f"{(b - a) / 86400:.2f}", "prereg §3 window")
    add("PracticalPct", pct(PREREG["practical_pct"], 0), "prereg §11")
    add("McsPct", pct(PREREG["mcs_pct"], 0), "prereg §11")
    add("RulePct", pct(PREREG["rule_pct"], 0), "prereg E8")
    add("TauPrimary", pct(PREREG["tau_primary_pct"], 0), "prereg E8")
    add("TauLow", pct(PREREG["taus_pct"][0], 0), "prereg E5")
    add("RPrimary", integer(PREREG["r_primary"]), "prereg E8")
    add(
        "RatioList",
        ", ".join(str(x) for x in PREREG["ratios"]),  # used inside math set braces
        "prereg E8",
    )
    add("NRatios", integer(len(PREREG["ratios"])), "prereg E8")
    add("NSlaScen", integer(len(PREREG["taus_pct"]) * len(PREREG["ratios"])), "prereg E8")
    add("QNonAdd", f"{PREREG['q_nonadd']:.2f}", "prereg FU4")
    add("QMedian", f"{PREREG['q_median']:.1f}", "prereg F2")
    add("NLambda", integer(PREREG["n_lambda"]), "prereg F2")
    add("LambdaStep", f"{PREREG['lambda_step']:.1f}", "prereg F2")
    add("NSeeds", integer(PREREG["n_seeds"]), "prereg §12")
    add("ContextSteps", integer(PREREG["context_steps"]), "prereg §5")
    add("EmbargoMin", integer(PREREG["embargo_min"]), "prereg §5")
    add("RuleMinScen", integer(-(-PREREG["rule_pct"] * S["fig1"]["scenarios"] // 100)), "prereg E8")

    # --- C1 accuracy
    rel = c1["d1cpu_cluster_median_rel_pct"]
    pb = c1["d1cpu_cluster_practical_better"]
    add("IncohDOneCpuCluster", rng(c1["d1cpu_cluster_incoherence_pct"]), "c1")
    add("IncohElsewhereMax", pct(c1["other_cells_incoherence_max_pct"]), "c1")
    add("MaseGainBU", pct(-rel["bu"]), "c1")
    add("MaseGainMinT", pct(-rel["mint_shrink"]), "c1")
    add("MaseGainWLS", pct(-rel["wls_var"]), "c1")
    add("MaseGainNNMinT", pct(-rel["nn_mint_shrink"]), "c1")
    add("MaseCellsDOneCpu", integer(c1["d1cpu_cluster_cells"]), "c1")
    add("MaseBetterBU", integer(pb["bu"]), "c1")
    add("MaseBetterMinT", integer(pb["mint_shrink"]), "c1")
    add("MaseBetterWLS", integer(pb["wls_var"]), "c1")
    add("MaseBetterNNMinT", integer(pb["nn_mint_shrink"]), "c1")
    og = c1["other_cluster_gains"]
    add("MaseRelDOneMem", rng(og["D1 mem"]["median_rel_pct"]), "c1")
    add("MaseRelDTwoMem", rng(og["D2 mem"]["median_rel_pct"]), "c1")
    add("BUShareDOneCpu", f"{c1['bu_share_d1cpu_cluster']:.2f}", "c1")
    add("BUShareDOneMem", f"{c1['bu_share_d1mem_cluster']:.2f}", "c1")
    add("BUShareDTwo", rng(c1["bu_share_d2_parents"], 2, unit=""), "c1")
    add("ErmWorse", integer(c1["erm_frec"]["worse"]), "c1")
    add("ErmCells", integer(c1["erm_frec"]["cells"]), "c1")
    add("MintSampleWorseDTwo", rng(c1["d2cpu_parents_mint_sample_pct"]), "c1")
    add("OlsMachineWorse", rng(c1["machine_median_rel_pct"]["ols"]), "c1")
    # --- C2
    add("MCSCellsModelSmaller", integer(c2["cells_model_share_below_method_share"]), "c2")
    add("MCSCells", integer(c2["cells"]), "c2")
    add("MCSModelShareDTwo", share(c2["D2"]["median_model_share"]), "c2")
    add("MCSMethodShareDTwo", share(c2["D2"]["median_method_share"]), "c2")
    add("MCSModelShareDOne", share(c2["D1"]["median_model_share"]), "c2")
    add("MCSMethodShareDOne", share(c2["D1"]["median_method_share"]), "c2")
    # --- C3
    add("PolicyLargerDTwo", integer(c3["D2"]["coherent_policy_larger"]), "c3")
    add("ParentCellsDTwo", integer(c3["D2"]["cells"]), "c3")
    add("PolicyEffectDTwo", rng(c3["D2"]["policy_coherent_pct"]), "c3")
    add("ReconEffectDTwo", rng(c3["D2"]["recon_pct"]), "c3")
    add("ReconLargerDOne", integer(c3["D1"]["cells"] - c3["D1"]["coherent_policy_larger"]), "c3")
    add("ParentCellsDOne", integer(c3["D1"]["cells"]), "c3")
    add("PolicyEffectDOne", rng(c3["D1"]["policy_coherent_pct"], 2), "c3")
    add("ReconEffectDOne", rng(c3["D1"]["recon_pct"]), "c3")
    # --- C4
    add("ViolMBUParentsDTwo", rng(c4["d2_parent_viol_mbu_pct"]), "c4")
    add("CostMBUvsINDParents", rng(c4["primary_rel_parents_pct"]), "c4")
    add("RuleMBUHolds", integer(c4["rule_parent_cells"]["holds"]), "c4")
    add("RuleMBUCells", integer(c4["rule_parent_cells"]["with_direction"]), "c4")
    add("FDecOneWorsePct", pct(c4["fdec1_mbu"]["worse_pct"]), "c4")
    add("FDecOneBetterPct", pct(c4["fdec1_mbu"]["better_pct"]), "c4")
    add("FDecOneCells", integer(c4["fdec1_mbu"]["cells"]), "c4")
    add("NonAddRatio", rng(c4["nonadd_d2_domain_ratio_q95"], 2, unit=r"$\times$"), "c4")
    add("NonAddCovSum", rng(c4["nonadd_d2_domain_cov_sum_q95"], 0, 100), "c4")
    add("NonAddCovOwn", rng(c4["nonadd_d2_domain_cov_own_q95"], 0, 100), "c4")
    add("NonAddCorr", rng(c4["nonadd_d2_domain_corr"], 2, unit=""), "c4")
    # --- C5
    add("HCells", integer(c5["h1_bu"]["cells"]), "c5")
    add("HOneBUHolds", integer(c5["h1_bu"]["holds_registered"]), "c5")
    add("HOneBUOpposite", integer(c5["h1_bu"]["holds_opposite"]), "c5")
    add("HOneTDPrimary", integer(c5["h1_td"]["primary_registered_direction"]), "c5")
    add("HOneTDHolds", integer(c5["h1_td"]["holds_registered"]), "c5")
    add("HTwoBUHolds", integer(c5["h2_bu"]["holds_registered"]), "c5")
    add("HTwoBUPct", rng(c5["h2_bu_primary_pct"]), "c5")
    add("HTwoTDHolds", integer(c5["h2_td"]["holds_registered"]), "c5")
    add("HTwoINDHolds", integer(c5["h2_ind"]["holds_registered"]), "c5")
    add("HFourHolds", integer(c5["h4"]["holds_registered"]), "c5")
    add("HFourZero", integer(c5["h4"]["zero"]), "c5")
    add("LambdaZeroShare", rng(c5["lambda0_share_sla_r_le10"], 0, 100), "c5")
    add("LambdaOneShareDOne", rng(c5["lambda1_share_sla_r_le10"]["D1"], 0, 100), "c5")
    mv = c5["machine_viol_pct"]
    add("ViolMachPCRDTwoCpu", pct(mv["D2 cpu pcr"]), "c5")
    add("ViolMachTDDTwoCpu", pct(mv["D2 cpu m_td"]), "c5")
    add("ViolMachPCRDTwoMem", pct(mv["D2 mem pcr"]), "c5")
    add("ViolMachTDDTwoMem", pct(mv["D2 mem m_td"]), "c5")
    for tag, key in (("DTwoCpuDom", ("alibaba2018", "cpu", "domain")),
                     ("DOneCpuClu", ("timetrack", "cpu", "cluster"))):  # fmt: skip
        lo, hi = F[(*key, 0.0)], F[(*key, 1.0)]
        add(f"Front{tag}ViolTD", pct(100 * lo["viol_med"]), "fig5 compact sidecar")
        add(f"Front{tag}ViolBU", pct(100 * hi["viol_med"]), "fig5 compact sidecar")
        add(f"Front{tag}CostTD", f"{lo['cost_med']:.2f}", "fig5 compact sidecar")
        add(f"Front{tag}CostBU", f"{hi['cost_med']:.2f}", "fig5 compact sidecar")
    # --- C6
    add("HThreeHolds", integer(c6["h3"]["holds"]), "c6")
    add("HThreePct", rng(c6["h3"]["primary_pct"]), "c6")
    for tag, key in (("DTwoCpu", "D2 cpu"), ("DTwoMem", "D2 mem"), ("DOneCpu", "D1 cpu"),
                     ("DOneDisk", "D1 disk"), ("DOneMem", "D1 mem")):  # fmt: skip
        d = dec[key]
        add(f"Gain{tag}", pct(d["gain_total_pct"]), "c6")
        add(f"Pol{tag}", pct(d["part_mint_bu_vs_ind_mind_pct"]), "c6")
        add(f"Sel{tag}", pct(d["part_selection_pct"]), "c6")
    cc = c6["c2"]
    add("VsCTwoDTwoCpu", pct(cc["D2 cpu"]["pct"]), "c6")
    add("VsCTwoDTwoMem", pct(cc["D2 mem"]["pct"]), "c6")
    d1v = [abs(cc[k]["pct"]) for k in ("D1 cpu", "D1 disk", "D1 mem")]
    add("VsCTwoDOneRange", rng([min(d1v), max(d1v)]), "c6")
    add("TauIndTd", rng(c6["d1_cluster_tau_ind_td_range"], 2, unit=""), "c6")
    add("TauBU", rng(c6["d1_cluster_tau_bu_range"], 2, unit=""), "c6")
    # --- C7
    add("BestDiffersPrimary", rng(c7["share_best_differs_primary_pct"], 0), "c7")
    add("BestDiffersAll", rng(c7["share_best_differs_all_scen_pct"], 0), "c7")
    # --- C8
    add("HFiveHolds", integer(c8["h5"]["holds"]), "c8")
    add("HFivePct", rng(c8["h5"]["primary_pct"], 0), "c8")
    add("HFiveShareDOneCpu", share(c8["h5"]["share_same_failing"][0]), "c8")
    add("StaticShareSlaOne", rng(c8["d1cpu_sla1_static_share"], 0, 100), "c8")
    add("FDecTwoTDPct", pct(c8["fdec2"]["m_td"]["practical_pct"]), "c8")
    add("FDecTwoTDMedian", pct(c8["fdec2"]["m_td"]["median_rel_pct"], 0), "c8")
    add("FDecTwoBUPct", pct(c8["fdec2"]["m_bu"]["practical_pct"]), "c8")
    add("FDecTwoBUMedian", pct(c8["fdec2"]["m_bu"]["median_rel_pct"], 0), "c8")
    add("FDecTwoCells", integer(c8["fdec2"]["m_td"]["cells"]), "c8")
    # --- C9
    add("ViolIndFive", rng(c9["sla5_r10"]["median_pct"]), "c9")
    add("ViolFoldFive", rng(c9["d1_fold5_viol_pct"]), "c9")
    add("ViolOtherFolds", rng(c9["d1_other_folds_viol_pct"]), "c9")
    # --- C10
    add("ModalFamily", share(c10["share_modal_family"]), "c10")
    add("ModalMethodPolicy", share(c10["share_modal_method_policy"]), "c10")
    add("ModalRoute", share(c10["share_modal_route"]), "c10")
    add("NonModal", integer(c10["nonmodal"]), "c10")
    add("Selections", integer(c10["selections"]), "c10")
    add("NonModalWithinFive", pct(c10["nonmodal_test_within5_pct"], 0), "c10")
    add("NonModalInMCS", pct(c10["nonmodal_in_mcs_any_pct"], 0), "c10")
    # --- C11
    add("RhoBU", num(c11["all bu"]["rho"], 2), "c11")
    add("RhoMinT", num(c11["all mint_shrink"]["rho"], 2), "c11")
    add("RhoCells", integer(c11["all bu"]["cells"]), "c11")
    add("RhoDOneBU", num(c11["D1 bu"]["rho"], 2), "c11")
    add("RhoDOneMinT", num(c11["D1 mint_shrink"]["rho"], 2), "c11")
    add("RhoDTwoBU", num(c11["D2 bu"]["rho"], 2), "c11")
    add("RhoDTwoMinT", num(c11["D2 mint_shrink"]["rho"], 2), "c11")
    add("PDTwoBU", num(c11["D2 bu"]["p"], 2), "c11")
    add("PDTwoMinT", num(c11["D2 mint_shrink"]["p"], 2), "c11")
    # --- C12 (descriptive, D-051)
    c12 = N["c12"]
    cf, mv, sp = c12["conflict_mind_pct"], c12["machine_viol_pct"], c12["d2_selector_policy"]
    ind = [v["independent"] for v in cf.values()]
    add("ConflictIndRange", rng([min(ind), max(ind)]), "c12")
    add("ConflictIndDTwoCpuDom", pct(cf["D2 cpu domain"]["independent"]), "c12")
    add("ConflictIndDOneCpuClu", pct(cf["D1 cpu cluster"]["independent"]), "c12")
    add("ConflictRecDTwoCpuDom", rng(cf["D2 cpu domain"]["reconciled"]), "c12")
    add("ConflictRecDOneCpuClu", rng(cf["D1 cpu cluster"]["reconciled"]), "c12")
    add("TdVsIndParents", rng(c12["mtd_vs_mind_parents_median_pct"]), "c12")
    add("TdVsIndMachines", rng(c12["mtd_vs_mind_machines_median_pct"]), "c12")
    add("TdWorseParentsPct", pct(c12["fdec1_mtd_parents"]["worse_pct"]), "c12")
    add("TdBetterParentsPct", pct(c12["fdec1_mtd_parents"]["better_pct"]), "c12")
    add("TdParentCells", integer(c12["fdec1_mtd_parents"]["cells"]), "c12")
    add("ViolMachINDDTwoCpu", pct(mv["D2 cpu m_ind"]), "c12")
    add("ViolMachINDDTwoMem", pct(mv["D2 mem m_ind"]), "c12")
    d3 = c12["fdec3_d1_cpu_cluster"]
    add("RecCostBUDOneCpuClu", spct(d3["bu"]["median_rel_pct"]), "c12")
    add("RecCostMinTDOneCpuClu", spct(d3["mint_shrink"]["median_rel_pct"]), "c12")
    add("RecWorseBUDOneCpuClu", integer(d3["bu"]["worse"]), "c12")
    add("RecWorseMinTDOneCpuClu", integer(d3["mint_shrink"]["worse"]), "c12")
    add("RecCellsDOneCpuClu", integer(d3["bu"]["cells"]), "c12")
    add("SelTdDTwo", integer(sp.get("m_td", 0)), "c12")
    add("SelIndDTwo", integer(sp.get("m_ind", 0)), "c12")
    add("SelNDTwo", integer(sp["selections"]), "c12")
    # --- Phase 8 (CLOSER regular paper): further ledger numbers and grid structure
    g1, g2 = S["grid"]["timetrack"], S["grid"]["alibaba2018"]
    add("GridDaysDOne", f"{g1['n'] * g1['dt'] / 86400:.1f}", "splits.json grid D1")
    add("GridDaysDTwo", f"{g2['n'] * g2['dt'] / 86400:.1f}", "splits.json grid D2")
    add("StepDOne", f"{g1['dt']:.1f}", "splits.json grid D1")
    add("StepDTwo", f"{g2['dt']:.0f}", "splits.json grid D2")
    add("NNodesDOne", integer(d1["machine"] + 1), "hierarchy spec D1")
    og = c1["other_cluster_gains"]
    add("MaseBetterDOneMem", rng(og["D1 mem"]["practical_better"], 0, unit=""), "c1")
    add("MaseBetterDTwoMem", rng(og["D2 mem"]["practical_better"], 0, unit=""), "c1")
    add("ErmBetter", integer(c1["erm_frec"]["better"]), "c1")
    mr = c1["machine_median_rel_pct"]
    add("WlsStructMachineWorse", rng(mr["wls_struct"]), "c1")
    add("TdHistMachineWorse", rng(mr["td_hist"]), "c1")
    add("TdHistDTwoDomain", pct(c1["d2cpu_domain_td_hist_pct"]), "c1")
    add("PooledCoherentLarger", integer(c3["coherent"][0]), "c3")
    add("PooledAllLarger", integer(c3["all_routes"][0]), "c3")
    add("PooledCells", integer(c3["coherent"][1]), "c3")
    add("RuleMBUShareMin", share(c4["rule_share_same_min"]), "c4")
    add("ViolIndOne", rng(c9["sla1_r10"]["median_pct"]), "c9")
    add("ViolIndFiveQNinety", pct(c9["sla5_r10"]["q90_max_pct"]), "c9")
    add("ViolIndHalf", rng(c9["cm_r1"]["median_pct"], 0), "c9")
    m12 = N["c12"]["fdec1_mtd_machines"]
    add("TdWorseMachinesPct", pct(m12["worse_pct"]), "c12")
    add("TdBetterMachinesPct", pct(m12["better_pct"]), "c12")
    add("TdMachineCells", integer(m12["cells"]), "c12")
    mv12 = N["c12"]["machine_viol_pct"]
    for pol, tag in (("m_td", "TD"), ("m_ind", "IND")):
        v = [mv12[f"D1 {k} {pol}"] for k in ("cpu", "disk", "mem")]
        add(f"ViolMach{tag}DOne", rng([min(v), max(v)]), "c12")
    d3 = N["c12"]["fdec3_d1_cpu_cluster"]
    add("RecBetterBUDOneCpuClu", integer(d3["bu"]["better"]), "c12")
    add("RecBetterMinTDOneCpuClu", integer(d3["mint_shrink"]["better"]), "c12")
    sp12 = N["c12"]["d2_selector_policy"]
    add("SelPcrDTwo", integer(sp12.get("pcr", 0)), "c12")
    add("SelStaticDTwo", integer(sp12.get("static", 0)), "c12")

    # --- limitations
    ne, tot = N["limits"]["mint_sample_not_estimable"]
    add("MintSampleNE", integer(ne), "limits")
    add("MintSampleCells", integer(tot), "limits")
    return M


def render(M: list[tuple[str, str, str]] | None = None) -> str:
    M = macros() if M is None else M
    lines = [
        "% generated by `da paper macros` from docs/paper/claims_numbers.json, the data",
        "% configuration and the figure sidecars — do not edit; `da paper check` compares.",
        r"% Every quantitative statement in the manuscript uses one of these macros.",
    ]
    for name, value, src in M:
        lines.append(rf"\newcommand{{\{name}}}{{{value}\xspace}}% {src}")
    return "\n".join(lines) + "\n"


# manuscripts sharing the generator: paper/ (IEEE, Phase 7), paper-closer/ (SCITEPRESS, Phase 8)
# and paper-aina/ (LNCS, Phase 9)
CLOSER_DIR = ROOT / "paper-closer"
# AINA 2027 version (Springer LNCS, Phase 9)
AINA_DIR = ROOT / "paper-aina"
PAPER_DIRS = (PAPER_DIR, CLOSER_DIR, AINA_DIR)


def write() -> list[Path]:
    """Write the same numbers.tex into every manuscript folder."""
    text, done = render(), []
    for d in PAPER_DIRS:
        d.mkdir(parents=True, exist_ok=True)
        (d / "numbers.tex").write_text(text)
        done.append(d / "numbers.tex")
    return done


# ------------------------------------------------------------------------------- source scan

SCAN_EXCLUDE = ("numbers.tex",)
# result-like digit patterns (outside numbers.tex, tables/ and figures/)
PATTERNS: dict[str, str] = {
    "percent": r"\d\s*(?:\\,|~|\\ )?\\%",
    "decimal": r"(?<![\w.])\d+\.\d+(?![\w.])",
    "k of n": r"\b\d+\s+(?:of|out of)\s+\d+\b",
    "ratio k/n": r"\b\d+\s*/\s*\d+\b",
    "times": r"\d\s*(?:\\times|×|x\b)",
    "thousands": r"\d\{,\}\d|\d,\d{3}\b",
}
# explicit allow-list (regex over the matched line), e.g. versions and standards
ALLOW: list[str] = [
    r"IEEE\s*754",
    r"\bv\d+\.\d+\b",  # pre-registration / results tag versions (v1.0 ... v1.3)
    r"results-v\d+\.\d+",
    r"Claude Opus \d+\.\d+",  # name and version of the AI system in the AI-use statements (Phase 9)
]
STRIP = [  # constructs whose arguments are not prose
    r"\\(?:cite|ref|label|eqref|url|includegraphics|input|bibliography|bibliographystyle|"
    r"newcommand|renewcommand|setlength|vspace|hspace|documentclass|usepackage)\*?"
    r"(?:\[[^\]]*\])?\{[^}]*\}",
    r"\\begin\{[^}]*\}(?:\[[^\]]*\])?(?:\{[^}]*\})?",
    r"\\end\{[^}]*\}",
]


def _strip(text: str) -> str:
    out = []
    for line in text.splitlines():
        line = re.sub(r"(?<!\\)%.*$", "", line)  # comments
        for p in STRIP:
            line = re.sub(p, " ", line)
        out.append(line)
    return "\n".join(out)


def scan_sources(paper_dir: Path = PAPER_DIR) -> list[str]:
    """Result-like digit patterns in the manuscript prose. Returns "file:line: pattern: text"."""
    hits = []
    files = [paper_dir / "main.tex", *sorted((paper_dir / "sections").glob("*.tex"))]
    for f in files:
        if not f.exists() or f.name in SCAN_EXCLUDE:
            continue
        for k, line in enumerate(_strip(f.read_text()).splitlines(), 1):
            if any(re.search(a, line) for a in ALLOW):
                line = re.sub("|".join(ALLOW), " ", line)
            for name, pat in PATTERNS.items():
                m = re.search(pat, line)
                if m:
                    hits.append(f"{f.relative_to(paper_dir.parent)}:{k}: {name}: {m.group(0)!r}")
    return hits


def used_macros(paper_dir: Path = PAPER_DIR) -> set[str]:
    files = [paper_dir / "main.tex", *sorted((paper_dir / "sections").glob("*.tex")),
             *sorted((paper_dir / "tables").glob("*.tex"))]  # fmt: skip
    txt = "\n".join(_strip(f.read_text()) for f in files if f.exists())
    return set(re.findall(r"\\([A-Za-z]+)", txt))


def check(out: list[str], paper_dir: Path = PAPER_DIR) -> dict[str, int]:
    """numbers.tex up to date; no result-like digits in the prose; every number macro used in
    the prose is defined (undefined ones also fail the LaTeX build)."""
    M = macros()
    fresh = render(M)
    f = paper_dir / "numbers.tex"
    rel = f.relative_to(ROOT)
    if not f.exists():
        out.append(f"{rel}: missing (run `da paper macros`)")
    elif f.read_text() != fresh:
        out.append(f"{rel}: differs from a fresh `da paper macros` render")
    hits = scan_sources(paper_dir)
    out += [f"result-like digits outside numbers.tex: {h}" for h in hits]
    names = {n for n, _, _ in M}
    unused = sorted(names - used_macros(paper_dir))
    return {"macros": len(M), "unused": len(unused), "digit_hits": len(hits)}


# ---------------------------------------------------------------- manuscript asset copies
DOCS_PAPER = ROOT / "docs" / "paper"
COPIES: list[tuple[str, str]] = [  # (source under docs/paper, target under paper)
    ("figures/fig3_policy_vs_recon_compact.pdf", "figures/fig3_policy_vs_recon_compact.pdf"),
    ("figures/fig4_nonadditivity_compact.pdf", "figures/fig4_nonadditivity_compact.pdf"),
    ("figures/fig5_pcr_frontier_compact.pdf", "figures/fig5_pcr_frontier_compact.pdf"),
    ("tables/t_paper_a.tex", "tables/t_paper_a.tex"),
]
CLOSER_COPIES: list[tuple[str, str]] = [
    *[(f"figures/{n}_scitepress.pdf", f"figures/{n}_scitepress.pdf") for n in (
        "fig1_design", "fig2_accuracy", "fig3_policy_vs_recon", "fig4_nonadditivity",
        "fig5_pcr_frontier", "fig6_selector")],  # Fig. 7 dropped for the 12-page limit
    ("tables/t_paper_a_scitepress.tex", "tables/t_paper_a_scitepress.tex"),
]  # fmt: skip


AINA_COPIES: list[tuple[str, str]] = [
    *[(f"figures/{n}_lncs.pdf", f"figures/{n}_lncs.pdf") for n in (
        "fig3_policy_vs_recon", "fig4_nonadditivity", "fig5_pcr_frontier_compact",
        "fig6_selector_compact")],  # Figs. 1, 2 and 7 dropped for the 12-page LNCS limit
    ("tables/t_paper_a_lncs.tex", "tables/t_paper_a_lncs.tex"),
]  # fmt: skip


def copies_for(paper_dir: Path) -> list[tuple[str, str]]:
    return {CLOSER_DIR: CLOSER_COPIES, AINA_DIR: AINA_COPIES}.get(paper_dir, COPIES)


ASSETS = PAPER_DIR / "ASSETS.md"


def _sha(p: Path) -> str:
    import hashlib

    return hashlib.sha256(p.read_bytes()).hexdigest()


def _assets_md(paper_dir: Path = PAPER_DIR) -> str:
    rows = [
        "# Manuscript assets",
        "",
        f"Copies of generated figures and tables used by `{paper_dir.name}/main.tex`, written by "
        "`da paper macros`. `da paper check` fails if a copy differs from its source.",
        "",
        "| file | source | sha256 |",
        "|---|---|---|",
    ]
    for src, dst in copies_for(paper_dir):
        h = _sha(DOCS_PAPER / src)
        rows.append(f"| `{paper_dir.name}/{dst}` | `docs/paper/{src}` | `{h}` |")
    return "\n".join(rows) + "\n"


def copy_assets(paper_dir: Path = PAPER_DIR) -> list[Path]:
    import shutil

    done = []
    for src, dst in copies_for(paper_dir):
        t = paper_dir / dst
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DOCS_PAPER / src, t)
        done.append(t)
    (paper_dir / "ASSETS.md").write_text(_assets_md(paper_dir))
    return done


def check_assets(out: list[str], paper_dir: Path = PAPER_DIR) -> int:
    pd_, copies = paper_dir.name, copies_for(paper_dir)
    for src, dst in copies:
        s, t = DOCS_PAPER / src, paper_dir / dst
        if not s.exists():
            out.append(f"paper asset source missing: docs/paper/{src}")
        elif not t.exists():
            out.append(f"paper asset copy missing: {pd_}/{dst} (run `da paper macros`)")
        elif _sha(s) != _sha(t):
            out.append(f"paper asset copy differs from its source: {pd_}/{dst}")
    a = paper_dir / "ASSETS.md"
    if all((DOCS_PAPER / s).exists() for s, _ in copies) and (
        not a.exists() or a.read_text() != _assets_md(paper_dir)
    ):
        out.append(f"{pd_}/ASSETS.md: missing or stale (run `da paper macros`)")
    return len(copies)
