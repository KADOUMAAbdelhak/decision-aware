"""Phase 4 evaluation (RQ-B, thesis RQ3; prereg v1.2 E8–E13). Reads the per-partition decision
outputs written by ``decision.runner``.

* Level tables: per partition, the stored over/under sums become, for each of the 12 scenarios,
  normalised cost (node cost / reactive cost, mean over valid nodes), absolute cost, violation
  rate, over-provisioning, negative and above-capacity reservations per level.
* Route table: mean over folds per seed, then mean ± std over seeds (as Phase 3).
* Statistics: F-DEC1–3 (DM-HLN + Holm + moving-block bootstrap CIs) and the MCS (10 %) over
  all routes and the static profiles, on per-origin normalised cost, primary scenario.
* Analyses C4.1–C4.9 and figures.
* D-036 sensitivity: M-TD under the registered allocation rule (store
  ``artifacts/decision_td_registered``) vs the amended positive-part rule, test split.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, NullFormatter
from scipy import stats as st

from decision_aware.decision import core
from decision_aware.decision.runner import decision_dir, max_lead, valid_nodes
from decision_aware.eval.cache import write_output
from decision_aware.eval.phase3 import PRACTICAL, block_bootstrap_rel, eval_dir
from decision_aware.eval.stats import block_length, dm_hln, holm, mcs
from decision_aware.models.completeness import expected_partitions
from decision_aware.models.registry import primary_variant
from decision_aware.models.store import V10
from decision_aware.reconcile.runner import hier_of
from decision_aware.settings import DOCS_FIGURES, data_paths

SCEN = {s.sid: s for s in core.scenarios()}
PRIMARY = core.PRIMARY
REACTIVE = ("persistence", "independent", "m_ind")
KEY = ["set", "dataset", "metric", "model", "method", "policy", "split", "level", "lead",
       "scenario"]  # fmt: skip
VALS = ["cost_norm", "cost_abs", "viol", "target", "over_abs", "over_rel", "neg", "n_res",
        "cap_above", "n_cap"]  # fmt: skip


# ------------------------------------------------------------------------------- inventory


def inventory() -> pd.DataFrame:
    rows = []
    exp = expected_partitions()
    folds = {(e["dataset"], e["metric"], e["fold"]) for e in exp}
    exp += [{"dataset": d, "metric": m, "model": "static", "variant": "none", "fold": f,
             "seed": 0} for d, m, f in sorted(folds)]  # fmt: skip
    for e in exp:
        d = decision_dir(e["dataset"], e["metric"], e["model"], e["variant"], e["fold"], e["seed"])
        mp = d / "manifest.json"
        man = json.loads(mp.read_text()) if mp.exists() else {}
        static = e["model"] == "static"
        prim = static or e["variant"] == primary_variant(e["model"], e["dataset"], e["metric"])
        rows.append({**{k: e[k] for k in ("dataset", "metric", "model", "variant", "fold",
                                          "seed")},
                     "present": man.get("status") == "ok", "primary": prim,
                     "sens_v10": static or e["variant"] == V10, "dir": str(d),
                     "seconds": man.get("seconds", np.nan),
                     "git_commit": man.get("git_commit"), "git_dirty": man.get("git_dirty"),
                     "max_res_incoh": max(man.get("max_reservation_incoherence", {0: 0}).values(),
                                          default=0.0)})  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- level tables


@lru_cache(maxsize=64)
def _ref_nodes(ds: str, metric: str, fold: int) -> pd.DataFrame:
    d = decision_dir(ds, metric, "persistence", V10, fold, 0)
    n = pd.read_parquet(d / "nodes.parquet")
    n = n[(n.method == "independent") & (n.policy == "m_ind")]
    return n[["split", "lead", "qidx", "node", "over", "under", "n"]].rename(
        columns={"over": "over_ref", "under": "under_ref", "n": "n_ref"}
    )


@lru_cache(maxsize=64)
def _valid(ds: str, metric: str, fold: int) -> pd.DataFrame:
    h = hier_of(ds, metric)
    leads = sorted(json.loads((data_paths().processed / ds / "splits.json").read_text())[
        "leads_steps"].values())  # fmt: skip
    return pd.concat([pd.DataFrame({"lead": h_, "node": np.arange(h.n),
                                    "scale_ok": valid_nodes(ds, metric, fold, h_)})
                      for h_ in leads])  # fmt: skip


def _cap(ds: str, metric: str) -> np.ndarray:
    from decision_aware.decision.runner import capacity

    return capacity(ds, metric)


def level_table(row: pd.Series) -> pd.DataFrame:
    """All scenarios × levels for one partition (fold and seed kept)."""
    ds, metric, fold = row.dataset, row.metric, int(row.fold)
    n = pd.read_parquet(Path(row.dir) / "nodes.parquet")
    for c in ("split", "method", "policy", "level"):
        n[c] = n[c].astype(str)
    n = n.merge(_ref_nodes(ds, metric, fold), on=["split", "lead", "qidx", "node"])
    n = n.merge(_valid(ds, metric, fold), on=["lead", "node"])
    cap = _cap(ds, metric)
    n["has_cap"] = np.isfinite(cap)[n.node.to_numpy()]
    out = []
    for sid, s in SCEN.items():
        g = n[n.qidx == s.qidx]
        c = (g.over + s.r * g.under) / g.n
        ref = (g.over_ref + s.r * g.under_ref) / g.n_ref
        ok = g.scale_ok & (ref > 0)
        d = pd.DataFrame({
            "split": g.split, "lead": g.lead, "method": g.method, "policy": g.policy,
            "level": g.level, "cost_norm": np.where(ok, c / ref.where(ref > 0, 1), np.nan),
            "cost_abs": c, "viol": g.viol / g.n, "over_abs": g.over / g.n,
            "over_rel": np.where(g.absy > 0, g.over / g.absy, np.nan), "neg": g.neg,
            "n_res": g.n, "cap_above": np.where(g.has_cap, g.cap, 0.0),
            "n_cap": np.where(g.has_cap, g.n, 0.0),
        })  # fmt: skip
        agg = d.groupby(["split", "lead", "method", "policy", "level"], as_index=False).agg(
            cost_norm=("cost_norm", "mean"), cost_abs=("cost_abs", "mean"),
            viol=("viol", "mean"), over_abs=("over_abs", "mean"), over_rel=("over_rel", "mean"),
            neg=("neg", "sum"), n_res=("n_res", "sum"), cap_above=("cap_above", "sum"),
            n_cap=("n_cap", "sum"),
        )  # fmt: skip
        agg["scenario"] = sid
        agg["target"] = core.TARGET_VIOL[s.qidx]
        out.append(agg)
    t = pd.concat(out, ignore_index=True)
    return t.assign(dataset=ds, metric=metric, model=row.model, variant=row.variant, fold=fold,
                    seed=int(row.seed))  # fmt: skip


def tag_sets(df: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    keys = ["dataset", "metric", "model", "variant"]
    flags = inv[[*keys, "primary", "sens_v10"]].drop_duplicates()
    d = df.merge(flags, on=keys)
    out = [d[d.primary].assign(set="primary"), d[d.sens_v10].assign(set="v1.0")]
    return pd.concat(out, ignore_index=True).drop(columns=["primary", "sens_v10"])


def route_table(lv: pd.DataFrame) -> pd.DataFrame:
    """Mean over folds per seed, then mean (and seed std of cost_norm) over seeds."""
    num = [c for c in VALS if c in lv]
    fm = lv.groupby([*KEY, "seed"], as_index=False, observed=True)[num].mean()
    g = fm.groupby(KEY, observed=True)
    t = g[num].mean().join(g["cost_norm"].std().rename("cost_norm_seed_std"))
    t = t.join(g.size().rename("n_seeds")).reset_index()
    t["cap_share"] = np.where(t.n_cap > 0, t.cap_above / t.n_cap, np.nan)
    t["neg_share"] = t.neg / t.n_res
    return t


def equal_level(t: pd.DataFrame, col: str = "cost_norm") -> pd.DataFrame:
    """Equal-weight mean over levels (E9)."""
    k = [c for c in KEY if c != "level"]
    return t.groupby(k, as_index=False, observed=True)[col].mean()


# ----------------------------------------------------------------------- origin series


def origin_series(inv: pd.DataFrame, ds: str, metric: str, sset: str) -> pd.DataFrame:
    """Seed-averaged per-origin normalised cost for one dataset × metric and set (primary
    scenario; test, and validation for the block lengths)."""
    import pyarrow.compute as pc
    import pyarrow.dataset as pds

    flag = "primary" if sset == "primary" else "sens_v10"
    sel = inv[inv[flag] & inv.present & (inv.dataset == ds) & (inv.metric == metric)]
    parts = []
    for _, r in sel.iterrows():
        tab = pds.dataset(str(Path(r.dir) / "origin.parquet"), format="parquet").to_table(
            filter=pc.field("scenario") == PRIMARY,
            columns=["split", "lead", "method", "policy", "level", "origin_idx", "cost"],
        )
        d = tab.to_pandas()
        for c in ("split", "method", "policy", "level"):
            d[c] = d[c].astype(str)
        parts.append(d.assign(model=r.model, fold=int(r.fold), seed=int(r.seed)))
    d = pd.concat(parts, ignore_index=True)
    k = ["model", "method", "policy", "split", "level", "lead", "fold", "origin_idx"]
    d = d.groupby(k, as_index=False, observed=True)["cost"].mean()
    d["route"] = d.model + "|" + d.method + "|" + d.policy
    return d.assign(set=sset, dataset=ds, metric=metric)


# -------------------------------------------------------------------------- best routes


def best_val_mase(p3_route: pd.DataFrame) -> pd.DataFrame:
    """F-DEC2: per base model × dataset × metric × lead × set, the method with the lowest
    validation MASE (cross-fitted, equal level weights)."""
    v = p3_route[p3_route.split == "val"]
    v = v.groupby(["set", "dataset", "metric", "model", "method", "lead"], as_index=False)[
        "mase"].mean()  # fmt: skip
    i = v.groupby(["set", "dataset", "metric", "model", "lead"])["mase"].idxmin()
    return v.loc[i, ["set", "dataset", "metric", "model", "lead", "method"]].rename(
        columns={"method": "best_method"}
    )


# ---------------------------------------------------------------------------- statistics


def statistics(os_: pd.DataFrame, best: pd.DataFrame, H: int, with_mcs: bool) -> dict:
    dm_rows, mcs_rows, blocks = [], [], []
    for (sset, ds, m, lvl, h), g in os_.groupby(["set", "dataset", "metric", "level", "lead"]):
        test = g[g.split == "test"].pivot_table(index=["fold", "origin_idx"], columns="route",
                                                values="cost", observed=True)  # fmt: skip
        test = test.dropna(axis=1, how="any").sort_index()
        val = g[g.split == "val"].pivot_table(index=["fold", "origin_idx"], columns="route",
                                              values="cost", observed=True)  # fmt: skip
        val = val.dropna(axis=1, how="any").sort_index()
        ref = "|".join(REACTIVE)
        diffs = [(val[c] - val[ref]).to_numpy() for c in val if c != ref and ref in val]
        b = block_length(diffs, floor=H)
        blocks.append({"set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                       "block": b, "n_test": len(test), "n_val": len(val),
                       "n_routes": test.shape[1]})  # fmt: skip
        cols = set(test)
        models = sorted({c.split("|")[0] for c in cols} - {"static"})
        pairs = []  # (family, family_key, a, ref)
        for mod in models:
            meths = sorted({c.split("|")[1] for c in cols if c.startswith(mod + "|")})
            for me in meths:
                r0 = f"{mod}|{me}|m_ind"
                for pol in ("m_bu", "m_td"):
                    a = f"{mod}|{me}|{pol}"
                    if a in cols and r0 in cols:
                        pairs.append(("F-DEC1", mod, a, r0))
            r0 = f"{mod}|independent|m_ind"
            for me in ("mint_shrink", "bu"):
                a = f"{mod}|{me}|m_ind"
                if a in cols and r0 in cols:
                    pairs.append(("F-DEC3", "all", a, r0))
            bm = best[(best.set == sset) & (best.dataset == ds) & (best.metric == m)
                      & (best.model == mod) & (best.lead == h)]  # fmt: skip
            if len(bm):
                me = bm.best_method.iloc[0]
                for pol in ("m_td", "m_bu"):
                    a = f"{mod}|{me}|{pol}"
                    for sname in core.STATIC:
                        r0 = f"static|{sname}|static"
                        if a in cols and r0 in cols:
                            pairs.append(("F-DEC2", "all", a, r0))
        if pairs:
            A = np.column_stack([test[p[2]].to_numpy() for p in pairs])
            R = np.column_stack([test[p[3]].to_numpy() for p in pairs])
            ci = block_bootstrap_rel(A, R, b)
            for k, (fam, fkey, a, r0) in enumerate(pairs):
                s, p = dm_hln((test[a] - test[r0]).to_numpy(), int(h))
                ma, mo, po = a.split("|")
                dm_rows.append({
                    "set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                    "family": fam, "family_key": fkey, "model": ma, "method": mo,
                    "policy": po, "reference": r0,
                    "rel": float(test[a].mean() / test[r0].mean() - 1),
                    "ci_lo": ci[0, k], "ci_hi": ci[1, k], "dm": s, "p": p,
                })  # fmt: skip
        if with_mcs:
            inc, pv = mcs_dedup(test, b)
            for c in test:
                mo, me, po = c.split("|")
                mcs_rows.append({"set": sset, "dataset": ds, "metric": m, "level": lvl,
                                 "lead": h, "model": mo, "method": me, "policy": po,
                                 "in_mcs": c in inc, "mcs_p": float(pv.get(c, np.nan)),
                                 "mean_cost": float(test[c].mean()),
                                 "n_routes": test.shape[1]})  # fmt: skip
    dm = pd.DataFrame(dm_rows)
    if len(dm):
        dm["p_holm"] = np.nan
        fk = ["set", "dataset", "metric", "level", "lead", "family", "family_key"]
        for _, idx in dm.groupby(fk).groups.items():
            dm.loc[idx, "p_holm"] = holm(dm.loc[idx, "p"]).to_numpy()
        dm["significant"] = dm.p_holm < 0.05
        dm["practical"] = dm.rel.abs() > PRACTICAL
    return {"dm": dm, "mcs": pd.DataFrame(mcs_rows), "blocks": pd.DataFrame(blocks)}


def mcs_dedup(W: pd.DataFrame, block: int) -> tuple[list[str], pd.Series]:
    """MCS on the distinct loss series: routes with identical per-origin series (e.g. M-BU and
    M-IND at the bottom level, or BU and independent there) would give zero-variance
    differentials; the MCS runs on one representative and every twin shares its result (D-035)."""
    groups: dict[bytes, list[str]] = {}
    for c in W.columns:
        groups.setdefault(np.ascontiguousarray(W[c].to_numpy()).tobytes(), []).append(c)
    reps = [g[0] for g in groups.values()]
    inc, pv = mcs(W[reps], block=block)
    inc_all, pv_all = [], {}
    for g in groups.values():
        for c in g:
            pv_all[c] = float(pv.get(g[0], np.nan))
            if g[0] in inc:
                inc_all.append(c)
    return inc_all, pd.Series(pv_all)


# ----------------------------------------------------------------- agreement (RQ-B, E12)


def agreement(t: pd.DataFrame, p3_route: pd.DataFrame) -> pd.DataFrame:
    """Kendall τ-b between the (model × method) ranking by test MASE and by test normalised
    cost, per policy, dataset × metric × level × lead × scenario; and whether the best-MASE
    (model, method) differs from the best-cost (model, method, policy)."""
    acc = p3_route[p3_route.split == "test"][
        ["set", "dataset", "metric", "model", "method", "level", "lead", "mase"]
    ]
    dec = t[(t.split == "test") & (t.model != "static")]
    j = dec.merge(acc, on=["set", "dataset", "metric", "model", "method", "level", "lead"])
    rows = []
    for (sset, ds, m, lvl, h, sc), g in j.groupby(
        ["set", "dataset", "metric", "level", "lead", "scenario"], observed=True
    ):
        bm = g.loc[g.mase.idxmin()]
        bc = g.loc[g.cost_norm.idxmin()]
        for pol, gp in g.groupby("policy", observed=True):
            tau, p = st.kendalltau(gp.mase, gp.cost_norm, variant="b")
            rows.append({"set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                         "scenario": sc, "policy": pol, "tau": tau, "p": p,
                         "n_routes": len(gp),
                         "best_mase_route": f"{bm.model}|{bm.method}",
                         "best_cost_route": f"{bc.model}|{bc.method}|{bc.policy}",
                         "differ": (bm.model, bm.method) != (bc.model, bc.method)})  # fmt: skip
    return pd.DataFrame(rows)


def agreement_ci(os_: pd.DataFrame, p3_origin: pd.DataFrame, block: pd.DataFrame,
                 reps: int = 199) -> pd.DataFrame:  # fmt: skip
    """Moving-block bootstrap CI of τ-b (primary scenario, M-IND and M-TD), resampling test
    origins jointly for the MASE losses and the normalised costs."""
    rows = []
    for (ds, m, lvl, h), g in os_[(os_.split == "test") & (os_.set == "primary")].groupby(
        ["dataset", "metric", "level", "lead"]
    ):
        pl = p3_origin[(p3_origin.dataset == ds) & (p3_origin.metric == m)
                       & (p3_origin.level == lvl) & (p3_origin.lead == h)]  # fmt: skip
        L = pl.pivot_table(index=["fold", "origin_idx"], columns="route", values="loss")
        b = int(block[(block.dataset == ds) & (block.metric == m) & (block.level == lvl)
                      & (block.lead == h) & (block.set == "primary")].block.iloc[0])  # fmt: skip
        for pol in ("m_ind", "m_td"):
            gp = g[(g.policy == pol) & (g.model != "static")]
            C = gp.pivot_table(index=["fold", "origin_idx"], columns="route", values="cost")
            C.columns = ["|".join(c.split("|")[:2]) for c in C.columns]
            cols = sorted(set(C.columns) & set(L.columns))
            idx = C.index.intersection(L.index)
            if len(cols) < 4 or len(idx) < 50:
                continue
            Cm, Lm = C.loc[idx, cols].to_numpy(), L.loc[idx, cols].to_numpy()
            ok = np.isfinite(Cm).all(axis=1) & np.isfinite(Lm).all(axis=1)
            Cm, Lm = Cm[ok], Lm[ok]
            T = len(Cm)
            bb = max(1, min(b, T))
            nb = int(np.ceil(T / bb))
            rng = np.random.default_rng(0)
            cc = np.vstack([np.zeros((1, Cm.shape[1])), np.cumsum(Cm, 0)])
            cl = np.vstack([np.zeros((1, Lm.shape[1])), np.cumsum(Lm, 0)])
            taus = []
            for _ in range(reps):
                s0 = rng.integers(0, T - bb + 1, size=nb)
                sc_ = (cc[s0 + bb] - cc[s0]).sum(0)
                sl_ = (cl[s0 + bb] - cl[s0]).sum(0)
                taus.append(st.kendalltau(sl_, sc_, variant="b")[0])
            tau0 = st.kendalltau(Lm.mean(0), Cm.mean(0), variant="b")[0]
            lo, hi = np.nanpercentile(taus, [2.5, 97.5])
            rows.append({"dataset": ds, "metric": m, "level": lvl, "lead": h, "policy": pol,
                         "tau_origin_mean": tau0, "ci_lo": lo, "ci_hi": hi,
                         "n_routes": len(cols), "n_origins": T, "block": bb})  # fmt: skip
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------ analyses


def parents_table(inv: pd.DataFrame) -> pd.DataFrame:
    """C4.2/C4.3: reservation conflict (M-IND) and pooling gap per parent level, mean over
    parents, folds and seeds (primary set)."""
    parts = []
    for _, r in inv[inv.primary & inv.present & (inv.model != "static")].iterrows():
        p = pd.read_parquet(Path(r.dir) / "parents.parquet")
        p = p[p.policy == "m_ind"]
        for c in ("split", "method", "policy", "level"):
            p[c] = p[c].astype(str)
        p["conf_abs"] = p.conf_sum / p.n
        p["conf_rel"] = p.conf_sum / p.absR_sum
        p["gap_rel"] = p.gap_sum / p.absy_sum
        p["gap_abs"] = p.gap_sum / p.n
        g = p.groupby(["split", "lead", "method", "qidx", "level"], as_index=False)[
            ["conf_abs", "conf_rel", "gap_rel", "gap_abs"]].mean()  # fmt: skip
        parts.append(g.assign(dataset=r.dataset, metric=r.metric, model=r.model,
                              fold=int(r.fold), seed=int(r.seed)))  # fmt: skip
    d = pd.concat(parts, ignore_index=True)
    k = ["dataset", "metric", "model", "method", "split", "level", "lead", "qidx"]
    d = d.groupby([*k, "seed"], as_index=False)[["conf_abs", "conf_rel", "gap_rel", "gap_abs"]
                                                ].mean()  # fmt: skip
    return d.groupby(k, as_index=False)[["conf_abs", "conf_rel", "gap_rel", "gap_abs"]].mean()


def incoherence_gain() -> pd.DataFrame:
    """C4.6 (exploratory, E2): validation incoherence of the independent forecasts vs the
    Phase 3 test rel of BU and MinT-shrink, per dataset × metric × parent level × base model
    × lead (primary set)."""
    e = eval_dir()
    coh = pd.read_parquet(e / "phase3_coherence.parquet")
    rel = pd.read_parquet(e / "phase3_rel.parquet")
    c = coh[(coh.set == "primary") & (coh.method == "independent") & (coh.split == "val")]
    c = c[["dataset", "metric", "model", "level", "lead", "coh_rel"]]
    r = rel[(rel.set == "primary") & (rel.split == "test") & rel.method.isin(["bu", "mint_shrink"])]
    r = r.pivot_table(index=["dataset", "metric", "model", "level", "lead"], columns="method",
                      values="rel").reset_index()  # fmt: skip
    return c.merge(r, on=["dataset", "metric", "model", "level", "lead"])


def scenario_directions(t: pd.DataFrame, dm1: pd.DataFrame) -> pd.DataFrame:
    """Direction of each headline contrast in every scenario (E8 ≥ 75 % rule): median over
    base models × methods × leads of the relative normalised-cost difference, per dataset ×
    metric × level (test, primary set)."""
    tt = t[(t.set == "primary") & (t.split == "test")]
    key = ["dataset", "metric", "model", "method", "level", "lead", "scenario"]
    pv = tt.pivot_table(index=key, columns="policy", values="cost_norm").reset_index()
    rows = []

    def add(name, df, col):
        for (ds, m, lvl, sc), g in df.groupby(["dataset", "metric", "level", "scenario"]):
            rows.append({"claim": name, "dataset": ds, "metric": m, "level": lvl,
                         "scenario": sc, "median_rel": float(np.nanmedian(g[col]))})  # fmt: skip

    d = pv[pv.model != "static"].copy()
    d["td_vs_ind"] = d.m_td / d.m_ind - 1
    d["bu_vs_ind"] = d.m_bu / d.m_ind - 1
    d["td_vs_bu"] = d.m_td / d.m_bu - 1
    add("M-TD vs M-IND", d, "td_vs_ind")
    add("M-BU vs M-IND", d, "bu_vs_ind")
    add("M-TD vs M-BU", d, "td_vs_bu")
    mi = tt[(tt.policy == "m_ind") & (tt.model != "static")].pivot_table(
        index=["dataset", "metric", "model", "level", "lead", "scenario"], columns="method",
        values="cost_norm").reset_index()  # fmt: skip
    for me in ("bu", "mint_shrink"):
        mi[f"{me}_vs_ind"] = mi[me] / mi["independent"] - 1
        add(f"{me} vs independent (M-IND)", mi, f"{me}_vs_ind")
    st_ = tt[tt.model == "static"].pivot_table(
        index=["dataset", "metric", "level", "lead", "scenario"], columns="method",
        values="cost_norm")  # fmt: skip
    dyn = tt[(tt.model != "static") & tt.policy.isin(["m_td", "m_bu"])]
    best = dyn.groupby(["dataset", "metric", "level", "lead", "scenario"])["cost_norm"].min()
    for sname in core.STATIC:
        x = (best / st_[sname] - 1).rename("r").reset_index()
        add(f"best dynamic (M-TD/M-BU) vs {sname}", x, "r")
    d = pd.DataFrame(rows)
    prim = d[d.scenario == PRIMARY][["claim", "dataset", "metric", "level", "median_rel"]]
    d = d.merge(prim.rename(columns={"median_rel": "primary_rel"}),
                on=["claim", "dataset", "metric", "level"])  # fmt: skip
    d["same_direction"] = np.sign(d.median_rel) == np.sign(d.primary_rel)
    s = d.groupby(["claim", "dataset", "metric", "level"], as_index=False).agg(
        primary_rel=("primary_rel", "first"), share_same=("same_direction", "mean"),
        n_scen=("scenario", "nunique"))  # fmt: skip
    s["holds_75"] = s.share_same >= 0.75
    return d, s


def hour181(os_: pd.DataFrame) -> pd.DataFrame:
    sp = json.loads((data_paths().processed / "alibaba2018" / "splits.json").read_text())
    excl = {(f["k"], int(o)) for f in sp["folds"]
            for o in f["test"].get("sensitivity_excluded_idx", [])}  # fmt: skip
    d = os_[(os_.dataset == "alibaba2018") & (os_.split == "test") & (os_.set == "primary")]
    mask = np.array([(f, o) in excl for f, o in zip(d.fold, d.origin_idx, strict=True)])
    k = ["metric", "route", "level", "lead"]
    a = d.groupby(k).cost.mean().rename("all")
    b = d[~mask].groupby(k).cost.mean().rename("excl")
    out = pd.concat([a, b], axis=1).reset_index()
    out["change"] = out.excl / out["all"] - 1
    out.attrs["n_excluded"] = int(mask.sum())
    return out


# ------------------------------------------------------------------------------- figures


def best_dynamic(t: pd.DataFrame) -> pd.DataFrame:
    """Per dataset × metric × lead × policy: the route (model, method) with the lowest
    validation normalised cost (equal level weights, primary scenario) — chosen on validation."""
    v = t[(t.set == "primary") & (t.split == "val") & (t.scenario == PRIMARY)
          & (t.model != "static")]  # fmt: skip
    v = v.groupby(["dataset", "metric", "model", "method", "policy", "lead"],
                  as_index=False).cost_norm.mean()  # fmt: skip
    i = v.groupby(["dataset", "metric", "policy", "lead"]).cost_norm.idxmin()
    return v.loc[i, ["dataset", "metric", "policy", "lead", "model", "method"]]


def figures(t: pd.DataFrame) -> list[str]:
    DOCS_FIGURES.mkdir(parents=True, exist_ok=True)
    names = []
    tt = t[(t.set == "primary") & (t.split == "test") & (t.scenario == PRIMARY)]
    bd = best_dynamic(t)
    eq = tt.groupby(["dataset", "metric", "model", "method", "policy", "lead"],
                    as_index=False)[["cost_norm", "viol", "over_rel"]].mean()  # fmt: skip
    for (ds, m), g in eq.groupby(["dataset", "metric"]):
        fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=90)
        leads = sorted(g.lead.unique())
        ax.plot(leads, [1.0] * len(leads), "k-", lw=1, label="reactive (persistence, M-IND)")
        for pol, col in (("m_ind", "tab:blue"), ("m_bu", "tab:orange"), ("m_td", "tab:green")):
            ys = []
            for h in leads:
                b = bd[(bd.dataset == ds) & (bd.metric == m) & (bd.policy == pol)
                       & (bd.lead == h)].iloc[0]  # fmt: skip
                ys.append(g[(g.model == b.model) & (g.method == b.method) & (g.policy == pol)
                            & (g.lead == h)].cost_norm.iloc[0])  # fmt: skip
            ax.plot(leads, ys, "o-", color=col, ms=3, label=f"best dynamic {pol.upper()}")
        for sname, ls in (("static_p95_coh", "--"), ("static_p99_coh", ":"),
                          ("static_p95_ind", "-."))[:3]:  # fmt: skip
            s = g[(g.model == "static") & (g.method == sname)].sort_values("lead")
            ax.plot(s.lead, s.cost_norm, ls, color="grey", label=sname)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("lead (steps)")
        ax.set_ylabel("normalised cost (log)")
        ax.set_title(f"{ds} · {m} — test, SLA τ = 5 %, r = 10 (best route chosen on validation)",
                     fontsize=8)  # fmt: skip
        ax.legend(fontsize=6.5, frameon=False)
        fig.tight_layout()
        p = DOCS_FIGURES / f"phase4_cost_{ds}_{m}.png"
        fig.savefig(p)
        plt.close(fig)
        names.append(p.name)
    # Pareto: over-provisioning vs violation (equal level weights, mean over leads)
    pa = eq.groupby(["dataset", "metric", "model", "method", "policy"], as_index=False)[
        ["viol", "over_rel"]].mean()  # fmt: skip
    combos = list(pa.groupby(["dataset", "metric"]))
    fig, axes = plt.subplots(1, len(combos), figsize=(3.3 * len(combos), 3.3), dpi=90)
    colors = {"m_ind": "tab:blue", "m_bu": "tab:orange", "m_td": "tab:green",
              "static": "k"}  # fmt: skip
    for ax, ((ds, m), g) in zip(np.atleast_1d(axes), combos, strict=True):
        for pol, gp in g.groupby("policy"):
            big = pol == "static"
            ax.scatter(100 * gp.viol, 100 * gp.over_rel, s=18 if big else 4,
                       alpha=1 if big else 0.5, color=colors[pol], label=pol)  # fmt: skip
        ax.axvline(5, color="grey", lw=0.6, ls=":")
        ax.set_xscale("log")
        ax.set_yscale("log")
        for axis in (ax.xaxis, ax.yaxis):  # plain labels on decades only (no overlap)
            axis.set_minor_formatter(NullFormatter())
            axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(f"{ds} · {m}", fontsize=8)
        ax.set_xlabel("violation rate (%)")
    np.atleast_1d(axes)[0].set_ylabel("over-provisioning (% of level)")
    np.atleast_1d(axes)[0].legend(fontsize=6, frameon=False)
    fig.suptitle("Test, primary scenario: every route (dot) and static profiles (black)",
                 fontsize=8)  # fmt: skip
    fig.tight_layout()
    p = DOCS_FIGURES / "phase4_pareto.png"
    fig.savefig(p)
    plt.close(fig)
    names.append(p.name)
    return names


def incoherence_figure(ig: pd.DataFrame) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.4), dpi=90, sharey=True)
    for ax, me in zip(axes, ("bu", "mint_shrink"), strict=True):
        for ds, col in (("timetrack", "tab:red"), ("alibaba2018", "tab:blue")):
            g = ig[ig.dataset == ds]
            ax.scatter(100 * g.coh_rel, 100 * g[me], s=6, alpha=0.5, color=col, label=ds)
        ax.set_xscale("symlog", linthresh=0.1)
        ax.set_yscale("symlog", linthresh=5)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_xlabel("validation incoherence of independent forecasts (% of level)")
        ax.set_title(f"{me}: test MASE change vs independent", fontsize=8)
    axes[0].set_ylabel("rel (%, symlog)")
    axes[0].legend(fontsize=7, frameon=False)
    fig.suptitle("EXPLORATORY (E2, not in any Holm family)", fontsize=8)
    fig.tight_layout()
    p = DOCS_FIGURES / "phase4_incoherence_gain.png"
    fig.savefig(p)
    plt.close(fig)
    return p.name


# ------------------------------------------------------------------------------------ run


TD_REGISTERED = "decision_td_registered"


def td_sensitivity(inv: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """D-036: route-level M-TD normalised cost and violation rate (test split, all scenarios)
    under the registered allocation rule vs the amended rule; empty if the store is absent."""
    art = data_paths().artifacts
    root = art / TD_REGISTERED
    if not root.exists():
        return pd.DataFrame()
    parts = []
    for _, r in inv[inv.model != "static"].iterrows():
        rr = r.copy()
        rr["dir"] = str(root / Path(r["dir"]).relative_to(art / "decision"))
        lt = level_table(rr)
        parts.append(lt[(lt.policy == "m_td") & (lt.split == "test")])
    old = route_table(tag_sets(pd.concat(parts, ignore_index=True), inv))
    new = t[(t.policy == "m_td") & (t.split == "test")]
    cols = ["cost_norm", "viol"]
    return new[[*KEY, *cols]].merge(old[[*KEY, *cols]], on=KEY, suffixes=("", "_registered"))


def run() -> dict[str, Any]:
    inv = inventory()
    miss = inv[~inv.present]
    if len(miss):
        raise RuntimeError(f"{len(miss)} decision partitions missing; run C1 first")
    lv = pd.concat([level_table(r) for _, r in inv.iterrows()], ignore_index=True)
    lv = tag_sets(lv, inv)
    t = route_table(lv)
    folds = lv[(lv.scenario == PRIMARY)].groupby(
        ["set", "dataset", "metric", "model", "method", "policy", "split", "level", "lead",
         "fold"], as_index=False)[["cost_norm", "viol"]].mean()  # fmt: skip
    del lv
    e = eval_dir()
    p3_route = pd.read_parquet(e / "phase3_route_table.parquet")
    best = best_val_mase(p3_route)
    outs: dict[str, pd.DataFrame] = {"route_table": t, "fold_table": folds,
                                     "best_val_mase": best}  # fmt: skip
    parts: dict[str, list[pd.DataFrame]] = {"dm": [], "mcs": [], "blocks": [], "agree_ci": []}
    h181 = []
    for (ds, m), _ in inv.groupby(["dataset", "metric"]):
        for sset in ("primary", "v1.0"):
            os_ = origin_series(inv, ds, m, sset)
            r = statistics(os_, best, max_lead(ds), with_mcs=sset == "primary")
            for k in ("dm", "mcs", "blocks"):
                parts[k].append(r[k])
            if sset == "primary":
                if ds == "alibaba2018":
                    h181.append(hour181(os_))
                p3o = _p3_origin(ds, m)
                parts["agree_ci"].append(agreement_ci(os_, p3o, r["blocks"]))
            del os_
    for k, v in parts.items():
        outs[k] = pd.concat(v, ignore_index=True)
    outs["hour181"] = pd.concat(h181, ignore_index=True)
    outs["agreement"] = agreement(t, p3_route)
    outs["parents"] = parents_table(inv)
    outs["incoherence_gain"] = incoherence_gain()
    outs["directions"], outs["direction_summary"] = scenario_directions(t, outs["dm"])
    outs["best_dynamic"] = best_dynamic(t)
    outs["td_sensitivity"] = td_sensitivity(inv, t)
    outs["inventory"] = inv.drop(columns=["dir"])
    src = {Path(d).relative_to(data_paths().artifacts).as_posix(): json.loads(
        (Path(d) / "manifest.json").read_text())["outputs_sha256"]["nodes.parquet"]
        for d in inv["dir"]}  # fmt: skip
    reg = data_paths().artifacts / TD_REGISTERED
    for d in inv.loc[inv.model != "static", "dir"]:
        rd = reg / Path(d).relative_to(data_paths().artifacts / "decision")
        if (rd / "manifest.json").exists():
            src[rd.relative_to(data_paths().artifacts).as_posix()] = json.loads(
                (rd / "manifest.json").read_text()
            )["outputs_sha256"]["nodes.parquet"]
    for k, v in outs.items():
        write_output(v, e / f"phase4_{k}.parquet", src)
    outs["figures"] = [*figures(t), incoherence_figure(outs["incoherence_gain"])]
    return outs


def _p3_origin(ds: str, metric: str) -> pd.DataFrame:
    """Phase 3 per-origin scaled losses (seed-averaged), primary set, test split."""
    from decision_aware.eval import phase3

    inv3 = phase3.inventory()
    d = phase3.origin_series_set(inv3, ds, metric, "primary")
    d = d[d.split == "test"]
    d["route"] = d.model + "|" + d.method
    return d
