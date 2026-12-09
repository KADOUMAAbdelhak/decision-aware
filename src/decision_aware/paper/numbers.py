"""Every number the claims ledger quotes, computed from the stored evaluation outputs with the
same definitions as the phase reports (Phase 3 T-tables via their helpers; Phase 4 / 5 from the
stored parquet with the table generators' definitions). Returns plain floats / ints / strings so
the result can be written to JSON and re-checked exactly."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import scipy.stats as st

from decision_aware.decision.core import PRIMARY
from decision_aware.paper.inputs import load

ZERO = 1e-12
DS = {"timetrack": "D1", "alibaba2018": "D2"}
PARENTS = {("alibaba2018", "cluster"), ("alibaba2018", "domain"), ("timetrack", "cluster")}


def _f(x: Any) -> float:
    return float(x)


def _rng(s: pd.Series) -> list[float]:
    return [_f(s.min()), _f(s.max())]


def _rule_counts(ds: pd.DataFrame, col_primary: str = "primary_rel") -> dict[str, int]:
    """≥ 75 % outcome counts with the D-043 / D-047 zero rule."""
    z = ds[col_primary].abs() <= ZERO
    return {"cells": len(ds), "zero": int(z.sum()), "with_direction": int((~z).sum()),
            "holds": int((ds.holds_75 & ~z).sum())}  # fmt: skip


# ------------------------------------------------------------------------- claim 1: RQ-A


def c1() -> dict[str, Any]:
    from decision_aware.eval.phase3_tables import bu_share_table, frec_counts, method_summary

    rel, dm = load("phase3_rel"), load("phase3_dm")
    ms = method_summary(rel, dm)
    key = ["dataset", "metric", "level"]
    ms = ms.set_index(key)
    d1c = ms.loc[("timetrack", "cpu", "cluster")]
    proj = ["bu", "ols", "wls_struct", "wls_var", "mint_shrink", "mint_sample", "nn_ols",
            "nn_wls_var", "nn_mint_shrink"]  # fmt: skip
    d2 = ms.loc["alibaba2018"].loc["cpu"]
    d2par = d2.loc[["cluster", "domain"], [c for c in proj if c != "mint_sample"]]
    d2mach = d2.loc[["machine"], ["bu", "wls_var", "mint_shrink", "nn_mint_shrink"]]
    mach = ms.xs("machine", level="level")
    fc = frec_counts(dm).set_index(key)
    b5 = {m: int(fc.loc[("timetrack", "cpu", "cluster"), m].split(" / ")[0])
          for m in ("bu", "mint_shrink", "wls_var", "nn_mint_shrink")}  # fmt: skip
    cells = int(fc.loc[("timetrack", "cpu", "cluster"), "cells"])
    bs = bu_share_table(load("phase3_bu_share")).set_index(key)
    coh = load("phase3_coherence")
    c = coh[(coh.set == "primary") & (coh.split == "test") & (coh.method == "independent")]
    base = c.groupby(["dataset", "metric", "model"]).coh_rel.median() * 100
    d1cpu_inc = base.loc[("timetrack", "cpu")]
    d1cpu_inc = d1cpu_inc[d1cpu_inc > 0]  # persistence: coherent by construction (0)
    other = base[[k[:2] != ("timetrack", "cpu") for k in base.index]]
    d = dm[(dm.set == "primary") & (dm.family == "F-REC") & (dm.method == "erm")]
    return {
        "d1cpu_cluster_incoherence_pct": _rng(d1cpu_inc),
        "other_cells_incoherence_max_pct": _f(other.max()),
        "d1cpu_cluster_median_rel_pct": {m: _f(d1c[m]) for m in
                                         ("bu", "mint_shrink", "wls_var", "nn_mint_shrink")},
        "d1cpu_cluster_practical_better": b5, "d1cpu_cluster_cells": cells,
        "other_cluster_gains": {
            f"{DS[ds]} {met}": {
                "median_rel_pct": _rng(ms.loc[(ds, met, "cluster"), list(b5)]),
                "practical_better": _rng(pd.Series([int(fc.loc[(ds, met, "cluster"), m]
                                                        .split(" / ")[0]) for m in b5])),
                "cells": int(fc.loc[(ds, met, "cluster"), "cells"])}
            for ds, met in (("timetrack", "mem"), ("alibaba2018", "mem"))},
        "machine_practical_better_any": int(sum(
            int(fc.loc[k, m].split(" / ")[0]) for k in fc.index if k[2] == "machine"
            for m in b5)),
        "d2cpu_parents_max_abs_median_rel_pct": _f(d2par.abs().max().max()),
        "d2cpu_machine_bu_wls_mint_max_abs_pct": _f(d2mach.abs().max().max()),
        "d2cpu_domain_td_hist_pct": _f(d2.loc["domain", "td_hist"]),
        "d2cpu_parents_mint_sample_pct": _rng(d2.loc[["cluster", "domain"], "mint_sample"]),
        "machine_median_rel_pct": {m: _rng(mach[m]) for m in
                                   ("ols", "wls_struct", "td_hist", "td_fcst", "erm")},
        "bu_share_d1cpu_cluster": _f(bs.loc[("timetrack", "cpu", "cluster"), "median_bu_share"]),
        "bu_share_d1mem_cluster": _f(bs.loc[("timetrack", "mem", "cluster"), "median_bu_share"]),
        "bu_share_d2_parents": _rng(bs.reset_index().query(
            "dataset == 'alibaba2018' and level != 'machine'").median_bu_share),
        "erm_frec": {"cells": len(d), "better": int((d.significant & (d.rel < 0)).sum()),
                     "worse": int((d.significant & (d.rel > 0)).sum())},
    }  # fmt: skip


# --------------------------------------------------------------- claim 2: base model first


def c2() -> dict[str, Any]:
    m = load("phase3_mcs")
    m = m[m.set == "primary"]
    rows = []
    for k, g in m.groupby(["dataset", "metric", "level", "lead"]):
        i = g[g.in_mcs]
        rows.append({"dataset": k[0], "ms": i.model.nunique() / g.model.nunique(),
                     "me": i.method.nunique() / g.method.nunique(),
                     "models_in": i.model.nunique()})  # fmt: skip
    r = pd.DataFrame(rows)
    out = {"cells": len(r), "cells_model_share_below_method_share": int((r.ms < r.me).sum())}
    for ds, g in r.groupby("dataset"):
        out[DS[ds]] = {"median_model_share": _f(g.ms.median()),
                       "median_method_share": _f(g.me.median()),
                       "models_in_range": [int(g.models_in.min()),
                                           int(g.models_in.max())]}  # fmt: skip
    return out


# ------------------------------------------------ claim 3: margin policy vs reconciliation


def c3() -> dict[str, Any]:
    c = load("phase4_check2_c41")
    c = c[c.level != "machine"]
    out = {"all_routes": [int(c.policy_larger_all.sum()), len(c)],
           "coherent": [int(c.policy_larger_coherent.sum()), len(c)]}  # fmt: skip
    for ds, g in c.groupby("dataset"):
        out[DS[ds]] = {"coherent_policy_larger": int(g.policy_larger_coherent.sum()),
                       "all_policy_larger": int(g.policy_larger_all.sum()), "cells": len(g),
                       "policy_coherent_pct": _rng(g.policy_coherent),
                       "recon_pct": _rng(g.recon)}  # fmt: skip
    return out


# ------------------------------------------------------- claim 4: M-BU parent over-coverage


def c4() -> dict[str, Any]:
    ds = load("phase4_direction_summary")
    x = ds[(ds.claim == "M-BU vs M-IND") & (ds.level != "machine")]
    rt = load("phase4_route_table", ["set", "dataset", "metric", "model", "policy", "split",
                                     "level", "lead", "scenario", "viol"])  # fmt: skip
    r = rt[(rt.set == "primary") & (rt.split == "test") & (rt.scenario == PRIMARY)
           & (rt.policy == "m_bu") & (rt.model != "static") & (rt.dataset == "alibaba2018")
           & (rt.level != "machine")]  # fmt: skip
    v = r.groupby(["metric", "level", "lead"]).viol.median() * 100
    na = load("phase5_fu_nonadd_summary")
    dom = na[(na.dataset == "alibaba2018") & (na.parent_level == "domain") & (na.q == 0.95)]
    dm = load("phase4_dm")
    f = dm[(dm.set == "primary") & (dm.family == "F-DEC1") & (dm.policy == "m_bu")]
    return {
        "rule_parent_cells": _rule_counts(x),
        "rule_share_same_min": _f(x.share_same.min()),
        "primary_rel_parents_pct": _rng(x.primary_rel * 100),
        "d2_parent_viol_mbu_pct": _rng(v),
        "fdec1_mbu": {"cells": len(f), "worse_pct": _f(100 * (f.significant & (f.rel > 0)).mean()),
                      "better_pct": _f(100 * (f.significant & (f.rel < 0)).mean())},
        "nonadd_d2_domain_ratio_q95": _rng(dom.ratio_median),
        "nonadd_d2_domain_cov_sum_q95": _rng(dom.coverage_sum_children),
        "nonadd_d2_domain_cov_own_q95": _rng(dom.coverage_parent_own),
        "nonadd_d2_domain_corr": _rng(dom.child_corr_median),
    }  # fmt: skip


# ----------------------------------------------- claim 5: coherence–calibration trade-off


def _dir5() -> pd.DataFrame:
    return load("phase5_direction_summary")


def c5() -> dict[str, Any]:
    s = _dir5()
    out: dict[str, Any] = {}
    for claim, key in (("H1 CE(PCR) − CE(M-BU)", "h1_bu"), ("H1 CE(PCR) − CE(M-TD)", "h1_td"),
                       ("H2 PCR vs M-BU", "h2_bu"), ("H2 PCR vs M-TD", "h2_td"),
                       ("H2 PCR vs M-IND", "h2_ind"),
                       ("H4 selector vs selector without PCR (c5)", "h4")):  # fmt: skip
        g = s[s.claim == claim]
        # the registered direction: H1 "PCR CE below" (< 0), H2 "PCR cheaper" (< 0), H4 (< 0)
        z = g.primary.abs() <= ZERO
        out[key] = {"cells": len(g), "zero": int(z.sum()),
                    "primary_registered_direction": int(((g.primary < 0) & ~z).sum()),
                    "holds_registered": int((g.holds_75 & (g.primary < 0) & ~z).sum()),
                    "holds_opposite": int((g.holds_75 & (g.primary > 0) & ~z).sum()),
                    "primary": {f"{DS[r.dataset]} {r.metric}": _f(r.primary)
                                for r in g.itertuples()}}  # fmt: skip
    pc = load("phase5_pcr_contrasts")
    p = pc[pc.scenario == PRIMARY].groupby(["dataset", "metric"]).pcr_vs_m_bu.median() * 100
    out["h2_bu_primary_pct"] = _rng(p)
    lv = load("phase5_route_level")
    t = lv[(lv.split == "test") & (lv.scenario == PRIMARY) & lv.policy.isin(["pcr", "m_td"])
           & (lv.level == "machine")]  # fmt: skip
    w = t.groupby(["dataset", "metric", "policy"]).viol.median() * 100
    out["machine_viol_pct"] = {f"{DS[k[0]]} {k[1]} {k[2]}": _f(v) for k, v in w.items()}
    lam = load("phase5_lambda")  # T6 second table: by dataset × rule × r, primary set
    lam = lam[(lam.set == "primary") & (lam.rule == "sla") & (lam.r <= 10)]
    z = lam.groupby(["dataset", "r"]).lam_test.agg(lambda v: (v == 0).mean())
    o = lam.groupby(["dataset", "r"]).lam_test.agg(lambda v: (v == 1).mean())
    out["lambda0_share_sla_r_le10"] = _rng(z)
    out["lambda1_share_sla_r_le10"] = {DS[ds]: _rng(g) for ds, g in o.groupby(level=0)}
    return out


# ------------------------------------------- claim 6: decision- vs accuracy-aware selection


def c6() -> dict[str, Any]:
    s = _dir5()
    h3 = s[s.claim == "H3 selector vs accuracy-aware (c1)"]
    c2s = load("phase5_fu_c2_summary")
    dec = load("phase5_fu_c1_decomposition")
    g = dec.groupby(["dataset", "metric"])[["gain_total_pct", "part_mint_bu_vs_ind_mind_pct",
                                            "part_selection_pct"]].median()  # fmt: skip
    ag = load("phase4_agreement")
    a = ag[(ag.set == "primary") & (ag.scenario == PRIMARY) & (ag.dataset == "timetrack")
           & (ag.level == "cluster")]  # fmt: skip
    tau = a.groupby(["metric", "policy"]).tau.median().unstack()
    pooled = a.groupby("metric").tau.median()
    return {
        "h3": {**_rule_counts(h3.rename(columns={"primary": "primary_rel"})),
               "primary_pct": _rng(h3.primary * 100)},
        "c2": {f"{DS[r.dataset]} {r.metric}": {"pct": _f(r.primary_median_pct),
                                               "share_same": _f(r.share_same),
                                               "holds": bool(r.holds_75)}
               for r in c2s.itertuples()},
        "decomposition_median_over_leads": {
            f"{DS[k[0]]} {k[1]}": {c: _f(v) for c, v in row.items()} for k, row in g.iterrows()},
        "d1_cluster_tau_median_pooled": {m: _f(v) for m, v in pooled.items()},
        "d1_cluster_tau_ind_td_range": _rng(tau[["m_ind", "m_td"]].stack()),
        "d1_cluster_tau_bu_range": _rng(tau["m_bu"]),
        "d1_cluster_tau_median_by_policy": {m: {p: _f(v) for p, v in row.items()}
                                            for m, row in tau.iterrows()},
    }  # fmt: skip


# ----------------------------------------------------- claim 7: accuracy–decision disagreement


def c7() -> dict[str, Any]:
    a = load("phase4_agreement")
    a = a[a.set == "primary"]
    cell = ["dataset", "metric", "level"]
    p = a[a.scenario == PRIMARY]
    d0 = p.groupby(cell).apply(lambda g: g.drop_duplicates("lead").differ.mean(),
                               include_groups=False)  # fmt: skip
    d1 = a.groupby(cell).apply(lambda g: g.drop_duplicates(["lead", "scenario"]).differ.mean(),
                               include_groups=False)  # fmt: skip
    return {
        "share_best_differs_primary_pct": _rng(d0 * 100),
        "share_best_differs_all_scen_pct": _rng(d1 * 100),
        "cells": len(d0),
    }


# ----------------------------------------------------- claim 8: dynamic vs static (RQ3)


def c8() -> dict[str, Any]:
    s = _dir5()
    h5 = s[s.claim == "H5 selector vs best static (c4)"]
    dm = load("phase4_dm")
    f = dm[(dm.set == "primary") & (dm.family == "F-DEC2")]
    fd = {}
    for pol, g in f.groupby("policy"):
        fd[pol] = {"cells": len(g),
                   "better_pct": _f(100 * (g.significant & (g.rel < 0)).mean()),
                   "practical_pct": _f(100 * (g.significant & g.practical & (g.rel < 0)).mean()),
                   "worse_pct": _f(100 * (g.significant & (g.rel > 0)).mean()),
                   "median_rel_pct": _f(100 * g.rel.median())}  # fmt: skip
    sel = load("phase5_selection")
    sel = sel[(sel.set == "primary") & (sel.who == "selector")]
    stat = (
        sel.assign(st=sel.policy == "static").groupby(["dataset", "metric", "scenario"]).st.mean()
    )
    d1cpu_sla1 = stat.loc[("timetrack", "cpu")][lambda x: x.index.str.startswith("sla1")]
    return {
        "h5": {**_rule_counts(h5.rename(columns={"primary": "primary_rel"})),
               "failing": [f"{DS[r.dataset]} {r.metric}" for r in h5.itertuples()
                           if not r.holds_75],
               "share_same_failing": [_f(r.share_same) for r in h5.itertuples() if not r.holds_75],
               "primary_pct": _rng(h5.primary * 100)},
        "fdec2": fd,
        "d1cpu_sla1_static_share": _rng(d1cpu_sla1),
    }  # fmt: skip


# --------------------------------------------------------- claim 9: calibration under shift


def c9() -> dict[str, Any]:
    rt = load("phase4_route_table", ["set", "dataset", "metric", "model", "policy", "split",
                                     "level", "lead", "scenario", "viol", "target"])  # fmt: skip
    x = rt[(rt.set == "primary") & (rt.split == "test") & (rt.model != "static")
           & (rt.policy == "m_ind")]  # fmt: skip
    g = x.groupby(["dataset", "metric", "level", "lead", "scenario"]).agg(
        target=("target", "first"), med=("viol", "median"),
        q90=("viol", lambda v: v.quantile(0.9)))  # fmt: skip
    out = {}
    for sc in ("sla5_r10", "sla1_r10", "cm_r1"):
        gg = g.xs(sc, level="scenario")
        out[sc] = {"target_pct": _f(gg.target.iloc[0] * 100), "median_pct": _rng(gg.med * 100),
                   "q90_max_pct": _f(gg.q90.max() * 100)}  # fmt: skip
    f = load("phase4_fold_table", ["set", "split", "dataset", "metric", "level", "fold",
                                   "policy", "model", "viol"])  # fmt: skip
    f = f[(f.set == "primary") & (f.split == "test") & (f.dataset == "timetrack")
          & (f.policy == "m_ind") & (f.model != "static")]  # fmt: skip
    fm = f.groupby(["metric", "level", "fold"]).viol.median() * 100
    out["d1_fold5_viol_pct"] = _rng(fm.xs(5, level="fold"))
    out["d1_other_folds_viol_pct"] = _rng(fm.drop(index=5, level="fold"))
    return out


# ------------------------------------------------------------------ claim 10: rule stability


def c10() -> dict[str, Any]:
    c = load("phase5_fu_stability_cells")
    s = load("phase5_fu_stability_folds")
    nm = s[~s.is_modal]
    return {
        "share_modal_route": _f(c.share_modal_route.mean()),
        "share_modal_method_policy": _f(c.share_modal_method_policy.mean()),
        "share_modal_family": _f(c.share_modal_family.mean()),
        "nonmodal": len(nm), "selections": len(s),
        "nonmodal_test_within5_pct": _f(100 * (nm.test_gap_rel_pct.abs() < 5).mean()),
        "nonmodal_val_beyond2_pct": _f(100 * (nm.val_gap_rel_pct.abs() >= 2).mean()),
        "nonmodal_in_mcs_any_pct": _f(100 * (nm.mcs_levels > 0).mean()),
    }  # fmt: skip


# ------------------------------------------- claim 11: incoherence predicts gain (exploratory)


def c11() -> dict[str, Any]:
    ig = load("phase4_incoherence_gain")
    ig = ig[ig.level != "machine"]
    out = {}
    for scope, g in [("all", ig), *[(DS[k], v) for k, v in ig.groupby("dataset")]]:
        for me in ("bu", "mint_shrink"):
            gg = g[[me, "coh_rel"]].dropna()
            rho, p = st.spearmanr(gg.coh_rel, gg[me])
            out[f"{scope} {me}"] = {"rho": _f(rho), "p": _f(p), "cells": len(gg)}
    return out


# ------------------------------------------------------------------------- limitations


# ------------------------------------- claim 12: price of incoherence vs price of coherence


def c12() -> dict[str, Any]:
    """Descriptive (Phase 7 revision, D-051): reservation conflict under M-IND (PHASE4_TABLES T5),
    M-TD vs M-IND (F-DEC1, T2), machine-level violation rates and the D2 selector's policies."""
    pa = load("phase4_parents", ["dataset", "metric", "method", "split", "level", "qidx",
                                 "conf_rel"])  # fmt: skip
    pa = pa[(pa.split == "test") & (pa.qidx == 1)]  # qidx 1 = SLA τ = 5 % (T5)
    cf = pa.groupby(["dataset", "metric", "level", "method"]).conf_rel.median() * 100
    rec = ("bu", "mint_shrink", "wls_var")
    conflict = {}
    for (ds, met, lv), g in cf.groupby(level=[0, 1, 2]):
        g = g.droplevel([0, 1, 2])
        conflict[f"{DS[ds]} {met} {lv}"] = {"independent": _f(g["independent"]),
                                            "reconciled": _rng(g[list(rec)])}  # fmt: skip
    dm = load("phase4_dm")
    f = dm[(dm.set == "primary") & (dm.family == "F-DEC1") & (dm.policy == "m_td")]
    med = f.groupby(["dataset", "metric", "level"]).rel.median() * 100
    par = med[med.index.get_level_values("level") != "machine"]
    mac = med[med.index.get_level_values("level") == "machine"]

    def cnt(g: pd.DataFrame) -> dict[str, Any]:
        return {"cells": len(g), "worse_pct": _f(100 * (g.significant & (g.rel > 0)).mean()),
                "better_pct": _f(100 * (g.significant & (g.rel < 0)).mean())}  # fmt: skip

    rt = load("phase4_route_table", ["set", "dataset", "metric", "model", "policy", "split",
                                     "level", "lead", "scenario", "viol"])  # fmt: skip
    r = rt[(rt.set == "primary") & (rt.split == "test") & (rt.scenario == PRIMARY)
           & (rt.model != "static") & (rt.level == "machine")
           & rt.policy.isin(["m_ind", "m_td"])]  # fmt: skip
    v = r.groupby(["dataset", "metric", "policy"]).viol.median() * 100
    se = load("phase5_selection", ["set", "dataset", "scenario", "who", "policy"])
    se = se[(se.set == "primary") & (se.scenario == PRIMARY) & (se.who == "selector")
            & (se.dataset == "alibaba2018")]  # fmt: skip
    f3 = dm[(dm.set == "primary") & (dm.family == "F-DEC3") & (dm.dataset == "timetrack")
            & (dm.metric == "cpu") & (dm.level == "cluster")]  # fmt: skip
    fdec3 = {m: {"median_rel_pct": _f(g.rel.median() * 100), "cells": len(g),
                 "worse": int((g.significant & (g.rel > 0)).sum()),
                 "better": int((g.significant & (g.rel < 0)).sum())}
             for m, g in f3.groupby("method")}  # fmt: skip
    return {
        "fdec3_d1_cpu_cluster": fdec3,
        "conflict_mind_pct": conflict,
        "mtd_vs_mind_parents_median_pct": _rng(par),
        "mtd_vs_mind_machines_median_pct": _rng(mac),
        "fdec1_mtd_parents": cnt(f[f.level != "machine"]),
        "fdec1_mtd_machines": cnt(f[f.level == "machine"]),
        "machine_viol_pct": {f"{DS[k[0]]} {k[1]} {k[2]}": _f(x) for k, x in v.items()},
        "d2_selector_policy": {"selections": len(se),
                               **{k: int(x) for k, x in se.policy.value_counts().items()}},
    }  # fmt: skip


def limits() -> dict[str, Any]:
    """T18 counts from the stored inventory: one partition × lead cell per run and lead (both
    datasets have 4 leads); numerator = Σ n_not_estimable."""
    inv = load("phase3_inventory")
    return {"mint_sample_not_estimable": [int(inv.n_not_estimable.sum()), 4 * len(inv)]}


def compute() -> dict[str, Any]:
    return {"c1": c1(), "c2": c2(), "c3": c3(), "c4": c4(), "c5": c5(), "c6": c6(),
            "c7": c7(), "c8": c8(), "c9": c9(), "c10": c10(), "c11": c11(), "c12": c12(),
            "limits": limits()}  # fmt: skip


def _clean(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_clean(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    return x


def numbers() -> dict[str, Any]:
    return _clean(compute())
