"""Post-hoc, descriptive analyses from stored outputs (AINA revision, D-058). Nothing here fits a
model or forecasts; every input is a stored evaluation table (``artifacts/eval``) or a stored
decision partition (``artifacts/decision``). None of these results is confirmatory.

Conventions (same as the registered selector, prereg v1.3 F4):
* a candidate's cost per fold is the seed-averaged, level-equal mean of the normalised cost;
* per-level violation rates are the stored level values (mean over the level's nodes);
* a comparison over a cell is made on fold means of test cost, then summarised over leads.
"""

from __future__ import annotations

from pathlib import Path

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
    tol: float = 0.0,
) -> pd.DataFrame:
    """Per cell × fold: among candidates whose VALIDATION violation rate is ≤ τ at every
    required level (default: every level; ``PARENTS``: parent levels only), the one with the
    lowest validation cost (feasible: rate ≤ τ + ``tol``); if none is feasible, the candidate
    with the lowest maximum validation violation rate over the required levels (ties:
    validation cost)."""
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    d = c.merge(vv, on=k, how="inner")
    lev = [x for x in ("machine", "domain", "cluster") if x in d.columns]
    if levels_req is not None:
        lev = [x for x in lev if x in levels_req]
    d["vmax"] = d[lev].max(axis=1, skipna=True)
    d["feasible"] = (d[lev].le(d.target + tol, axis=0) | d[lev].isna()).all(axis=1)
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
    """Compute A1–A11, N1 and N2 from stored outputs and write CSVs to ``artifacts/revision``."""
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
    res.update(run_round2(lv, c, sel))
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


# ------------------------------------------------------------------- N2 confirmatory C4.1 path


def origin_counts() -> pd.DataFrame:
    """Number of test origins per dataset × metric × fold × lead (the same in every scenario:
    the test block does not depend on the margin level), from the stored primary-scenario
    origin series of each dataset's persistence partitions."""
    import pyarrow.compute as pc
    import pyarrow.dataset as pds

    from decision_aware.eval import phase4

    inv = phase4.inventory()
    sel = inv[(inv.model == "persistence") & inv.primary & inv.present & (inv.seed == 0)]
    rows = []
    for _, r in sel.iterrows():
        f = (pc.field("scenario") == PRIMARY) & (pc.field("split") == "test")
        f = f & (pc.field("method") == "independent") & (pc.field("policy") == "m_ind")
        t = pds.dataset(str(Path(r.dir) / "origin.parquet"), format="parquet").to_table(
            filter=f & (pc.field("level") == "cluster"), columns=["lead", "origin_idx"]
        )
        d = t.to_pandas().groupby("lead").origin_idx.nunique().rename("n_origins").reset_index()
        rows.append(d.assign(dataset=r.dataset, metric=r.metric, fold=int(r.fold)))
    return pd.concat(rows, ignore_index=True)


def c41_rel_weighted(lv: pd.DataFrame, oc: pd.DataFrame, scen: list[str]) -> pd.DataFrame:
    """F-DEC1 / F-DEC3 relative effects with the confirmatory weighting: per route, the
    test-origin-weighted mean over folds of the seed-averaged fold cost (= the pooled per-origin
    mean of ``phase4.statistics``), routes missing in any fold dropped; parent levels."""
    x = lv[(lv.split == "test") & lv.scenario.isin(scen) & (lv.level != "machine")
           & (lv.model != "static")]  # fmt: skip
    k = ["dataset", "metric", "scenario", "level", "lead", "model", "method", "policy"]
    f = x.groupby([*k, "fold"], as_index=False, observed=True).cost_norm.mean()
    f = f.merge(oc, on=["dataset", "metric", "fold", "lead"])
    nf = f.groupby(["dataset", "metric"]).fold.transform("nunique")
    full = f.groupby(k).fold.transform("count") == nf
    f = f[full & f.cost_norm.notna()]
    f["w"] = f.cost_norm * f.n_origins
    g = f.groupby(k, as_index=False)[["w", "n_origins"]].sum()
    g["cost"] = g.w / g.n_origins
    kk = [c for c in k if c not in ("model", "method", "policy")]
    w = g.pivot_table(index=[*kk, "model", "method"], columns="policy", values="cost").reset_index()
    pol = pd.concat([w.assign(policy=p, rel=w[p] / w.m_ind - 1, family="F-DEC1")
                     for p in ("m_bu", "m_td")])  # fmt: skip
    mi = w.pivot_table(index=[*kk, "model"], columns="method", values="m_ind")
    rec = pd.concat([(mi[m] / mi.independent - 1).rename("rel").reset_index()
                     .assign(method=m, policy="m_ind", family="F-DEC3")
                     for m in ("bu", "mint_shrink") if m in mi])  # fmt: skip
    cols = [*kk, "family", "model", "method", "policy", "rel"]
    return pd.concat([pol[cols], rec[cols]], ignore_index=True).dropna(subset=["rel"])


# ------------------------------------------------------- N1 median-over-nodes violation rates


def _node_viol_one(d: str, qidx: tuple[int, ...]) -> pd.DataFrame:
    import pyarrow.compute as pc
    import pyarrow.dataset as pds

    t = pds.dataset(str(Path(d) / "nodes.parquet"), format="parquet").to_table(
        filter=pc.field("qidx").isin(list(qidx)),
        columns=["split", "lead", "method", "policy", "qidx", "node", "level", "viol", "n"],
    )
    x = t.to_pandas()
    for c in ("split", "method", "policy", "level"):
        x[c] = x[c].astype(str)
    x["rate"] = x.viol / x.n
    return x.drop(columns=["viol", "n"])


def node_viol(qidx: tuple[int, ...] = (0, 1)) -> pd.DataFrame:
    """Per route × fold × lead × level × SLA quantile and split: the MEDIAN over the level's
    nodes of the per-node violation rate (seed-averaged per node), next to the MEAN over nodes
    (the stored per-level convention). Phase 4 policies and statics, primary set; PCR(λ*) has no
    stored per-node validation counts (``pcr/*/nodes.parquet`` holds the test split only)."""
    from joblib import Parallel, delayed

    from decision_aware.eval import phase4

    inv = phase4.inventory()
    sel = inv[inv.primary & inv.present].reset_index(drop=True)
    parts = Parallel(n_jobs=8)(delayed(_node_viol_one)(r.dir, qidx) for r in sel.itertuples())
    out = []
    keys = ["dataset", "metric", "model", "fold"]
    for (ds, m, mo, f), idx in sel.groupby(keys).groups.items():
        x = pd.concat([parts[i] for i in idx], ignore_index=True)
        k = ["split", "lead", "method", "policy", "qidx", "level", "node"]
        x = x.groupby(k, as_index=False, observed=True).rate.mean()
        g = x.groupby(k[:-1], as_index=False, observed=True).rate
        y = g.median().rename(columns={"rate": "viol_med"})
        y["viol_mean"] = g.mean().rate.to_numpy()
        out.append(y.assign(dataset=ds, metric=m, model=mo, fold=int(f)))
    return pd.concat(out, ignore_index=True)


DELTAS = (0.0, 0.01, 0.02)
VARIANTS = {"all": None, "parents": PARENTS}


def viol_wide_med(nv: pd.DataFrame, lv: pd.DataFrame, split: str) -> pd.DataFrame:
    """As ``viol_wide`` but with the MEDIAN over nodes for Phase 4 policies and statics (SLA
    scenarios). PCR(λ*) keeps the stored mean over nodes (no per-node validation counts)."""
    from decision_aware.decision import core

    q = {s.sid: s.qidx for s in core.scenarios() if s.sid in SLA}
    x = nv[(nv.split == split) & nv.qidx.isin(set(q.values()))]
    x = pd.concat([x[x.qidx == qi].assign(scenario=sid) for sid, qi in q.items()])
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    w = x.pivot_table(index=k, columns="level", values="viol_med").reset_index()
    w = w.rename_axis(columns=None)
    w["target"] = w.scenario.map({sid: float(core.TARGET_VIOL[qi]) for sid, qi in q.items()})
    pcr = viol_wide(lv[lv.policy == "pcr"], split)
    pcr = pcr[pcr.scenario.isin(SLA)]
    return pd.concat([w, pcr[w.columns]], ignore_index=True)


def n1_choices(c: pd.DataFrame, vv: pd.DataFrame) -> pd.DataFrame:
    cs = c[c.scenario.isin(SLA)]
    out = []
    for var, req in VARIANTS.items():
        for d in DELTAS:
            who = f"sla_{var}_d{round(100 * d)}"
            out.append(sel_sla(cs, vv, req, who=who, tol=d).assign(variant=var, delta=d))
    return pd.concat(out, ignore_index=True)


def n1_comparator_pass(sel: pd.DataFrame, vv: pd.DataFrame) -> pd.DataFrame:
    """Validation violation rate (median over nodes) of the selector, c1 and c2 per level, and
    whether each fold × lead choice passes each rule (variant × δ); SLA scenarios."""
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    s = sel[
        sel.who.isin(["selector", "c1_acc_mint_bu", "c2_acc_ind_mind"]) & sel.scenario.isin(SLA)
    ]
    d = s[[*k, "who"]].merge(vv, on=k, how="left")
    lev = [x for x in ("machine", "domain", "cluster") if x in d.columns]
    rows = []
    for var, req in VARIANTS.items():
        lv_ = [x for x in lev if req is None or x in req]
        for dl in DELTAS:
            ok = (d[lv_].le(d.target + dl, axis=0) | d[lv_].isna()).all(axis=1)
            rows.append(d.assign(variant=var, delta=dl, passes=ok))
    return pd.concat(rows, ignore_index=True)


def c41_table(rel: pd.DataFrame) -> pd.DataFrame:
    """``phase4_check2.coherent_c41`` per scenario: median |rel| of F-DEC1 over coherent routes
    (every method except independent) against median |rel| of F-DEC3, per lead cell."""
    k = ["dataset", "metric", "scenario", "level", "lead"]
    pol = rel[(rel.family == "F-DEC1") & (rel.method != "independent")]
    a = pol.groupby(k).rel.apply(lambda r: 100 * r.abs().median()).rename("policy_coherent")
    b = rel[rel.family == "F-DEC3"].groupby(k).rel.apply(lambda r: 100 * r.abs().median())
    x = pd.concat([a, b.rename("recon")], axis=1).reset_index()
    x["policy_larger_coherent"] = x.policy_coherent > x.recon
    return x


def c41_check(rel: pd.DataFrame) -> float:
    """Largest |difference| between the primary-scenario relative effects and the stored
    confirmatory DM table (``phase4_dm``, F-DEC1 / F-DEC3, parent levels)."""
    dm = load("phase4_dm")
    dm = dm[(dm.set == "primary") & (dm.level != "machine") & dm.family.isin(["F-DEC1", "F-DEC3"])]
    k = ["dataset", "metric", "level", "lead", "family", "model", "method", "policy"]
    for c in k:
        if c != "lead":
            dm[c] = dm[c].astype(str)
    p = rel[rel.scenario == PRIMARY]
    m = p.merge(dm[[*k, "rel"]], on=k, suffixes=("", "_dm"))
    if len(m) != len(dm) or len(m) != len(p):
        raise RuntimeError(f"C4.1 path: {len(m)} matched of {len(p)} / {len(dm)}")
    return float((m.rel - m.rel_dm).abs().max())


def margin_by_scenario(rt_over: pd.DataFrame) -> pd.DataFrame:
    """M-IND over-provisioning relative to demand and M-BU's extra over-provisioning (pp), D2
    parent levels, test: median over routes and leads per scenario (stored ``over_rel``)."""
    x = rt_over[(rt_over.model != "static") & (rt_over.level != "machine")]
    k = ["dataset", "metric", "level", "lead", "scenario", "model", "method"]
    w = x.pivot_table(index=k, columns="policy", values="over_rel").reset_index()
    w["mbu_extra_over"] = w.m_bu - w.m_ind
    return (
        w.groupby(["dataset", "scenario"])[["m_ind", "mbu_extra_over"]]
        .median()
        .rename(columns={"m_ind": "mind_over_rel"})
        .reset_index()
    )


def d1_disk(ch: pd.DataFrame, sel: pd.DataFrame, c: pd.DataFrame, vv: pd.DataFrame) -> dict:
    """N1 item 4: D1 disk, primary scenario. Per fold × lead test cost of each sel-SLA variant
    and of the selector / c1, and per fold the share of forecast routes meeting τ at the cluster
    on validation and the validation cost of the static profiles."""
    f = (c.dataset == "timetrack") & (c.metric == "disk") & (c.scenario == PRIMARY)
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    d = c[f].merge(vv, on=k)
    d["feasible_cluster"] = d.cluster <= d.target
    dyn = d[d.model != "static"]
    folds = dyn.groupby("fold").agg(
        feasible_share=("feasible_cluster", "mean"), median_cluster_viol=("cluster", "median")
    )
    folds = folds.join(
        dyn[dyn.feasible_cluster].groupby("fold").val.min().rename("cheapest_feasible_val")
    )
    st = d[d.model == "static"].pivot_table(index="fold", columns="method", values="val")
    folds = folds.join(st.add_suffix("_val")).reset_index()
    fs = (sel.dataset == "timetrack") & (sel.metric == "disk") & (sel.scenario == PRIMARY)
    ref = sel[fs & sel.who.isin(["selector", "c1_acc_mint_bu"])]
    ref = ref.pivot_table(index=["lead", "fold"], columns="who", values="test").reset_index()
    fc = (ch.dataset == "timetrack") & (ch.metric == "disk") & (ch.scenario == PRIMARY)
    cells = ch[fc].merge(ref, on=["lead", "fold"])
    return {"n1_d1disk_folds": folds, "n1_d1disk_cells": cells}


def n1_d1disk_summary(cells: pd.DataFrame, out_folds: tuple[int, ...]) -> pd.DataFrame:
    """Relative cost per lead (fold mean ratio, as ``rel_table``), its median over leads, the
    same without ``out_folds``, and the fold median per lead."""
    rows = []
    for (who, lead), g in cells.groupby(["who", "lead"]):
        for b in ("selector", "c1_acc_mint_bu"):
            w = g[~g.fold.isin(out_folds)]
            rows.append({"who": who, "lead": lead, "b": b,
                         "rel_fold_mean": g.test.mean() / g[b].mean() - 1,
                         "rel_without_outlier_folds": w.test.mean() / w[b].mean() - 1,
                         "rel_fold_median": (g.test / g[b] - 1).median()})  # fmt: skip
    return pd.DataFrame(rows)


N1_OUTLIER_FOLDS = (2, 6, 8)


def n1_test_viol_nodes(ch: pd.DataFrame, sel: pd.DataFrame, nv: pd.DataFrame) -> pd.DataFrame:
    """Test violation rate per level of the strict SLA selector (all levels, δ = 0), c1 and c2:
    MEDIAN and MEAN over the level's nodes, fold mean per lead, then median / min / max over
    leads (SLA scenarios). Routes without per-node counts (PCR) are left out of both."""
    from decision_aware.decision import core

    q = {s.sid: s.qidx for s in core.scenarios() if s.sid in SLA}
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    who = ["c1_acc_mint_bu", "c2_acc_ind_mind"]
    a = pd.concat([ch[ch.who == "sla_all_d0"][[*k, "who"]],
                   sel[sel.who.isin(who) & sel.scenario.isin(SLA)][[*k, "who"]]])  # fmt: skip
    a = a.assign(qidx=a.scenario.map(q))
    t = nv[nv.split == "test"]
    m = a.merge(t, on=[*[c for c in k if c != "scenario"], "qidx"], how="inner")
    out = []
    for stat in ("viol_med", "viol_mean"):
        r = _lead_then_cell(m, stat, ["dataset", "metric", "scenario", "who", "level"])
        out.append(r.assign(stat="median_over_nodes" if stat == "viol_med" else "mean_over_nodes"))
    return pd.concat(out, ignore_index=True)


def run_round2(lv: pd.DataFrame, c: pd.DataFrame, sel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """N1 (SLA-feasible selector with tolerance, median over nodes) and N2 (C4.1 by the
    confirmatory estimator in every cost-matched scenario)."""
    nv = node_viol()
    vv, vt = viol_wide_med(nv, lv, "val"), viol_wide_med(nv, lv, "test")
    ch = n1_choices(c, vv)
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy"]
    cols = [*k, "val", "test", "who"]
    base = sel[sel.who.isin(["selector", "c1_acc_mint_bu", "c2_acc_ind_mind"])][cols]
    allc = pd.concat([base[base.scenario.isin(SLA)], ch[cols]], ignore_index=True)
    pairs = [(w, b) for w in sorted(ch.who.unique())
             for b in ("c1_acc_mint_bu", "c2_acc_ind_mind", "selector")]  # fmt: skip
    tv = ch.merge(vt, on=k, how="left")
    lev = [x for x in ("machine", "domain", "cluster") if x in tv.columns]
    tl = tv.melt(id_vars=["dataset", "metric", "scenario", "who", "lead", "fold"],
                 value_vars=lev, var_name="level", value_name="viol").dropna()  # fmt: skip
    cp = n1_comparator_pass(sel, vv)
    cpl = cp.melt(id_vars=["dataset", "metric", "scenario", "who", "variant", "delta", "lead",
                           "fold", "passes"], value_vars=lev, var_name="level",
                  value_name="val_viol").dropna(subset=["val_viol"])  # fmt: skip
    summ = ch.groupby(["who", "variant", "delta", "dataset", "metric", "scenario"]).agg(
        n=("fallback", "size"), fallbacks=("fallback", "sum"),
        static_share=("policy", lambda s: float((s == "static").mean())),
    ).reset_index()  # fmt: skip
    dd = d1_disk(ch, sel, c, vv)
    # N2
    oc = origin_counts()
    rel = c41_rel_weighted(lv, oc, [PRIMARY, *CM])
    diff = c41_check(rel)
    t41 = c41_table(rel).assign(check_max_abs_diff_vs_phase4_dm=diff)
    rto = load("phase4_route_table", [*RT[:10], "over_rel"])
    rto = rto[(rto.set == "primary") & (rto.split == "test")]
    for col in ("dataset", "metric", "model", "method", "policy", "level", "scenario"):
        rto[col] = rto[col].astype(str)
    return {
        "n1_choices": ch,
        "n1_rel": rel_table(allc, pairs, SLA),
        "n1_test_viol": _lead_then_cell(
            tl, "viol", ["dataset", "metric", "scenario", "who", "level"]
        ),
        "n1_test_viol_nodes": n1_test_viol_nodes(ch, sel, nv),
        "n1_summary": summ,
        "n1_comparator_val_viol": _lead_then_cell(
            cpl[(cpl.variant == "all") & (cpl.delta == 0)],
            "val_viol",
            ["dataset", "metric", "scenario", "who", "level"],
        ),
        "n1_comparator_pass": cp.groupby(
            ["dataset", "metric", "scenario", "who", "variant", "delta"]
        )
        .passes.mean()
        .reset_index(),
        **dd,
        "n1_d1disk_rel": n1_d1disk_summary(dd["n1_d1disk_cells"], N1_OUTLIER_FOLDS),
        "n2_c41_rel": rel,
        "n2_c41_cells": t41,
        "n2_margin_by_scenario": margin_by_scenario(rto),
    }
