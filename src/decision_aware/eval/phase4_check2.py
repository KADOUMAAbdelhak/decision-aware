"""PHASE4_CHECK2 (D-040): parent margins on incoherent routes.

Primary Phase 4 behaviour: every margin is calibrated on residuals of the route's own forecasts
(``runner.route_margins`` → ``calibrate``). For the only incoherent route, ``independent``, the
M-TD point part is S·ŷ_bottom (R = S·R_bottom, D-034), so its top margin and its allocation shares
come from residuals of ŷ_parent while the reservation's point part is S·ŷ_bottom.

Sensitivity variant (not primary): the same M-TD, with every margin calibrated on residuals of
the coherent point S·ŷ_bottom (same cross-fitting, same quantile rule). M-BU is unchanged
(bottom margins only). Test split, all margin levels (the primary scenario is reported).

The recomputed primary M-TD of every partition is checked against the decision store.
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
from decision_aware.models.store import partition_dir
from decision_aware.reconcile.runner import hier_of, recon_dir, to_arrays, train_means
from decision_aware.settings import data_paths

METHOD = "independent"  # the only route whose stored output is not coherent (D-040)
VARIANT = "m_td_d040"
COLS = ["over", "under", "viol", "neg", "cap", "absy", "n"]


def store_root() -> Path:
    return data_paths().artifacts / "decision_d040"


def _sums(R: np.ndarray, y: np.ndarray, cap: np.ndarray) -> dict[str, np.ndarray]:
    o, u = core.cost_parts(R, y)
    k, _, n = R.shape
    return {
        "over": o.sum(axis=1), "under": u.sum(axis=1), "viol": (y[None] > R).sum(axis=1),
        "neg": (R < 0).sum(axis=1), "cap": (cap[None, None, :] < R).sum(axis=1),
        "absy": np.broadcast_to(np.abs(y).sum(axis=0), (k, n)),
        "n": np.full((k, n), y.shape[0]),
    }  # fmt: skip


def _partition(args: tuple[str, str, str, str, int, int]) -> str:
    ds, metric, model, variant, fold, seed = args
    out = store_root() / Path(dr.decision_dir(ds, metric, model, variant, fold, seed)).relative_to(
        dr.decision_root()
    )
    if (out / "nodes.parquet").exists():
        return str(out)
    h = hier_of(ds, metric)
    H = dr.max_lead(ds)
    nb = h.m
    top = h.level_of.index(h.levels[0])
    cap = dr.capacity(ds, metric)
    fb = train_means(ds, metric, fold)
    rdir = recon_dir(ds, metric, model, variant, fold, seed)
    config = {"train_means": fb, "middle_level": dr.MIDDLE_LEVEL}
    arr = to_arrays(
        pd.read_parquet(partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"), h
    )
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    rows = []
    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        F = dr.route_forecasts(METHOD, base, h, rdir, lead, H, config, P, Q)
        Fc = {k: v[:, -nb:] @ h.S.T for k, v in F.items()}
        y = base["test"]["y"]
        for pol, FF in (("m_td", F), (VARIANT, Fc)):
            m = dr.route_margins(base, FF, H)["test"]
            a = core.td_allocate(m, top, h.children, fb)
            R = core.reservations(F["test"], m, "m_td", h.S, a)
            sm = _sums(R, y, cap)
            for qi in range(R.shape[0]):
                rows.append(pd.DataFrame({
                    "split": "test", "lead": lead, "method": METHOD, "policy": pol,
                    "qidx": qi, "node": np.arange(h.n), "level": h.level_of,
                    **{c: np.asarray(sm[c][qi], dtype=np.float64) for c in COLS},
                }))  # fmt: skip
    d = pd.concat(rows, ignore_index=True)
    # check: the recomputed primary M-TD equals the stored one
    st = pd.read_parquet(
        Path(dr.decision_dir(ds, metric, model, variant, fold, seed)) / "nodes.parquet",
        filters=[("split", "==", "test"), ("method", "==", METHOD), ("policy", "==", "m_td")],
    )
    k = ["lead", "qidx", "node"]
    mine = d[d.policy == "m_td"].set_index(k).sort_index()
    st = st.assign(lead=st.lead.astype(int)).set_index(k).sort_index()
    for c in ("over", "under", "viol", "cap"):
        if not np.allclose(mine[c].to_numpy(), st[c].to_numpy(), rtol=1e-9, atol=1e-9):
            raise RuntimeError(f"recomputed primary M-TD {c} differs from the store: {args}")
    out.mkdir(parents=True, exist_ok=True)
    d.to_parquet(out / "nodes.parquet")
    return str(out)


def run(workers: int = 4) -> dict[str, pd.DataFrame]:
    from decision_aware.eval import phase4 as p4

    inv = p4.inventory()
    inv = inv[(inv.model != "static") & inv.present & (inv.primary | inv.sens_v10)]
    inv = inv[inv.primary]  # primary base-forecast set only
    jobs = [(r.dataset, r.metric, r.model, r.variant, int(r.fold), int(r.seed))
            for _, r in inv.iterrows()]  # fmt: skip
    with ProcessPoolExecutor(workers) as ex:
        dirs = list(ex.map(_partition, jobs))
    inv = inv.assign(dir=dirs)
    lv = pd.concat([p4.level_table(r) for _, r in inv.iterrows()], ignore_index=True)
    lv = lv[lv.scenario == core.PRIMARY]
    t = p4.route_table(p4.tag_sets(lv, inv))
    t = t[t.set == "primary"]
    k = ["dataset", "metric", "model", "level", "lead"]
    w = t.pivot_table(index=k, columns="policy", values=["cost_norm", "viol"], observed=True)
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.reset_index()
    w["cost_change_pct"] = 100 * (w[f"cost_norm_{VARIANT}"] / w.cost_norm_m_td - 1)
    w["viol_change_pp"] = 100 * (w[f"viol_{VARIANT}"] - w.viol_m_td)
    s = w.groupby(["dataset", "metric", "level", "lead"], as_index=False).agg(
        models=("model", "size"),
        cost_m_td=("cost_norm_m_td", "median"), cost_d040=(f"cost_norm_{VARIANT}", "median"),
        cost_change_pct_median=("cost_change_pct", "median"),
        cost_change_pct_min=("cost_change_pct", "min"),
        cost_change_pct_max=("cost_change_pct", "max"),
        viol_m_td_pct=("viol_m_td", lambda v: 100 * v.median()),
        viol_d040_pct=(f"viol_{VARIANT}", lambda v: 100 * v.median()),
    )  # fmt: skip
    out = {"check2_routes": w, "check2_summary": s}
    for name, d in out.items():
        d.to_parquet(eval_dir() / f"phase4_{name}.parquet")
    return out


def coherent_c41() -> pd.DataFrame:
    """C4.1 (T4) recomputed with F-DEC1 restricted to coherent routes (every method except
    ``independent``), next to the original; F-DEC3 is unchanged (it compares point forecasts at
    M-IND and has no policy contrast)."""
    dm = pd.read_parquet(eval_dir() / "phase4_dm.parquet")
    dm = dm[dm.set == "primary"]
    k = ["dataset", "metric", "level", "lead"]

    def t4(d1: pd.DataFrame) -> pd.DataFrame:
        a = d1.groupby(k).rel.apply(lambda r: 100 * r.abs().median()).rename("policy")
        b = (dm[dm.family == "F-DEC3"].groupby(k).rel
             .apply(lambda r: 100 * r.abs().median()).rename("recon"))  # fmt: skip
        x = pd.concat([a, b], axis=1).reset_index()
        x["policy_larger"] = x.policy > x.recon
        return x

    d1 = dm[dm.family == "F-DEC1"]
    allr = t4(d1)
    coh = t4(d1[d1.method != METHOD])
    out = allr.merge(coh, on=[*k, "recon"], suffixes=("_all", "_coherent"))
    out.to_parquet(eval_dir() / "phase4_check2_c41.parquet")
    return out


def manifest_incoherence() -> pd.DataFrame:
    """Max stored incoherence of every route's reconciled output (Phase 3 manifests)."""
    rows = []
    for p in (data_paths().artifacts / "reconcile").glob("**/manifest.json"):
        for kk, v in json.loads(p.read_text()).get("max_incoherence", {}).items():
            rows.append({"method": kk.split("__")[0], "inc": v})
    return pd.DataFrame(rows).groupby("method").inc.max().reset_index()
