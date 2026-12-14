"""Post-hoc, descriptive analyses from stored outputs (AINA revision, D-058). Nothing here fits a
model or forecasts; every input is a stored evaluation table (``artifacts/eval``) or a stored
decision partition (``artifacts/decision``). None of these results is confirmatory.

Conventions (same as the registered selector, prereg v1.3 F4):
* a candidate's cost per fold is the seed-averaged, level-equal mean of the normalised cost;
* per-level violation rates are the stored level values (mean over the level's nodes);
* a comparison over a cell is made on fold means of test cost, then summarised over leads.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from decision_aware.eval.stored import load
from decision_aware.select import core as sc

PRIMARY = "sla5_r10"
SLA = [f"sla{t}_r{r}" for t in (1, 5) for r in (1, 5, 10, 20)]
CM = [f"cm_r{r}" for r in (1, 5, 10, 20)]
CAND = ["m_ind", "m_bu", "m_td", "pcr", "static"]
WHO = ["selector", "c1_acc_mint_bu", "c2_acc_ind_mind", "c4_best_static", "oracle"]
LV = [
    "dataset",
    "metric",
    "model",
    "method",
    "policy",
    "split",
    "level",
    "lead",
    "scenario",
    "fold",
    "cost_norm",
    "viol",
    "target",
]


def levels() -> pd.DataFrame:
    """Candidate × fold × level table (primary set): Phase 4 policies, statics and PCR(λ*)."""
    a = load("phase5_p4_levels", ["set", *LV])
    b = load("phase5_pcr_levels", ["set", *LV])
    d = pd.concat([a, b], ignore_index=True)
    d = d[(d.set == "primary") & d.policy.isin(CAND)].drop(columns="set")
    for c in ("dataset", "metric", "model", "method", "policy", "split", "level", "scenario"):
        d[c] = d[c].astype(str)
    return d


def candidates(lv: pd.DataFrame) -> pd.DataFrame:
    """Level-equal val / test cost per candidate × fold (identical to select.build.candidates)."""
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy", "split"]
    eq = lv.groupby(k, as_index=False).cost_norm.mean()
    w = eq.pivot_table(index=k[:-1], columns="split", values="cost_norm").reset_index()
    return w.rename_axis(columns=None)


def viol_wide(lv: pd.DataFrame, split: str) -> pd.DataFrame:
    """Per candidate × fold: violation rate per level (columns = levels) and the target."""
    x = lv[lv.split == split]
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    w = x.pivot_table(index=k, columns="level", values="viol").reset_index()
    t = x.groupby(k, as_index=False).target.first()
    return w.rename_axis(columns=None).merge(t, on=k)


def selections() -> pd.DataFrame:
    s = load("phase5_selection")
    s = s[s.set == "primary"].copy()
    for c in ("dataset", "metric", "scenario", "model", "method", "policy", "who"):
        s[c] = s[c].astype(str)
    return s


def _attach_viol(choice: pd.DataFrame, vt: pd.DataFrame) -> pd.DataFrame:
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    return choice.merge(vt, on=k, how="left")


def _lead_then_cell(d: pd.DataFrame, col: str, by: list[str]) -> pd.DataFrame:
    """Fold mean per lead, then median / min / max over leads."""
    per_lead = d.groupby([*by, "lead"], as_index=False)[col].mean()
    return per_lead.groupby(by)[col].agg(median="median", lo="min", hi="max").reset_index()


# ------------------------------------------------------------------- A1 SLA compliance


def a1_violations(lv: pd.DataFrame, sel: pd.DataFrame) -> pd.DataFrame:
    """Test violation rate per level for the selector, c1, c2, c4 and the oracle."""
    vt = viol_wide(lv, "test")
    s = sel[sel.who.isin(WHO)]
    d = _attach_viol(s, vt)
    lev = [c for c in ("machine", "domain", "cluster") if c in d.columns]
    long = d.melt(
        id_vars=["dataset", "metric", "scenario", "who", "lead", "fold", "target"],
        value_vars=lev,
        var_name="level",
        value_name="viol",
    ).dropna(subset=["viol"])
    out = _lead_then_cell(long, "viol", ["dataset", "metric", "scenario", "who", "level"])
    tgt = long.groupby(["dataset", "metric", "scenario"]).target.first().rename("target")
    return out.join(tgt, on=["dataset", "metric", "scenario"])


# ------------------------------------------------------------------- A2 SLA-feasible selector


PARENTS = ("domain", "cluster")


def sel_sla(
    c: pd.DataFrame,
    vv: pd.DataFrame,
    levels_req: tuple[str, ...] | None = None,
    who: str = "sel_sla",
) -> pd.DataFrame:
    """Per cell × fold: among candidates whose VALIDATION violation rate is ≤ τ at every
    required level (default: every level; ``PARENTS``: parent levels only), the one with the
    lowest validation cost; if none is feasible, the candidate with the lowest maximum
    validation violation rate over the required levels (ties: validation cost)."""
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    d = c.merge(vv, on=k, how="inner")
    lev = [x for x in ("machine", "domain", "cluster") if x in d.columns]
    if levels_req is not None:
        lev = [x for x in lev if x in levels_req]
    d["vmax"] = d[lev].max(axis=1, skipna=True)
    d["feasible"] = (d[lev].le(d.target, axis=0) | d[lev].isna()).all(axis=1)
    rows = []
    for _, g in d.groupby(["dataset", "metric", "lead", "scenario", "fold"], sort=True):
        f = g[g.feasible & np.isfinite(g.val)]
        if len(f):
            r = sc._pick(f, "val").copy()
            r["fallback"] = False
        else:
            g2 = g[np.isfinite(g.vmax)].sort_values(["vmax", "val", *sc.ROUTE])
            r = g2.iloc[0].copy()
            r["fallback"] = True
        rows.append(r)
    out = pd.DataFrame(rows).reset_index(drop=True)
    return out[[*k, "val", "test", "fallback"]].assign(who=who)


# ------------------------------------------------------------------- A4 comparator c1'


def c1_prime(c: pd.DataFrame) -> pd.DataFrame:
    """c1': the accuracy-selected base model (as c1), MinT-shrink, M-IND margins."""
    p3 = load("phase3_fold_table")
    acc = sc.accuracy_model(p3, "primary")
    for col in ("dataset", "metric", "model"):
        acc[col] = acc[col].astype(str)
    r = sc.fixed_route(c, acc, "mint_shrink", "m_ind")
    return r.assign(who="c1p_acc_mint_mind")


# ------------------------------------------------------------------- relative costs


def rel_table(choices: pd.DataFrame, pairs: list[tuple[str, str]], scen: list[str]) -> pd.DataFrame:
    """rel = mean_fold(test a) / mean_fold(test b) − 1 per dataset × metric × scenario × lead;
    then median / min / max over leads."""
    x = choices[choices.scenario.isin(scen)]
    m = x.groupby(["dataset", "metric", "scenario", "lead", "who"]).test.mean().unstack("who")
    rows = []
    for a, b in pairs:
        if a in m and b in m:
            r = (m[a] / m[b] - 1).rename("rel").reset_index().assign(a=a, b=b)
            rows.append(r)
    d = pd.concat(rows, ignore_index=True)
    return (
        d.groupby(["dataset", "metric", "scenario", "a", "b"])
        .rel.agg(median="median", lo="min", hi="max")
        .reset_index()
    )


# ------------------------------------------------------------------- A3 / A7 route contrasts

RT = [
    "set",
    "dataset",
    "metric",
    "model",
    "method",
    "policy",
    "split",
    "level",
    "lead",
    "scenario",
    "cost_norm",
    "cost_abs",
]


def route_table() -> pd.DataFrame:
    """Phase 4 route table (fold-aggregated, test, primary set, forecast routes only)."""
    rt = load("phase4_route_table", RT)
    rt = rt[(rt.set == "primary") & (rt.split == "test") & (rt.model != "static")]
    rt = rt.drop(columns=["set", "split"])
    for c in ("dataset", "metric", "model", "method", "policy", "level", "scenario"):
        rt[c] = rt[c].astype(str)
    return rt


def node_counts() -> pd.DataFrame:
    """Nodes per dataset × metric × level, from one stored decision partition per pair."""
    import glob

    from decision_aware.settings import data_paths

    rows = []
    root = data_paths().artifacts / "decision"
    for ds_dir in sorted(root.glob("dataset=*")):
        for m_dir in sorted(ds_dir.glob("metric=*")):
            f = sorted(
                glob.glob(str(m_dir / "model=persistence/variant=*/fold=1/seed=0/nodes.parquet"))
            )
            n = pd.read_parquet(f[0], columns=["node", "level"]).drop_duplicates()
            for lev, g in n.groupby("level", observed=True):
                rows.append(
                    {
                        "dataset": ds_dir.name.split("=")[1],
                        "metric": m_dir.name.split("=")[1],
                        "level": str(lev),
                        "n_nodes": len(g),
                    }
                )
    return pd.DataFrame(rows)


def policy_vs_recon(rt: pd.DataFrame, scen: list[str], cost: str = "cost_norm") -> pd.DataFrame:
    """Sect. 5.2 contrast per dataset × metric × level × lead × scenario: median |rel| of the
    margin policy (M-BU, M-TD vs M-IND per model × method; all routes and coherent routes) and of
    point reconciliation (BU, MinT-shrink vs independent at M-IND per model)."""
    x = rt[rt.scenario.isin(scen)]
    k = ["dataset", "metric", "level", "lead", "scenario"]
    w = x.pivot_table(index=[*k, "model", "method"], columns="policy", values=cost).reset_index()
    pol = pd.concat([w.assign(rel=w[p] / w.m_ind - 1) for p in ("m_bu", "m_td")])
    a = pol.groupby(k).rel.apply(lambda r: 100 * r.abs().median()).rename("policy_all")
    b = (
        pol[pol.method != "independent"]
        .groupby(k)
        .rel.apply(lambda r: 100 * r.abs().median())
        .rename("policy_coherent")
    )
    mi = x[x.policy == "m_ind"].pivot_table(index=[*k, "model"], columns="method", values=cost)
    rec = pd.concat([(mi[m] / mi.independent - 1).rename("rel") for m in ("bu", "mint_shrink")])
    c = rec.groupby(k).apply(lambda r: 100 * r.abs().median()).rename("recon")
    out = pd.concat([a, b, c], axis=1).reset_index()
    out["policy_larger_coherent"] = out.policy_coherent > out.recon
    return out


def policy_vs_mind(rt: pd.DataFrame, scen: list[str], cost: str = "cost_norm") -> pd.DataFrame:
    """M-BU and M-TD vs M-IND: median over routes of rel, per dataset × metric × level × scenario
    (median over leads)."""
    x = rt[rt.scenario.isin(scen)]
    k = ["dataset", "metric", "level", "lead", "scenario"]
    w = x.pivot_table(index=[*k, "model", "method"], columns="policy", values=cost).reset_index()
    rows = []
    for p in ("m_bu", "m_td"):
        r = (w[p] / w.m_ind - 1).groupby([w[c] for c in k]).median().rename("rel").reset_index()
        rows.append(r.assign(claim=f"{p} vs m_ind"))
    d = pd.concat(rows)
    return d.groupby(["claim", "dataset", "metric", "level", "scenario"]).rel.median().reset_index()


def weighted(rt: pd.DataFrame, nc: pd.DataFrame) -> pd.DataFrame:
    """Route table re-aggregated over levels: level-equal (registered), node-weighted mean
    normalised cost, and total absolute cost summed over nodes."""
    x = rt.merge(nc, on=["dataset", "metric", "level"])
    k = ["dataset", "metric", "model", "method", "policy", "lead", "scenario"]
    g = x.assign(wn=x.cost_norm * x.n_nodes, wa=x.cost_abs * x.n_nodes).groupby(k)
    return pd.DataFrame(
        {
            "level_equal": g.cost_norm.mean(),
            "node_weighted": g.wn.sum() / g.n_nodes.sum(),
            "total_abs": g.wa.sum(),
        }
    ).reset_index()


def node_weighted_candidates(lv: pd.DataFrame, nc: pd.DataFrame) -> pd.DataFrame:
    """Per candidate × fold: node-weighted mean normalised test cost (each node equal weight)."""
    x = lv[lv.split == "test"].merge(nc, on=["dataset", "metric", "level"])
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    g = x.assign(wn=x.cost_norm * x.n_nodes).groupby(k)
    return (g.wn.sum() / g.n_nodes.sum()).rename("test_nw").reset_index()


# ------------------------------------------------------------------- A5 / A6 non-additivity


def bottom_ratio() -> pd.DataFrame:
    """Per parent row of the stored non-additivity table: Σ(bottom-descendant margins) / parent's
    own margin, next to the stored child ratio. Bottom = machines. For a parent whose children are
    machines the two coincide; for the D2 cluster (children = domains) the bottom sum is the sum of
    the domains' machine sums (each machine belongs to exactly one domain)."""
    na = load("phase5_fu_nonadd")
    for c in ("dataset", "metric", "model", "variant", "method", "parent_level"):
        na[c] = na[c].astype(str)
    k = ["dataset", "metric", "model", "variant", "fold", "seed", "lead", "method", "q"]
    dom = na[na.parent_level == "domain"]
    bsum = dom.groupby(k).agg(bottom_sum=("sum_children", "sum"), n_dom=("parent", "nunique"))
    out = na.copy()
    out["bottom_sum"] = out.sum_children
    is_d2c = (out.dataset == "alibaba2018") & (out.parent_level == "cluster")
    j = out[is_d2c].join(bsum, on=k, rsuffix="_d")
    out.loc[is_d2c, "bottom_sum"] = j.bottom_sum_d.to_numpy()
    out.loc[is_d2c, "n_dom"] = j.n_dom.to_numpy()
    out["ratio_bottom"] = out.bottom_sum / out.m_parent
    return out


def ratio_summary(br: pd.DataFrame) -> pd.DataFrame:
    k = ["dataset", "metric", "parent_level", "lead", "q"]
    g = br.groupby(k)
    return g.agg(
        ratio_child_median=("ratio", "median"),
        ratio_bottom_median=("ratio_bottom", "median"),
        ratio_bottom_q25=("ratio_bottom", lambda s: s.quantile(0.25)),
        ratio_bottom_q75=("ratio_bottom", lambda s: s.quantile(0.75)),
        coverage_parent_own=("coverage_parent_own", "mean"),
        coverage_sum_children=("coverage_sum_children", "mean"),
    ).reset_index()


# ------------------------------------------------------------------- A8 / A9 / A10 / A11


def a8_lambda() -> pd.DataFrame:
    """Share of λ* at 0 (M-TD end), 1 (M-BU end) and in between, primary scenario."""
    lam = load("phase5_lambda")
    x = lam[(lam.set == "primary") & (lam.scenario == PRIMARY)]
    g = x.groupby(["dataset", "metric"]).lam_test
    return pd.DataFrame(
        {
            "n": g.size(),
            "share_0": g.apply(lambda s: (s == 0).mean()),
            "share_1": g.apply(lambda s: (s == 1).mean()),
            "share_between": g.apply(lambda s: ((s > 0) & (s < 1)).mean()),
            "median": g.median(),
        }
    ).reset_index()


def a9_mcs() -> pd.DataFrame:
    """Share of routes in the stored 10 % MCS by policy (Phase 5 MCS: forecast routes, PCR and
    statics). The selector is not a fixed route and has no MCS membership."""
    m = load("phase5_mcs")
    for c in ("dataset", "metric", "level", "policy"):
        m[c] = m[c].astype(str)
    return m.groupby(["dataset", "metric", "level", "policy"]).in_mcs.mean().reset_index()


def a10_provenance() -> pd.DataFrame:
    """Tag and commit dates of the pre-registration versions, and the earliest surviving run
    start per artifact store."""
    import json
    import subprocess

    from decision_aware.settings import REPO_ROOT, data_paths

    rows = []
    for v in ("v1.0", "v1.1", "v1.2", "v1.3"):
        fmt = "%(*objectname)|%(taggerdate:iso-strict)"
        out = subprocess.run(
            ["git", "for-each-ref", f"--format={fmt}", f"refs/tags/prereg-{v}"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        commit, tagged = out.split("|")
        cdate = subprocess.run(
            ["git", "log", "-1", "--format=%cI", commit],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        rows.append(
            {"item": f"prereg {v}", "commit": commit, "commit_date": cdate, "tag_date": tagged}
        )
    for store in ("forecasts", "reconcile", "decision"):
        t = []
        for f in (data_paths().artifacts / store).rglob("manifest.json"):
            m = json.loads(f.read_text())
            s = m.get("started_utc") or m.get("finished_utc")
            if s:
                t.append(s)
        rows.append(
            {
                "item": f"earliest surviving {store} partition (UTC; start, else finish)",
                "commit": "",
                "commit_date": min(t) if t else "",
                "tag_date": "",
            }
        )
    return pd.DataFrame(rows)


def a11_choices(sel: pd.DataFrame) -> pd.DataFrame:
    s = sel[(sel.who == "selector") & (sel.scenario == PRIMARY)]
    a = s.groupby("dataset").model.value_counts(normalize=True).rename("share").reset_index()
    b = s.groupby("dataset").policy.value_counts(normalize=True).rename("share").reset_index()
    return pd.concat(
        [
            a.assign(kind="model").rename(columns={"model": "value"}),
            b.assign(kind="policy").rename(columns={"policy": "value"}),
        ]
    )


# ------------------------------------------------------------------- run all


def run() -> dict[str, pd.DataFrame]:
    """Compute A1–A11 from stored outputs and write CSVs to ``artifacts/revision``."""
    from decision_aware.settings import data_paths

    out_dir = data_paths().artifacts / "revision"
    out_dir.mkdir(parents=True, exist_ok=True)
    lv = levels()
    c = candidates(lv)
    sel = selections()
    nc = node_counts()
    rt = route_table()
    cols = [
        "dataset",
        "metric",
        "lead",
        "scenario",
        "fold",
        "model",
        "method",
        "policy",
        "val",
        "test",
        "who",
    ]
    ch = sel[sel.who.isin(WHO)][cols]
    vv, vt = viol_wide(lv, "val"), viol_wide(lv, "test")
    ss = sel_sla(c[c.scenario.isin(SLA)], vv)
    sp = sel_sla(c[c.scenario.isin(SLA)], vv, PARENTS, who="sel_sla_parents")
    c1p = c1_prime(c)[cols]
    allc = pd.concat([ch, ss[cols], sp[cols], c1p], ignore_index=True)
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    ssv = pd.concat([ss, sp]).merge(vt, on=k, how="left")
    lev = [x for x in ("machine", "domain", "cluster") if x in ssv.columns]
    ssv_long = ssv.melt(
        id_vars=["dataset", "metric", "scenario", "who", "lead", "fold"],
        value_vars=lev,
        var_name="level",
        value_name="viol",
    ).dropna()
    nw = node_weighted_candidates(lv, nc)
    chw = pd.concat([ch, c1p]).drop(columns=["val", "test"]).merge(nw, on=k, how="left")
    chw = chw.rename(columns={"test_nw": "test"})
    br = bottom_ratio()
    res = {
        "a1_violations": a1_violations(lv, sel),
        "a2_sel_sla_choices": pd.concat([ss, sp], ignore_index=True),
        "a2_sel_sla_fallback": pd.concat([ss, sp])
        .groupby(["who", "dataset", "metric", "scenario"])
        .fallback.mean()
        .reset_index(),
        "a2_sel_sla_rel": rel_table(
            allc,
            [
                (w, ref)
                for w in ("sel_sla", "sel_sla_parents")
                for ref in ("c1_acc_mint_bu", "c2_acc_ind_mind", "selector")
            ],
            SLA,
        ),
        "a2_sel_sla_viol": _lead_then_cell(
            ssv_long, "viol", ["who", "dataset", "metric", "scenario", "level"]
        ),
        "a3_policy_vs_recon": policy_vs_recon(rt, [*CM, PRIMARY]),
        "a3_policy_vs_mind": policy_vs_mind(rt, [*CM, PRIMARY]),
        "a3_selector_rel": rel_table(
            ch, [("selector", "c1_acc_mint_bu"), ("selector", "c2_acc_ind_mind")], [*CM, PRIMARY]
        ),
        "a4_c1prime_rel": rel_table(
            allc,
            [
                ("selector", "c1p_acc_mint_mind"),
                ("c1p_acc_mint_mind", "c1_acc_mint_bu"),
                ("selector", "c1_acc_mint_bu"),
            ],
            [*SLA, *CM],
        ),
        "a5_ratio_summary": ratio_summary(br),
        "a7_weighted_routes": weighted(rt, nc),
        "a7_selector_node_weighted_rel": rel_table(
            chw, [("selector", "c1_acc_mint_bu"), ("selector", "c2_acc_ind_mind")], [*SLA, *CM]
        ),
        "a8_lambda": a8_lambda(),
        "a9_mcs": a9_mcs(),
        "a10_provenance": a10_provenance(),
        "a11_choices": a11_choices(sel),
        "node_counts": nc,
    }
    res["a6_diagnostic"] = a6_table(res["a5_ratio_summary"])
    for name, d in res.items():
        d.to_csv(out_dir / f"{name}.csv", index=False, float_format="%.10g")
    return res


def a6_table(rs: pd.DataFrame) -> pd.DataFrame:
    """Per parent cell (primary scenario, q = 0.95): bottom-descendant ratio (median over leads
    of the per-lead median), M-BU and M-IND test violation rate and M-BU vs M-IND relative cost
    (median over routes and leads); M-IND over-provisioning relative to demand and M-BU's extra
    over-provisioning (``over_rel``, same medians)."""
    rt = load(
        "phase4_route_table",
        [
            "set",
            "dataset",
            "metric",
            "model",
            "method",
            "policy",
            "split",
            "level",
            "lead",
            "scenario",
            "cost_norm",
            "viol",
            "over_rel",
        ],
    )
    rt = rt[
        (rt.set == "primary")
        & (rt.split == "test")
        & (rt.model != "static")
        & (rt.scenario == PRIMARY)
        & (rt.level != "machine")
    ]
    for c in ("dataset", "metric", "model", "method", "policy", "level"):
        rt[c] = rt[c].astype(str)
    w = rt.pivot_table(
        index=["dataset", "metric", "level", "lead", "model", "method"],
        columns="policy",
        values=["cost_norm", "viol", "over_rel"],
    ).reset_index()
    w.columns = ["_".join(x).strip("_") for x in w.columns]
    w["rel"] = w.cost_norm_m_bu / w.cost_norm_m_ind - 1
    w["extra_over"] = w.over_rel_m_bu - w.over_rel_m_ind
    g = (
        w.groupby(["dataset", "metric", "level"])
        .agg(
            mbu_viol=("viol_m_bu", "median"),
            mind_viol=("viol_m_ind", "median"),
            mbu_vs_mind=("rel", "median"),
            mind_over_rel=("over_rel_m_ind", "median"),
            mbu_extra_over=("extra_over", "median"),
        )
        .reset_index()
    )
    q = rs[rs.q == 0.95]
    r = (
        q.groupby(["dataset", "metric", "parent_level"])
        .agg(
            ratio_bottom=("ratio_bottom_median", "median"),
            ratio_bottom_lo=("ratio_bottom_median", "min"),
            ratio_bottom_hi=("ratio_bottom_median", "max"),
            ratio_child=("ratio_child_median", "median"),
            coverage_parent_own=("coverage_parent_own", "median"),
            coverage_sum_children=("coverage_sum_children", "median"),
        )
        .reset_index()
        .rename(columns={"parent_level": "level"})
    )
    return r.merge(g, on=["dataset", "metric", "level"])
