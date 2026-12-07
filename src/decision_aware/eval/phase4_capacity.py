"""Phase 4 follow-up: capacity-exceedance diagnostic (T17), D2 CPU and memory, primary set,
primary scenario (SLA τ = 5 %, margin level q = 0.95), test split.

For every route (base model | point-forecast method | margin policy, and the static profiles)
the test reservations are rebuilt exactly as ``decision.runner.evaluate_route`` builds them,
and each reservation above physical capacity is attributed to

* the **point forecast**: the reservation's point part is already above capacity (M-IND: the
  route's own forecast ŷ; M-BU / M-TD: the bottom-built coherent point S·ŷ_bottom), or
* the **margin**: the point part is within capacity and the margin pushes the reservation over.

Static profiles have no point part; their exceedances are counted under "margin".

Counts are pooled over folds, seeds, leads, test origins and the nodes of a level. Recomputed
exceedance counts are checked against the ``cap`` counts stored in the decision store.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from decision_aware.decision import core
from decision_aware.decision import runner as dr
from decision_aware.eval.phase3 import eval_dir
from decision_aware.models.data import load_fold
from decision_aware.models.store import V10, partition_dir
from decision_aware.reconcile.runner import hier_of, recon_dir, to_arrays, train_means

DS = "alibaba2018"
METRICS = ("cpu", "mem")
QIDX = {s.sid: s for s in core.scenarios()}[core.PRIMARY].qidx  # q = 0.95
KEYS = ["dataset", "metric", "model", "method", "policy", "level"]


def _partition(args: tuple[str, str, str, int, int]) -> pd.DataFrame:
    metric, model, variant, fold, seed = args
    h = hier_of(DS, metric)
    H = dr.max_lead(DS)
    cap = dr.capacity(DS, metric)
    lv = np.asarray(h.level_of)
    top = h.level_of.index(h.levels[0])
    nb = h.m
    if model == "static":
        return _static(metric, fold, h, cap, lv)
    rdir = recon_dir(DS, metric, model, variant, fold, seed)
    rman = json.loads((rdir / "manifest.json").read_text())
    config = {"train_means": train_means(DS, metric, fold), "middle_level": dr.MIDDLE_LEVEL}
    src = partition_dir(DS, metric, model, fold, seed, variant) / "part.parquet"
    arr = to_arrays(pd.read_parquet(src), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    rows = []
    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        for method in rman["methods"]:
            if f"{method}__{lead}" in rman["not_estimable"]:
                continue
            F = dr.route_forecasts(method, base, h, rdir, lead, H, config, P, Q)
            m = dr.route_margins(base, F, H)["test"]
            a = core.td_allocate(m, top, h.children, config["train_means"])
            Ft = np.asarray(F["test"], dtype=np.float64)
            for pol in core.POLICIES:
                R = core.reservations(Ft, m, pol, h.S, a)[QIDX]
                point = Ft if pol == "m_ind" else Ft[:, -nb:] @ h.S.T
                rows.append(_count(R, point, cap, lv, model, method, pol, lead))
    out = pd.concat(rows, ignore_index=True)
    return out.assign(metric=metric, variant=variant, fold=fold, seed=seed)


def _static(metric: str, fold: int, h, cap: np.ndarray, lv: np.ndarray) -> pd.DataFrame:
    """Static profiles exactly as ``decision.runner.run_static`` builds them; a profile is one
    reservation vector per node, repeated over the test origins of each lead."""
    fd = load_fold(DS, metric, fold)
    col = {n: j for j, n in enumerate(fd.full.nodes)}
    statics = dr.static_profile(fd.full.y[:, [col[n] for n in h.nodes]], fd.train.block, h.S)
    src = partition_dir(DS, metric, "persistence", fold, 0, V10) / "part.parquet"
    arr = to_arrays(pd.read_parquet(src), h)
    rows = []
    for lead in sorted({k[1] for k in arr if k[0] == "test"}):
        T = arr[("test", lead)]["y"].shape[0]
        for name, Rn in statics.items():
            R = np.broadcast_to(np.asarray(Rn, dtype=np.float64), (T, h.n))
            rows.append(_count(R, None, cap, lv, "static", name, "static", lead))
    out = pd.concat(rows, ignore_index=True)
    return out.assign(metric=metric, variant="none", fold=fold, seed=0)


def _count(R, point, cap, lv, model, method, pol, lead) -> pd.DataFrame:
    over = cap[None, :] < R
    pt_over = (point > cap[None, :]) & over if point is not None else np.zeros_like(over)
    shoot = np.where(over, (R - cap[None, :]) / cap[None, :], 0.0)
    out = []
    for lvl in pd.unique(lv):
        c = lv == lvl
        out.append({
            "model": model, "method": method, "policy": pol, "lead": lead, "level": lvl,
            "n": int(over[:, c].size), "n_over": int(over[:, c].sum()),
            "n_point_over": int(pt_over[:, c].sum()), "overshoot_sum": float(shoot[:, c].sum()),
        })  # fmt: skip
    return pd.DataFrame(out)


def _stored_counts(inv: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for _, r in inv.iterrows():
        n = pd.read_parquet(
            Path(r["dir"]) / "nodes.parquet",
            columns=["split", "lead", "method", "policy", "qidx", "level", "cap"],
            filters=[("split", "==", "test"), ("qidx", "==", QIDX)],
        )
        g = n.groupby(["lead", "method", "policy", "level"], observed=True).cap.sum()
        parts.append(g.reset_index().assign(model=r.model, metric=r.metric, variant=r.variant,
                                            fold=int(r.fold), seed=int(r.seed)))  # fmt: skip
    return pd.concat(parts, ignore_index=True)


def run(workers: int = 4) -> dict[str, pd.DataFrame]:
    from decision_aware.eval.phase4 import inventory

    inv = inventory()
    inv = inv[(inv.dataset == DS) & inv.metric.isin(METRICS) & inv.primary & inv.present]
    jobs = [(r.metric, r.model, r.variant, int(r.fold), int(r.seed)) for _, r in inv.iterrows()]
    with ProcessPoolExecutor(workers) as ex:
        raw = pd.concat(list(ex.map(_partition, jobs)), ignore_index=True)
    raw["dataset"] = DS
    # check: recomputed exceedances equal the stored counts (every route, static included)
    st = _stored_counts(inv)
    k = ["metric", "model", "variant", "fold", "seed", "lead", "method", "policy", "level"]
    chk = raw.merge(st, on=k, how="outer", indicator=True)
    if (chk._merge != "both").any() or not np.array_equal(chk.n_over, chk.cap):
        bad = chk[(chk._merge != "both") | (chk.n_over != chk.cap)]
        raise RuntimeError(f"recomputed exceedances differ from the store:\n{bad.head()}")
    # per route and level: pooled over folds, seeds, leads, origins and nodes
    g = raw.groupby(KEYS, as_index=False)[["n", "n_over", "n_point_over", "overshoot_sum"]].sum()
    g["share_over_pct"] = 100 * g.n_over / g.n
    g["point_share_pct"] = np.where(g.n_over > 0, 100 * g.n_point_over / g.n_over, np.nan)
    g["margin_share_pct"] = np.where(g.n_over > 0, 100 - g.point_share_pct, np.nan)
    g["mean_overshoot_pct_cap"] = np.where(g.n_over > 0, 100 * g.overshoot_sum / g.n_over, np.nan)
    by_lead = raw.groupby([*KEYS, "lead"], as_index=False)[["n", "n_over"]].sum()
    by_lead["share"] = 100 * by_lead.n_over / by_lead.n
    g = g.merge(by_lead.groupby(KEYS, as_index=False).share.max().rename(
        columns={"share": "max_lead_share_over_pct"}), on=KEYS)  # fmt: skip
    # normalised cost (primary set, test, primary scenario, mean over leads)
    t = pd.read_parquet(eval_dir() / "phase4_route_table.parquet")
    t = t[(t.set == "primary") & (t.split == "test") & (t.scenario == core.PRIMARY)
          & (t.dataset == DS)]  # fmt: skip
    t = t.assign(policy=np.where(t.policy.str.startswith("static"), "static", t.policy))
    c = t.groupby(KEYS, as_index=False).cost_norm.mean()
    g = g.merge(c, on=KEYS, how="left")
    flagged = g.groupby(["metric", "model", "method", "policy"]).share_over_pct.transform("max")
    out = {"capacity_routes": g, "capacity_flagged": g[flagged > 5].copy(),
           "capacity_check": chk.drop(columns="_merge")}  # fmt: skip
    for name, d in out.items():
        d.to_parquet(eval_dir() / f"phase4_{name}.parquet")
    return out
