"""Phase 5 evaluation (RQ-C and the PCR claims; prereg v1.3 F3–F9).

Inputs: the Phase 4 decision store (via ``select.build.p4_levels``), the PCR store (via
``select.build.pcr_levels`` and the per-partition ``lambda`` / ``origin`` tables) and the Phase 3
per-fold MASE table. Outputs ``phase5_*.parquet`` in the evaluation directory and figures.

* Selection (F4): per-fold selector, comparators 1–5, oracle, regret; rule tables; stability;
  primary set × all scenarios, v1.0 set × primary scenario.
* Statistics (F5): F-PCR and F-SEL (DM-HLN + Holm + moving-block bootstrap CIs) and the MCS
  (10 %) over all candidates including PCR(λ*), primary scenario.
* Directions (F7): H1–H5 per scenario, ≥ 75 % rule.
* Analyses C3.1–C3.8 and figures.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, NullFormatter

from decision_aware.decision import core, pcr
from decision_aware.decision.runner import max_lead
from decision_aware.eval.phase3 import PRACTICAL, block_bootstrap_rel, eval_dir
from decision_aware.eval.stats import block_length, dm_hln, holm
from decision_aware.select import build
from decision_aware.select import core as sc
from decision_aware.settings import DOCS_FIGURES, data_paths

PRIMARY = core.PRIMARY
POL4 = ("m_ind", "m_bu", "m_td", "pcr")
REACTIVE = "persistence|independent|m_ind"
DS = ("timetrack", "alibaba2018")
TRANSFER = [("timetrack", "cpu", "alibaba2018", "cpu"), ("alibaba2018", "cpu", "timetrack", "cpu"),
            ("timetrack", "mem", "alibaba2018", "mem"), ("alibaba2018", "mem", "timetrack", "mem"),
            ("timetrack", "disk", "alibaba2018", "cpu"),
            ("timetrack", "disk", "alibaba2018", "mem")]  # fmt: skip
FSEL = ("c1_acc_mint_bu", "c2_acc_ind_mind", "c3_acc_bu_mbu", "c4_best_static", "c5_no_pcr")
SCEN_R = {s.sid: (s.rule, s.r) for s in core.scenarios()}


def _out(name: str) -> Path:
    return eval_dir() / f"phase5_{name}.parquet"


# --------------------------------------------------------------------------------- levels


def levels(rebuild: bool = False) -> pd.DataFrame:
    """Seed-averaged per-fold level table: Phase 4 policies, static profiles and PCR."""
    p4 = build.p4_levels() if rebuild or not _out("p4_levels").exists() else pd.read_parquet(
        _out("p4_levels"))  # fmt: skip
    pc = build.pcr_levels() if rebuild or not _out("pcr_levels").exists() else pd.read_parquet(
        _out("pcr_levels"))  # fmt: skip
    lv = pd.concat([p4.astype({c: str for c in p4.select_dtypes("category")}),
                    pc.astype({c: str for c in pc.select_dtypes("category")})],
                   ignore_index=True)  # fmt: skip
    for c in ("set", "dataset", "metric", "model", "method", "policy", "split", "level",
              "scenario"):  # fmt: skip
        lv[c] = lv[c].astype("category")
    return lv


def route_level(lv: pd.DataFrame, sset: str = "primary") -> pd.DataFrame:
    """Fold mean per route × level (seed means already taken), test and validation."""
    d = lv[lv.set == sset]
    k = ["dataset", "metric", "model", "method", "policy", "split", "level", "lead", "scenario"]
    t = d.groupby(k, as_index=False, observed=True)[["cost_norm", "viol", "over_rel",
                                                      "target"]].mean()  # fmt: skip
    for c in ("dataset", "metric", "model", "method", "policy", "split", "level", "scenario"):
        t[c] = t[c].astype(str)
    return t


def route_eq(rl: pd.DataFrame) -> pd.DataFrame:
    """Level-equal cost, violation, over-provisioning and calibration error (F6) per route."""
    k = ["dataset", "metric", "model", "method", "policy", "split", "lead", "scenario"]
    d = rl.assign(ae=(rl.viol - rl.target).abs())
    return d.groupby(k, as_index=False).agg(
        cost=("cost_norm", "mean"),
        viol=("viol", "mean"),
        over_rel=("over_rel", "mean"),
        ce=("ae", "mean"),
    )


# ------------------------------------------------------------------------------ selection


def selection(lv: pd.DataFrame) -> dict[str, pd.DataFrame]:
    p3 = pd.read_parquet(eval_dir() / "phase3_fold_table.parquet")
    c = build.candidates(lv, "primary")
    c10 = build.candidates(lv, "v1.0", (PRIMARY,))
    sel = pd.concat(
        [
            sc.comparators(c, p3, "primary").assign(set="primary"),
            sc.comparators(c10, p3, "v1.0").assign(set="v1.0"),
        ],
        ignore_index=True,
    )
    summ = pd.concat([sc.summary(sel[sel.set == s]).assign(set=s) for s in ("primary", "v1.0")],
                     ignore_index=True)  # fmt: skip
    rules = pd.concat([sc.rule_table(c).assign(set="primary"),
                       sc.rule_table(c10).assign(set="v1.0")], ignore_index=True)  # fmt: skip
    stab = sc.stability(sel[sel.set == "primary"])
    acc = sc.accuracy_model(p3, "primary")
    return {"candidates": c, "selection": sel, "selection_summary": summ, "rules": rules,
            "stability": stab, "transfer": transfer(c, rules[rules.set == "primary"], acc,
                                                    summ[summ.set == "primary"])}  # fmt: skip


def transfer(c: pd.DataFrame, rules: pd.DataFrame, acc: pd.DataFrame,
             summ: pd.DataFrame) -> pd.DataFrame:  # fmt: skip
    """F8 (secondary): the source rule table's (method, policy) per lead, applied to the target
    dataset with the target's accuracy-selected base model per fold (statics as they are);
    leads matched by rank; primary scenario; test cost vs the target's own selector."""
    rows = []
    for sds, sm, tds, tm in TRANSFER:
        sl = sorted(c[(c.dataset == sds) & (c.metric == sm)].lead.unique())
        tl = sorted(c[(c.dataset == tds) & (c.metric == tm)].lead.unique())
        for rank, (ls, lt) in enumerate(zip(sl, tl, strict=True)):
            r = rules[(rules.dataset == sds) & (rules.metric == sm) & (rules.lead == ls)
                      & (rules.scenario == PRIMARY)]  # fmt: skip
            if r.empty:
                continue
            r = r.iloc[0]
            tgt = c[(c.dataset == tds) & (c.metric == tm) & (c.lead == lt)
                    & (c.scenario == PRIMARY)]  # fmt: skip
            costs = []
            for f in sorted(tgt.fold.unique()):
                if r.model == "static":
                    mod = "static"
                else:
                    a = acc[(acc.dataset == tds) & (acc.metric == tm) & (acc.lead == lt)
                            & (acc.fold == f)]  # fmt: skip
                    mod = a.model.iloc[0] if len(a) else None
                x = tgt[(tgt.fold == f) & (tgt.model == mod) & (tgt.method == r.method)
                        & (tgt.policy == r.policy)]  # fmt: skip
                costs.append(float(x.test.iloc[0]) if len(x) else np.nan)
            own = summ[(summ.dataset == tds) & (summ.metric == tm) & (summ.lead == lt)
                       & (summ.scenario == PRIMARY) & (summ.who == "selector")].test  # fmt: skip
            tc = float(np.mean(costs)) if np.isfinite(costs).all() else np.nan
            rows.append({"source": f"{sds}·{sm}", "target": f"{tds}·{tm}", "lead_rank": rank + 1,
                         "lead_source": ls, "lead_target": lt, "method": r.method,
                         "policy": r.policy, "source_model": r.model, "transfer_test": tc,
                         "own_selector_test": float(own.iloc[0]) if len(own) else np.nan,
                         "missing_folds": int(np.isnan(costs).sum())})  # fmt: skip
    t = pd.DataFrame(rows)
    t["rel"] = t.transfer_test / t.own_selector_test - 1
    return t


# ------------------------------------------------------------------------- origin series


def pcr_origin_series(ds: str, metric: str, sset: str) -> pd.DataFrame:
    inv = build.pcr_inventory()
    flag = "primary" if sset == "primary" else "sens_v10"
    sel = inv[inv[flag] & (inv.dataset == ds) & (inv.metric == metric)]
    parts = []
    for _, r in sel.iterrows():
        d = pd.read_parquet(Path(r.pcr_dir) / "origin.parquet")
        for c in ("split", "method", "kind", "level"):
            d[c] = d[c].astype(str)
        parts.append(d.assign(model=r.model, fold=int(r.fold), seed=int(r.seed)))
    d = pd.concat(parts, ignore_index=True)
    d["policy"] = d.kind.map(build.KIND_POLICY)
    k = ["model", "method", "policy", "split", "level", "lead", "fold", "origin_idx"]
    d = d.groupby(k, as_index=False, observed=True)["cost"].mean()
    d["route"] = d.model + "|" + d.method + "|" + d.policy
    return d.assign(set=sset, dataset=ds, metric=metric)


def origin_series(ds: str, metric: str, sset: str = "primary") -> pd.DataFrame:
    from decision_aware.eval import phase4 as p4

    inv = p4.inventory()
    a = p4.origin_series(inv, ds, metric, sset)
    b = pcr_origin_series(ds, metric, sset)
    cols = ["set", "dataset", "metric", "model", "method", "policy", "split", "level", "lead",
            "fold", "origin_idx", "cost", "route"]  # fmt: skip
    return pd.concat([a[cols], b[cols]], ignore_index=True)


def _wide(g: pd.DataFrame, split: str) -> pd.DataFrame:
    w = g[g.split == split].pivot_table(index=["fold", "origin_idx"], columns="route",
                                        values="cost", observed=True)  # fmt: skip
    return w.sort_index()


def _dm_rows(test: pd.DataFrame, pairs: list[tuple[str, str]], b: int, h: int,
             meta: dict[str, Any]) -> list[dict[str, Any]]:  # fmt: skip
    rows = []
    if not pairs:
        return rows
    A = np.column_stack([test[a].to_numpy() for a, _ in pairs])
    R = np.column_stack([test[r].to_numpy() for _, r in pairs])
    ci = block_bootstrap_rel(A, R, b)
    for k, (a, r) in enumerate(pairs):
        s, p = dm_hln((test[a] - test[r]).to_numpy(), int(h))
        rows.append({**meta, "a": a, "reference": r,
                     "rel": float(test[a].mean() / test[r].mean() - 1),
                     "ci_lo": ci[0, k], "ci_hi": ci[1, k], "dm": s, "p": p, "block": b,
                     "n": len(test)})  # fmt: skip
    return rows


def f_pcr(os_: pd.DataFrame, H: int, with_mcs: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    """F-PCR: PCR(λ*) vs M-BU, M-TD and M-IND, same model and method, per level × lead
    (one Holm family each); and the MCS (10 %) over every candidate incl. PCR(λ*)."""
    from decision_aware.eval.phase4 import mcs_dedup

    dm, mc = [], []
    for (ds, m, lvl, h), g in os_.groupby(["dataset", "metric", "level", "lead"]):
        g = g[g.policy != "pcr_half"]
        test = _wide(g, "test").dropna(axis=1, how="any")
        val = _wide(g, "val").dropna(axis=1, how="any")
        cols = set(test)
        pairs = []
        for a in sorted(c for c in cols if c.endswith("|pcr")):
            mo, me, _ = a.split("|")
            for pol in ("m_bu", "m_td", "m_ind"):
                r = f"{mo}|{me}|{pol}"
                if r in cols:
                    pairs.append((a, r))
        vd = [(val[a] - val[r]).to_numpy() for a, r in pairs if a in val and r in val]
        b = block_length(vd, floor=H)
        meta = {"dataset": ds, "metric": m, "level": lvl, "lead": h, "family": "F-PCR"}
        dm += _dm_rows(test, pairs, b, h, meta)
        if with_mcs:
            vr = [(val[c] - val[REACTIVE]).to_numpy() for c in val if c != REACTIVE
                  and REACTIVE in val]  # fmt: skip
            bm = block_length(vr, floor=H)
            inc, pv = mcs_dedup(test, bm)
            for c in test:
                mo, me, po = c.split("|")
                mc.append({"dataset": ds, "metric": m, "level": lvl, "lead": h, "model": mo,
                           "method": me, "policy": po, "in_mcs": c in inc,
                           "mcs_p": float(pv.get(c, np.nan)), "mean_cost": float(test[c].mean()),
                           "n_routes": test.shape[1], "block": bm})  # fmt: skip
    return pd.DataFrame(dm), pd.DataFrame(mc)


def f_sel(os_: pd.DataFrame, sel: pd.DataFrame, H: int) -> pd.DataFrame:
    """F-SEL: selector vs comparators 1–5 on the per-origin level-equal normalised cost, each
    fold's origins with that fold's selection; one Holm family per dataset × metric × lead."""
    eq = os_[os_.policy != "pcr_half"].groupby(
        ["dataset", "metric", "route", "split", "lead", "fold", "origin_idx"], as_index=False,
        observed=True).cost.mean()  # fmt: skip
    rows = []
    s0 = sel[(sel.scenario == PRIMARY)]
    for (ds, m, h), g in eq.groupby(["dataset", "metric", "lead"]):
        ss = s0[(s0.dataset == ds) & (s0.metric == m) & (s0.lead == h)]
        series: dict[str, dict[str, pd.Series]] = {}
        for who in ("selector", *FSEL):
            w = ss[ss.who == who]
            parts = {"test": [], "val": []}
            ok = True
            for _, r in w.iterrows():
                route = f"{r.model}|{r.method}|{r.policy}"
                for split in parts:
                    x = g[(g.route == route) & (g.split == split) & (g.fold == r.fold)]
                    if x.empty:
                        ok = False
                    parts[split].append(x.set_index(["fold", "origin_idx"]).cost)
            if ok and len(w):
                series[who] = {k: pd.concat(v).sort_index() for k, v in parts.items()}
        if "selector" not in series:
            continue
        comps = [w for w in FSEL if w in series]
        test = pd.DataFrame({w: series[w]["test"] for w in ("selector", *comps)}).dropna()
        val = pd.DataFrame({w: series[w]["val"] for w in ("selector", *comps)}).dropna()
        b = block_length([(val["selector"] - val[w]).to_numpy() for w in comps], floor=H)
        meta = {"dataset": ds, "metric": m, "level": "equal", "lead": h, "family": "F-SEL"}
        rows += _dm_rows(test, [("selector", w) for w in comps], b, h, meta)
    return pd.DataFrame(rows)


def _holm(dm: pd.DataFrame, fam: list[str]) -> pd.DataFrame:
    if dm.empty:
        return dm
    dm = dm.copy()
    dm["p_holm"] = np.nan
    for _, idx in dm.groupby(fam).groups.items():
        dm.loc[idx, "p_holm"] = holm(dm.loc[idx, "p"]).to_numpy()
    dm["significant"] = dm.p_holm < 0.05
    dm["practical"] = dm.significant & (dm.rel.abs() > PRACTICAL)
    return dm


def hour181(os_: pd.DataFrame) -> pd.DataFrame:
    """D2 test cost with and without the hour-181 origins (F9), PCR and the Phase 4 policies."""
    sp = json.loads((data_paths().processed / "alibaba2018" / "splits.json").read_text())
    excl = {(f["k"], int(o)) for f in sp["folds"]
            for o in f["test"].get("sensitivity_excluded_idx", [])}  # fmt: skip
    d = os_[(os_.dataset == "alibaba2018") & (os_.split == "test")]
    mask = np.array([(f, o) in excl for f, o in zip(d.fold, d.origin_idx, strict=True)])
    k = ["metric", "model", "method", "policy", "level", "lead"]
    a = d.groupby(k).cost.mean().rename("all")
    b = d[~mask].groupby(k).cost.mean().rename("excl")
    out = pd.concat([a, b], axis=1).reset_index()
    out["change"] = out.excl / out["all"] - 1
    return out


# ------------------------------------------------------------------------- PCR analyses


def lambda_table() -> pd.DataFrame:
    from decision_aware.eval.phase4 import tag_sets

    inv = build.pcr_inventory()
    parts = []
    for _, r in inv.iterrows():
        d = pd.read_parquet(Path(r.pcr_dir) / "lambda.parquet")
        parts.append(d.assign(dataset=r.dataset, metric=r.metric, model=r.model,
                              variant=r.variant, fold=int(r.fold), seed=int(r.seed)))  # fmt: skip
    d = tag_sets(pd.concat(parts, ignore_index=True), inv)
    d["rule"] = d.scenario.map(lambda s: SCEN_R[s][0])
    d["r"] = d.scenario.map(lambda s: SCEN_R[s][1])
    return d


def lambda_summary(lam: pd.DataFrame) -> pd.DataFrame:
    d = lam[lam.set == "primary"]
    g = d.groupby(["dataset", "metric", "lead", "scenario", "rule", "r"])
    return g.agg(
        n=("lam_test", "size"),
        share_0=("lam_test", lambda x: (x == 0).mean()),
        share_1=("lam_test", lambda x: (x == 1).mean()),
        share_interior=("lam_test", lambda x: ((x > 0) & (x < 1)).mean()),
        median=("lam_test", "median"),
        mean=("lam_test", "mean"),
    ).reset_index()


def pcr_contrasts(eq: pd.DataFrame, level: bool = False) -> pd.DataFrame:
    """Per route (model, method) × lead × scenario: PCR cost relative to M-BU, M-TD, M-IND
    and PCR-0.5; CE of each policy. ``eq``: route_eq (or route_level with ``level``)."""
    k = ["dataset", "metric", "model", "method", "lead", "scenario"] + (["level"] if level else [])
    t = eq[(eq.split == "test") & (eq.model != "static")]
    val = "cost_norm" if level else "cost"
    w = t.pivot_table(index=k, columns="policy", values=val, observed=True)
    out = pd.DataFrame(index=w.index)
    for p in ("m_bu", "m_td", "m_ind", "pcr_half"):
        if p in w:
            out[f"pcr_vs_{p}"] = w["pcr"] / w[p] - 1
    if not level:
        ce = t.pivot_table(index=k, columns="policy", values="ce", observed=True)
        for p in ("m_bu", "m_td", "m_ind", "pcr", "pcr_half"):
            if p in ce:
                out[f"ce_{p}"] = ce[p]
    return out.reset_index()


ZERO_TOL = 1e-12


def directions(pc: pd.DataFrame, summ: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """F7: per dataset × metric × scenario, the median over routes and leads (H1, H2) or over
    leads (H3–H5) of each headline contrast; share of scenarios with the primary's direction."""
    rows = []

    def add(name, df, col, by=("dataset", "metric", "scenario")):
        for key, g in df.groupby(list(by)):
            rows.append({"claim": name, **dict(zip(by, key, strict=True)),
                         "median": float(np.nanmedian(g[col]))})  # fmt: skip

    d = pc.copy()
    d["h1_bu"] = d.ce_pcr - d.ce_m_bu
    d["h1_td"] = d.ce_pcr - d.ce_m_td
    add("H1 CE(PCR) − CE(M-BU)", d, "h1_bu")
    add("H1 CE(PCR) − CE(M-TD)", d, "h1_td")
    for p in ("m_bu", "m_td", "m_ind"):
        add(f"H2 PCR vs {p.upper().replace('_', '-')}", d, f"pcr_vs_{p}")
    s = (
        summ[summ.set == "primary"]
        .pivot_table(index=["dataset", "metric", "lead", "scenario"], columns="who", values="test")
        .reset_index()
    )
    for name, w in (("H3 selector vs accuracy-aware (c1)", "c1_acc_mint_bu"),
                    ("H4 selector vs selector without PCR (c5)", "c5_no_pcr"),
                    ("H5 selector vs best static (c4)", "c4_best_static")):  # fmt: skip
        s["x"] = s["selector"] / s[w] - 1
        add(name, s, "x")
    d = pd.DataFrame(rows)
    prim = d[d.scenario == PRIMARY][["claim", "dataset", "metric", "median"]]
    d = d.merge(prim.rename(columns={"median": "primary"}), on=["claim", "dataset", "metric"])
    # a zero contrast has no direction (D-043): never "same", and a zero primary fails the rule
    zero = lambda x: np.abs(x) <= ZERO_TOL  # noqa: E731
    d["same_direction"] = (
        (np.sign(d["median"]) == np.sign(d.primary)) & ~zero(d["median"]) & ~zero(d.primary)
    )
    s = d.groupby(["claim", "dataset", "metric"], as_index=False).agg(
        primary=("primary", "first"), share_same=("same_direction", "mean"),
        n_scen=("scenario", "nunique"))  # fmt: skip
    s["direction"] = np.where(zero(s.primary), "none",
                              np.where(s.primary < 0, "PCR/selector better", "worse"))  # fmt: skip
    s["holds_75"] = (s.share_same >= 0.75) & ~zero(s.primary)
    return d, s


def refresh_directions() -> pd.DataFrame:
    """Recompute only the F7 direction tables from the saved contrast and selection outputs."""
    pc, summ = pd.read_parquet(_out("pcr_contrasts")), pd.read_parquet(_out("selection_summary"))
    d, s = directions(pc, summ)
    d.to_parquet(_out("directions"))
    s.to_parquet(_out("direction_summary"))
    return s


# -------------------------------------------------------------------------------- figures


def figures(rl: pd.DataFrame, eq: pd.DataFrame, lam: pd.DataFrame, summ: pd.DataFrame
            ) -> list[str]:  # fmt: skip
    DOCS_FIGURES.mkdir(parents=True, exist_ok=True)
    names = []
    cols = {"m_ind": "tab:blue", "m_bu": "tab:orange", "m_td": "tab:green", "pcr": "tab:red",
            "static": "k"}  # fmt: skip
    # 1. per-level violation vs target (primary scenario, test, median over routes and leads)
    t = rl[(rl.split == "test") & (rl.scenario == PRIMARY) & rl.policy.isin(POL4)]
    for (ds, m), g in t.groupby(["dataset", "metric"]):
        lvls = list(dict.fromkeys(g.level))
        med = g.groupby(["level", "policy"]).viol.median()
        q = g.groupby(["level", "policy"]).viol.quantile([0.25, 0.75]).unstack()
        fig, ax = plt.subplots(figsize=(5.2, 3.2), dpi=90)
        wdt = 0.2
        for i, pol in enumerate(POL4):
            x = np.arange(len(lvls)) + (i - 1.5) * wdt
            y = [100 * med.get((lv, pol), np.nan) for lv in lvls]
            lo = [100 * q.loc[(lv, pol), 0.25] if (lv, pol) in q.index else np.nan for lv in lvls]
            hi = [100 * q.loc[(lv, pol), 0.75] if (lv, pol) in q.index else np.nan for lv in lvls]
            ax.bar(x, y, wdt, color=cols[pol], label=pol.upper().replace("_", "-"))
            ax.errorbar(x, y, yerr=[np.subtract(y, lo), np.subtract(hi, y)], fmt="none",
                        ecolor="k", lw=0.6)  # fmt: skip
        ax.axhline(5, color="k", ls="--", lw=0.8, label="target 5 %")
        ax.set_xticks(np.arange(len(lvls)), lvls)
        ax.set_ylabel("violation rate (%)")
        ax.set_title(f"{ds} · {m} — test, SLA τ = 5 %: median (IQR) over routes and leads",
                     fontsize=8)  # fmt: skip
        ax.legend(fontsize=6.5, frameon=False)
        fig.tight_layout()
        p = DOCS_FIGURES / f"phase5_viol_{ds}_{m}.png"
        fig.savefig(p)
        plt.close(fig)
        names.append(p.name)
    # 2. λ* histogram by lead (primary set, primary scenario, every route, fold and seed)
    d = lam[(lam.set == "primary") & (lam.scenario == PRIMARY)]
    fig, axes = plt.subplots(2, 4, figsize=(10, 4.4), dpi=90, sharey="row")
    for i, ds in enumerate(DS):
        leads = sorted(d[d.dataset == ds].lead.unique())
        for j, h in enumerate(leads):
            ax = axes[i, j]
            x = d[(d.dataset == ds) & (d.lead == h)]
            for k, mt in enumerate(sorted(x.metric.unique())):
                v = np.round(x[x.metric == mt].lam_test.to_numpy(), 1)
                cnt = np.array([(v == lam_).mean() for lam_ in pcr.LAMBDAS])
                ax.bar(pcr.LAMBDAS + (k - 1) * 0.03, cnt, 0.03, label=mt)
            ax.set_title(f"{ds} · lead {h}", fontsize=8)
            ax.set_xticks([0, 0.5, 1])
        axes[i, 0].set_ylabel("share of λ*")
        axes[i, 0].legend(fontsize=6, frameon=False)
    fig.suptitle("λ* (test), SLA τ = 5 %, r = 10: all routes, folds and seeds", fontsize=9)
    fig.tight_layout()
    p = DOCS_FIGURES / "phase5_lambda_hist.png"
    fig.savefig(p)
    plt.close(fig)
    names.append(p.name)
    # 3. selector vs comparators by lead
    s = summ[(summ.set == "primary") & (summ.scenario == PRIMARY)]
    combos = list(s.groupby(["dataset", "metric"]))
    fig, axes = plt.subplots(1, len(combos), figsize=(3.2 * len(combos), 3.2), dpi=90)
    style = {"selector": ("tab:red", "o-"), "c1_acc_mint_bu": ("tab:blue", "s--"),
             "c2_acc_ind_mind": ("tab:cyan", "^:"), "c3_acc_bu_mbu": ("tab:orange", "v:"),
             "c4_best_static": ("k", "d--"), "c5_no_pcr": ("tab:purple", "x-"),
             "oracle": ("grey", ".-")}  # fmt: skip
    for ax, ((ds, m), g) in zip(np.atleast_1d(axes), combos, strict=True):
        for who, (col, ls) in style.items():
            x = g[g.who == who].sort_values("lead")
            ax.plot(x.lead, x.test, ls, color=col, ms=3, lw=1, label=who)
        ax.set_xscale("log")
        ax.set_yscale("log")
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_minor_formatter(NullFormatter())
            axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(f"{ds} · {m}", fontsize=8)
        ax.set_xlabel("lead (steps)")
    np.atleast_1d(axes)[0].set_ylabel("test normalised cost (fold mean)")
    np.atleast_1d(axes)[0].legend(fontsize=5.5, frameon=False)
    fig.suptitle("Selector vs comparators, SLA τ = 5 %, r = 10 (1 = reactive reference)",
                 fontsize=8)  # fmt: skip
    fig.tight_layout()
    p = DOCS_FIGURES / "phase5_selector.png"
    fig.savefig(p)
    plt.close(fig)
    names.append(p.name)
    # 4. Pareto with PCR
    e = eq[(eq.split == "test") & (eq.scenario == PRIMARY) & eq.policy.isin([*POL4, "static"])]
    pa = e.groupby(["dataset", "metric", "model", "method", "policy"], as_index=False)[
        ["viol", "over_rel"]].mean()  # fmt: skip
    combos = list(pa.groupby(["dataset", "metric"]))
    fig, axes = plt.subplots(1, len(combos), figsize=(3.3 * len(combos), 3.3), dpi=90)
    for ax, ((ds, m), g) in zip(np.atleast_1d(axes), combos, strict=True):
        for pol in ("m_ind", "m_bu", "m_td", "pcr", "static"):
            gp = g[g.policy == pol]
            big = pol in ("static", "pcr")
            ax.scatter(100 * gp.viol, 100 * gp.over_rel, s=14 if big else 4,
                       alpha=0.9 if big else 0.4, color=cols[pol],
                       label=pol.upper().replace("_", "-"))  # fmt: skip
        ax.axvline(5, color="grey", lw=0.6, ls=":")
        ax.set_xscale("log")
        ax.set_yscale("log")
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_minor_formatter(NullFormatter())
            axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(f"{ds} · {m}", fontsize=8)
        ax.set_xlabel("violation rate (%)")
    np.atleast_1d(axes)[0].set_ylabel("over-provisioning (% of level)")
    np.atleast_1d(axes)[0].legend(fontsize=6, frameon=False)
    fig.suptitle("Test, primary scenario: every route (dot), PCR (red), statics (black)",
                 fontsize=8)  # fmt: skip
    fig.tight_layout()
    p = DOCS_FIGURES / "phase5_pareto.png"
    fig.savefig(p)
    plt.close(fig)
    names.append(p.name)
    return names


# ------------------------------------------------------------------------------------ run


def run(rebuild: bool = False) -> dict[str, Any]:
    lv = levels(rebuild)
    rl = route_level(lv, "primary")
    eq = route_eq(rl)
    rl10 = route_level(lv[lv.scenario == PRIMARY], "v1.0")
    eq10 = route_eq(rl10)
    outs: dict[str, pd.DataFrame] = {"route_level": rl, "route_eq": eq, "route_eq_v10": eq10}
    outs.update(selection(lv))
    del lv
    lam = lambda_table()
    outs["lambda"] = lam
    outs["lambda_summary"] = lambda_summary(lam)
    outs["pcr_contrasts"] = pcr_contrasts(eq)
    outs["pcr_contrasts_level"] = pcr_contrasts(rl, level=True)
    outs["pcr_contrasts_v10"] = pcr_contrasts(eq10)
    outs["directions"], outs["direction_summary"] = directions(
        outs["pcr_contrasts"], outs["selection_summary"]
    )
    parts: dict[str, list[pd.DataFrame]] = {"fpcr": [], "fsel": [], "mcs": [], "hour181": []}
    for ds in DS:
        H = max_lead(ds)
        for m in sorted(rl[rl.dataset == ds].metric.unique()):
            for sset in ("primary", "v1.0"):
                os_ = origin_series(ds, m, sset)
                dm, mc = f_pcr(os_, H, with_mcs=sset == "primary")
                fs = f_sel(os_, outs["selection"][outs["selection"].set == sset], H)
                parts["fpcr"].append(dm.assign(set=sset))
                parts["fsel"].append(fs.assign(set=sset))
                if sset == "primary":
                    parts["mcs"].append(mc)
                    if ds == "alibaba2018":
                        parts["hour181"].append(hour181(os_))
                del os_
    fam = ["set", "dataset", "metric", "level", "lead", "family"]
    outs["fpcr"] = _holm(pd.concat(parts["fpcr"], ignore_index=True), fam)
    outs["fsel"] = _holm(pd.concat(parts["fsel"], ignore_index=True), fam)
    outs["mcs"] = pd.concat(parts["mcs"], ignore_index=True)
    outs["hour181"] = pd.concat(parts["hour181"], ignore_index=True)
    for k, v in outs.items():
        v.to_parquet(_out(k))
    outs["figures"] = figures(rl, eq, lam, outs["selection_summary"])
    return outs
