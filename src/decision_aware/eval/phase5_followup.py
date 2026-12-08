"""Phase 5 follow-up (housekeeping, descriptive): no new method, no frozen definition changed.

* ``c2_tables``: selector vs comparator 2 (accuracy model, independent + M-IND) per dataset ×
  metric (median over leads, ≥ 75 % scenario rule with the D-043 zero rule, F-SEL counts) and the
  decomposition of the selector's gain over comparator 1 into (c1 − c2) and (c2 − selector).
* ``margin_pass``: one pass over the 751 PCR partitions recomputing the stored-definition margins
  (no new margins): D-044 conditioning flags of the positive-part allocation for the Phase 4
  M-TD margins (route's own forecast) and the PCR margins (S·ŷ_bottom), and the exploratory
  quantile non-additivity diagnostics at parent nodes on PCR's residuals.
* ``stability_tables``: rule-table stability vs the modal route, MCS membership of the per-fold
  selections and stability at policy-family and (method, policy) level.
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.decision import core, pcr
from decision_aware.decision import runner as dr
from decision_aware.eval.phase3 import eval_dir

PRIMARY = core.PRIMARY
COND_TOL = 1e-9  # D-044: relative to max(1, |m_parent|)
Q_NONADD = {0.99: 0, 0.95: 1}  # margin level → index in core.QS
KEYS = ("test", "V1", "V2")  # margin sets: test reservations and the two validation halves


def _out(name: str):
    return eval_dir() / f"phase5_fu_{name}.parquet"


def _ld(name: str) -> pd.DataFrame:
    return pd.read_parquet(eval_dir() / f"phase5_{name}.parquet")


# ------------------------------------------------------------------------------- item 2: c2


def _rule(x: pd.Series, primary: float) -> tuple[float, bool]:
    """≥ 75 % rule with the D-043 zero convention: (share of scenarios with the primary's
    non-zero sign, holds)."""
    zero = lambda v: np.abs(v) <= 1e-12  # noqa: E731
    if zero(primary):
        return 0.0, False
    same = (np.sign(x) == np.sign(primary)) & ~zero(x)
    return float(same.mean()), bool(same.mean() >= 0.75)


def c2_tables() -> dict[str, pd.DataFrame]:
    summ = _ld("selection_summary")
    summ = summ[summ.set == "primary"]
    w = summ.pivot_table(index=["dataset", "metric", "lead", "scenario"], columns="who",
                         values="test").reset_index()  # fmt: skip
    w["x"] = w.selector / w.c2_acc_ind_mind - 1
    med = w.groupby(["dataset", "metric", "scenario"], as_index=False).x.median()
    rows = []
    fs = _ld("fsel")
    fs = fs[(fs.set == "primary") & (fs.reference == "c2_acc_ind_mind")]
    for (ds, m), g in med.groupby(["dataset", "metric"]):
        p = float(g.loc[g.scenario == PRIMARY, "x"].iloc[0])
        share, holds = _rule(g.x.to_numpy(), p)
        f = fs[(fs.dataset == ds) & (fs.metric == m)]
        rows.append({"dataset": ds, "metric": m, "primary_median_pct": 100 * p,
                     "share_same": share, "holds_75": holds,
                     "direction": "none" if abs(p) <= 1e-12 else
                     ("selector cheaper" if p < 0 else "c2 cheaper"),
                     "fsel_cells": len(f),
                     "sel_better": int((f.significant & (f.rel < 0)).sum()),
                     "sel_practically_better": int((f.practical & (f.rel < 0)).sum()),
                     "sel_worse": int((f.significant & (f.rel > 0)).sum()),
                     "sel_practically_worse": int((f.practical & (f.rel > 0)).sum())})  # fmt: skip
    cell = fs[["dataset", "metric", "lead", "rel", "ci_lo", "ci_hi", "p_holm", "significant",
               "practical"]].sort_values(["dataset", "metric", "lead"])  # fmt: skip
    p = w[w.scenario == PRIMARY]
    dec = p[["dataset", "metric", "lead"]].assign(
        c1=p.c1_acc_mint_bu, c2=p.c2_acc_ind_mind, selector=p.selector,
        gain_total_pct=100 * (p.c1_acc_mint_bu - p.selector),
        part_mint_bu_vs_ind_mind_pct=100 * (p.c1_acc_mint_bu - p.c2_acc_ind_mind),
        part_selection_pct=100 * (p.c2_acc_ind_mind - p.selector))  # fmt: skip
    return {"c2_summary": pd.DataFrame(rows), "c2_cells": cell, "c1_decomposition": dec}


# ------------------------------------------------------------------- items 3-4: margin pass


def _cond_rows(m: np.ndarray, h: Any, top: int) -> list[dict[str, Any]]:
    """Per parent × margin level: D-044 conditioning categories of the positive-part rule.
    m: (k, n) margins."""
    out = []
    for p, ch in h.children.items():
        mp = m[:, p]
        mc = m[:, ch]
        tol = COND_TOL * np.maximum(1.0, np.abs(mp))
        s = np.maximum(mc, 0.0).sum(axis=1)
        a_zero = s == 0.0  # every child ≤ 0: fallback branch (well defined unless B)
        a_tiny = (s > 0) & (s < tol)  # positive part is rounding-size: noise-driven shares
        b_near0 = (np.abs(mc) <= tol[:, None]).all(axis=1)  # every child margin ≈ 0
        for qi in range(m.shape[0]):
            if a_zero[qi] or a_tiny[qi] or b_near0[qi]:
                out.append({"parent": int(p), "parent_level": h.level_of[p], "qidx": qi,
                            "sum_pos": float(s[qi]), "m_parent": float(mp[qi]),
                            "a_sum_zero": bool(a_zero[qi]), "a_sum_tiny": bool(a_tiny[qi]),
                            "b_all_near0": bool(b_near0[qi])})  # fmt: skip
    return out


def _nonadd_rows(y_val: np.ndarray, Fc: dict[str, np.ndarray], m: np.ndarray, y_test: np.ndarray,
                 h: Any, cal: np.ndarray) -> list[dict[str, Any]]:  # fmt: skip
    """Per parent × q ∈ {0.95, 0.99}: Σ children's margins / parent margin (residuals of
    S·ŷ_bottom), median pairwise correlation of the children's calibration residuals, and the
    test coverage at the parent of Σ children's own reservations (ŷᶜ_c + m_c)."""
    E = y_val[cal] - Fc["cross"][cal]
    out = []
    for p, ch in h.children.items():
        Ec = E[:, ch]
        sd = Ec.std(axis=0)
        ok = sd > 0
        if ok.sum() >= 2:
            C = np.corrcoef(Ec[:, ok].T)
            corr = float(np.median(C[np.triu_indices_from(C, k=1)]))
        else:
            corr = np.nan
        for q, qi in Q_NONADD.items():
            mp, sc = m[qi, p], m[qi, ch].sum()
            res_sum = (Fc["test"][:, ch] + m[qi, ch][None, :]).sum(axis=1)
            out.append({"parent": int(p), "parent_level": h.level_of[p], "n_children": len(ch),
                        "q": q, "m_parent": float(mp), "sum_children": float(sc),
                        "ratio": float(sc / mp) if mp != 0 else np.nan, "child_corr": corr,
                        "coverage_sum_children": float((y_test[:, p] <= res_sum).mean()),
                        "coverage_parent_own": float(
                            (y_test[:, p] <= Fc["test"][:, p] + mp).mean())})  # fmt: skip
    return out


def _margin_one(a: tuple) -> tuple[pd.DataFrame, pd.DataFrame]:
    import json

    from decision_aware.models.store import partition_dir
    from decision_aware.reconcile.runner import halves, hier_of, recon_dir, to_arrays, train_means

    ds, metric, model, variant, fold, seed = a
    src = partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"
    rdir = recon_dir(ds, metric, model, variant, fold, seed)
    h = hier_of(ds, metric)
    H = dr.max_lead(ds)
    rman = json.loads((rdir / "manifest.json").read_text())
    config = {"train_means": train_means(ds, metric, fold), "middle_level": dr.MIDDLE_LEVEL}
    arr = to_arrays(pd.read_parquet(src), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    top = h.level_of.index(h.levels[0])
    cond, nonadd = [], []
    meta = {"dataset": ds, "metric": metric, "model": model, "variant": variant, "fold": fold,
            "seed": seed}  # fmt: skip
    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        val = base["val"]
        v1, v2, _ = halves(val["origin_idx"], H)
        for method in rman["methods"]:
            if f"{method}__{lead}" in rman["not_estimable"]:
                continue
            F = dr.route_forecasts(method, base, h, rdir, lead, H, config, P, Q)
            Fc = {k: pcr.coherent(v, h.S) for k, v in F.items()}
            bases = {"pcr": Fc} if method == pcr.INCOHERENT else {"p4_m_td": F, "pcr": Fc}
            for bname, FF in bases.items():
                mg = dr.calibrate(val["y"], FF["cross"], FF["in"], v1, v2)
                for key in KEYS:
                    for r in _cond_rows(mg[key], h, top):
                        cond.append({**meta, "lead": lead, "method": method, "basis": bname,
                                     "key": key, **r})  # fmt: skip
                if bname == "pcr":
                    for r in _nonadd_rows(val["y"], Fc, mg["test"], base["test"]["y"], h,
                                          v1 | v2):  # fmt: skip
                        nonadd.append({**meta, "lead": lead, "method": method, **r})
    return pd.DataFrame(cond), pd.DataFrame(nonadd)


def margin_pass(workers: int = 4) -> dict[str, pd.DataFrame]:
    from decision_aware.decision.pcr_bench import jobs

    inv = jobs().sort_values("dataset")
    args = [(r.dataset, r.metric, r.model, r.variant, int(r.fold), int(r.seed))
            for _, r in inv.iterrows()]  # fmt: skip
    cond, nonadd = [], []
    with ProcessPoolExecutor(workers) as ex:
        for c, n in ex.map(_margin_one, args):
            cond.append(c)
            nonadd.append(n)
    out = {"conditioning": pd.concat(cond, ignore_index=True),
           "nonadd": pd.concat(nonadd, ignore_index=True),
           "margin_pass_n": pd.DataFrame({"partitions": [len(args)]})}  # fmt: skip
    for k, v in out.items():
        v.to_parquet(_out(k))
    return out


def conditioning_summary(cond: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Counts of partition × lead × route × parent (any margin level) per category; the
    ill-conditioned set is A-tiny or B (A with Σ = 0 and some child clearly negative is the
    well-defined fallback branch); exceptions outside the two known D-042 partitions listed."""
    k = ["dataset", "metric", "model", "variant", "fold", "seed", "lead", "method", "basis",
         "parent"]  # fmt: skip
    c = cond.copy()
    c["ill"] = c.a_sum_tiny | c.b_all_near0
    c["literal"] = c.a_sum_zero | c.a_sum_tiny | c.b_all_near0
    g = c.groupby(k, as_index=False).agg(literal=("literal", "any"), ill=("ill", "any"),
                                         a_zero=("a_sum_zero", "any"),
                                         a_tiny=("a_sum_tiny", "any"),
                                         b_near0=("b_all_near0", "any"))  # fmt: skip
    pk = list(zip(g.dataset, g.metric, g.model, g.variant, g.fold, g.seed, strict=True))
    g["known_d042"] = [x in pcr.D042_DISCONTINUITY for x in pk]
    by = g.groupby(["basis", "dataset", "metric", "model", "method"], as_index=False)[
        ["literal", "a_zero", "a_tiny", "b_near0", "ill"]].sum()  # fmt: skip
    ill = g[g.ill]
    lst = ill.groupby(["basis", "dataset", "metric", "model", "variant", "fold", "seed",
                       "known_d042"], as_index=False).agg(
        cases=("ill", "size"), methods=("method", lambda s: ", ".join(sorted(set(s)))),
        leads=("lead", lambda s: ", ".join(map(str, sorted(set(s))))))  # fmt: skip
    return {"cond_by_route": by[by.literal > 0], "cond_ill_partitions": lst}


def nonadd_summary(na: pd.DataFrame) -> pd.DataFrame:
    k = ["dataset", "metric", "parent_level", "lead", "q"]
    g = na.groupby(k)
    out = g.agg(n=("ratio", "size"), ratio_median=("ratio", "median"),
                ratio_q25=("ratio", lambda s: s.quantile(0.25)),
                ratio_q75=("ratio", lambda s: s.quantile(0.75)),
                child_corr_median=("child_corr", "median"),
                coverage_sum_children=("coverage_sum_children", "mean"),
                coverage_parent_own=("coverage_parent_own", "mean")).reset_index()  # fmt: skip
    return out


def nonadd_figure(na: pd.DataFrame, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    k = ["dataset", "metric", "parent_level", "lead", "q", "model", "method"]
    g = na.groupby(k, as_index=False).agg(ratio=("ratio", "median"),
                                          corr=("child_corr", "median"))  # fmt: skip
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    colors = {"alibaba2018": "tab:orange", "timetrack": "tab:blue"}
    LABEL = {"alibaba2018": "D2 (alibaba2018)", "timetrack": "D1 (timetrack)"}
    for ax, q in zip(axes, (0.95, 0.99), strict=True):
        for ds, c in colors.items():
            s = g[(g.q == q) & (g.dataset == ds)]
            ax.scatter(s["corr"], s.ratio, s=6, alpha=0.4, color=c,
                       label=LABEL[ds])  # fmt: skip
        ax.axhline(1.0, color="k", lw=0.6, ls=":")
        ax.set_yscale("symlog", linthresh=1)
        ax.set_title(f"q = {q}")
        ax.set_xlabel("median pairwise correlation of child residuals")
    axes[0].set_ylabel("Σ child margins / parent margin")
    axes[0].legend(fontsize=7)
    fig.suptitle("Exploratory: quantile non-additivity at parents (residuals of S·ŷ_bottom; "
                 "median over folds and seeds per model × method × parent level × lead)",
                 fontsize=8)  # fmt: skip
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


# --------------------------------------------------------------------- item 5: stability

FAMILY = {"m_ind": "M-IND", "m_bu": "M-BU", "m_td": "M-TD", "pcr": "PCR", "static": "static"}


def _modal(xs: list[str]) -> str:
    c = Counter(xs)
    top = max(c.values())
    return sorted(x for x, n in c.items() if n == top)[0]  # ties → lexical


def stability_tables() -> dict[str, pd.DataFrame]:
    sel = _ld("selection")
    sel = sel[(sel.set == "primary") & (sel.who == "selector") & (sel.scenario == PRIMARY)]
    cand = _ld("candidates")
    cand = cand[cand.scenario == PRIMARY]
    cand = cand.assign(route=cand.model + "|" + cand.method + "|" + cand.policy)
    ci = cand.set_index(["dataset", "metric", "lead", "fold", "route"])[["val", "test"]]
    mcs = _ld("mcs")
    mcs = mcs.assign(route=mcs.model + "|" + mcs.method + "|" + mcs.policy)
    rows, per = [], []
    for (ds, m, lead), g in sel.groupby(["dataset", "metric", "lead"]):
        g = g.assign(route=g.model + "|" + g.method + "|" + g.policy,
                     mp=g.method + "|" + g.policy, fam=g.policy.map(FAMILY))  # fmt: skip
        modal = _modal(list(g.route))
        mm = mcs[(mcs.dataset == ds) & (mcs.metric == m) & (mcs.lead == lead)]
        levels = mm["level"].nunique()
        inmcs = mm[mm.in_mcs].groupby("route")["level"].nunique()
        for _, r in g.iterrows():
            try:
                mv, mt = ci.loc[(ds, m, lead, r.fold, modal)]
            except KeyError:
                mv = mt = np.nan
            per.append({"dataset": ds, "metric": m, "lead": lead, "fold": r.fold,
                        "route": r.route, "modal": modal, "is_modal": r.route == modal,
                        "test_gap": r.test - mt, "test_gap_rel_pct": 100 * (r.test / mt - 1),
                        "val_gap_rel_pct": 100 * (r.val / mv - 1),
                        "mcs_levels": int(inmcs.get(r.route, 0)), "levels": levels})  # fmt: skip
        p = pd.DataFrame(per[-len(g) :])
        nm = p[~p.is_modal]
        rows.append({"dataset": ds, "metric": m, "lead": lead, "folds": len(g),
                     "distinct_routes": g.route.nunique(),
                     "share_modal_route": float((g.route == modal).mean()),
                     "share_modal_method_policy": float((g.mp == _modal(list(g.mp))).mean()),
                     "share_modal_family": float((g.fam == _modal(list(g.fam))).mean()),
                     "modal_family": _modal(list(g.fam)),
                     "nonmodal_test_gap_median": float(nm.test_gap.median())
                     if len(nm) else 0.0,
                     "nonmodal_test_gap_rel_pct_median": float(nm.test_gap_rel_pct.median())
                     if len(nm) else 0.0,
                     "nonmodal_val_gap_rel_pct_median": float(nm.val_gap_rel_pct.median())
                     if len(nm) else 0.0,
                     "share_all_levels_in_mcs": float((p.mcs_levels == p.levels).mean()),
                     "share_any_level_in_mcs": float((p.mcs_levels > 0).mean())})  # fmt: skip
    return {"stability_cells": pd.DataFrame(rows), "stability_folds": pd.DataFrame(per)}


def run(margins: bool = True, workers: int = 4) -> dict[str, pd.DataFrame]:
    outs = {**c2_tables(), **stability_tables()}
    if margins:
        mp = margin_pass(workers)
    else:
        mp = {k: pd.read_parquet(_out(k)) for k in ("conditioning", "nonadd")}
    outs.update(conditioning_summary(mp["conditioning"]))
    outs["nonadd_summary"] = nonadd_summary(mp["nonadd"])
    for k, v in outs.items():
        v.to_parquet(_out(k))
    from decision_aware.settings import DOCS_FIGURES

    nonadd_figure(mp["nonadd"], DOCS_FIGURES / "phase5_nonadditivity.png")
    return outs
