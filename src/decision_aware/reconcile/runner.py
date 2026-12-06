"""Reconcile one base partition (dataset × metric × model × variant × fold × seed) with every
method at every lead, store the fitted projections and evaluate (Phase 3 C1/C2).

Fitting (amendment v1.1 C8): test forecasts use a reconciler fitted on the full validation
block; validation forecasts are cross-fitted on two halves V1 = {o < c}, V2 = {o ≥ c + H}
(c = median validation origin, H = max lead); origins in [c, c + H) are not scored on
validation by any route.

Storage (B2): linear methods → projection matrices P (reconciled = ŷ @ Pᵀ) in ``proj.npz``;
non-negative QP solutions only for the origins that needed the QP, in ``qp.npz``; forecast-
proportion methods (td_fcst, mo) have no fitted parameters and are recomputed from the base
forecasts. Evaluation aggregates go next to them. Everything is keyed on the SHA-256 of the
base partition (C11).
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.eval.cache import EVAL_CODE_VERSION
from decision_aware.eval.matrix_metrics import (
    coherence_table,
    max_incoherence,
    node_table,
    origin_loss,
)
from decision_aware.eval.metrics import fold_scales, spec_of
from decision_aware.manifest import git_state, sha256_file
from decision_aware.models.data import load_fold
from decision_aware.models.store import partition_dir
from decision_aware.reconcile.methods import (
    METHODS,
    Hier,
    NotEstimableError,
    apply_via_bottom,
    make,
    methods_for,
)
from decision_aware.settings import data_paths

RECON_VERSION = "1.1"  # 1.1: ERM applied via bottoms (D-033)
MIDDLE_LEVEL = "domain"


def recon_root() -> Path:
    return data_paths().artifacts / "reconcile"


def recon_dir(ds: str, metric: str, model: str, variant: str, fold: int, seed: int) -> Path:
    return (
        recon_root()
        / f"dataset={ds}"
        / f"metric={metric}"
        / f"model={model}"
        / f"variant={variant}"
        / f"fold={fold}"
        / f"seed={seed}"
    )


@lru_cache(maxsize=8)
def hier_of(ds: str, metric: str) -> Hier:
    return Hier.from_spec(spec_of(ds, metric))


@lru_cache(maxsize=64)
def train_means(ds: str, metric: str, fold: int) -> np.ndarray:
    """Outer-train mean per node (S order) over joint-observed train points (td_hist)."""
    fd = load_fold(ds, metric, fold)
    a, b = fd.train.block
    y = fd.full.y[a:b]
    ok = np.isfinite(y).all(axis=1)
    col = {n: j for j, n in enumerate(fd.full.nodes)}
    h = hier_of(ds, metric)
    return y[ok][:, [col[n] for n in h.nodes]].mean(axis=0)


def to_arrays(df: pd.DataFrame, h: Hier) -> dict[tuple[str, int], dict[str, np.ndarray]]:
    """(split, lead) -> {origin_idx (T,), y (T, n), yhat (T, n)} in S node order."""
    pos = {n: i for i, n in enumerate(h.nodes)}
    out = {}
    for (split, lead), g in df.groupby(["split", "lead"], sort=True):
        o = np.sort(g.origin_idx.unique())
        r = np.searchsorted(o, g.origin_idx.to_numpy())
        c = g.node_id.map(pos).to_numpy()
        y = np.full((o.size, h.n), np.nan)
        f = np.full((o.size, h.n), np.nan)
        y[r, c] = g.y_true.to_numpy()
        f[r, c] = g.y_hat.to_numpy()
        if not (np.isfinite(y).all() and np.isfinite(f).all()):
            raise ValueError(f"incomplete matrix for {split} lead {lead}")
        out[(split, int(lead))] = {"origin_idx": o, "y": y, "yhat": f}
    return out


def halves(origins: np.ndarray, H: int) -> tuple[np.ndarray, np.ndarray, int]:
    """Boolean masks of V1, V2 over sorted validation origins, and the cut index c."""
    c = int(origins[origins.size // 2])
    return origins < c, origins >= c + H, c


def reconcile_cell(
    val: dict[str, np.ndarray],
    test: dict[str, np.ndarray],
    h: Hier,
    config: dict[str, Any],
    H: int,
    methods: list[str],
) -> dict[str, Any]:
    """All methods for one lead. Returns per method: reconciled 'test' and 'val' (embargoed
    rows NaN) matrices, projections per fit set, QP rows, or a not-estimable reason.
    Test actuals are never read."""
    v1, v2, cut = halves(val["origin_idx"], H)
    fitsets = {"full": np.ones_like(v1), "V1": v1, "V2": v2}
    res: dict[str, Any] = {"cut": cut, "n_embargo": int((~v1 & ~v2).sum()), "methods": {}}
    for name in methods:
        rec: dict[str, Any] = {"P": {}, "qp": {}, "info": {}}
        t0 = time.perf_counter()
        try:
            fitted = {}
            for fs in ("full", "V1", "V2") if METHODS[name].fitted else ("full",):
                m = fitsets[fs]
                y, f = val["y"][m], val["yhat"][m]
                fitted[fs] = make(name).fit(y - f, y, f, h.S, {**config, "hier": h})
            r_full = fitted["full"]
            rec["test"] = r_full.apply(test["yhat"])
            if getattr(r_full, "qp_rows", None) is not None:
                rec["qp"]["test"] = r_full.qp_rows.copy()
            vout = np.full_like(val["yhat"], np.nan)
            for fit_on, apply_on in (("V1", v2), ("V2", v1)):
                r = fitted.get(fit_on, r_full)
                vout[apply_on] = r.apply(val["yhat"][apply_on])
                if getattr(r, "qp_rows", None) is not None:
                    rec["qp"][f"val_{fit_on}"] = np.where(apply_on)[0][r.qp_rows]
            rec["val"] = vout
            for fs, r in fitted.items():
                if r.P is not None:
                    rec["P"][fs] = r.P
                rec["info"][fs] = r.info
        except NotEstimableError as e:
            rec = {"not_estimable": str(e)}
        rec["seconds"] = time.perf_counter() - t0
        res["methods"][name] = rec
    return res


def run_partition(
    ds: str,
    metric: str,
    model: str,
    variant: str,
    fold: int,
    seed: int,
    force: bool = False,
    allow_dirty: bool = False,
    methods: list[str] | None = None,
) -> dict[str, Any]:
    src = partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"
    out = recon_dir(ds, metric, model, variant, fold, seed)
    src_sha = sha256_file(src)
    key = {"base_sha256": src_sha, "recon_version": RECON_VERSION, "eval": EVAL_CODE_VERSION}
    mp = out / "manifest.json"
    if not force and mp.exists():
        man = json.loads(mp.read_text())
        if man.get("status") == "ok" and man.get("key") == key:
            return {"skipped": True}
    commit, dirty = git_state()
    if dirty and not allow_dirty:
        raise RuntimeError("reconciliation runs are claim-generating: commit first")
    t0 = time.time()
    h = hier_of(ds, metric)
    sp = json.loads((data_paths().processed / ds / "splits.json").read_text())
    H = max(sp["leads_steps"].values())
    methods = methods or methods_for(ds)
    config = {"train_means": train_means(ds, metric, fold), "middle_level": MIDDLE_LEVEL}
    arr = to_arrays(pd.read_parquet(src), h)
    sc = fold_scales(ds, metric, fold).set_index(["node_id", "lead"])
    proj: dict[str, np.ndarray] = {}
    qp: dict[str, np.ndarray] = {}
    tabs: dict[str, list[pd.DataFrame]] = {"nodes": [], "origin_loss": [], "coherence": []}
    status: dict[str, Any] = {
        "not_estimable": {},
        "qp_rows": {},
        "max_incoherence": {},
        "seconds_by_method": {},
    }
    info: dict[str, Any] = {}
    leads = sorted({k[1] for k in arr})
    for lead in leads:
        val, test = arr[("val", lead)], arr[("test", lead)]
        res = reconcile_cell(val, test, h, config, H, methods)
        info[f"lead{lead}"] = {"cut": res["cut"], "n_embargo": res["n_embargo"]}
        s = sc.loc[[(n, lead) for n in h.nodes]]
        sm, ss = s.scale_mae.to_numpy(), s.scale_mse.to_numpy()
        q90, q95 = s.q90.to_numpy(), s.q95.to_numpy()
        for name, rec in res["methods"].items():
            tag = f"{name}__{lead}"
            sbm = status["seconds_by_method"]
            sbm[name] = sbm.get(name, 0.0) + rec["seconds"]
            if "not_estimable" in rec:
                status["not_estimable"][tag] = rec["not_estimable"]
                continue
            for fs, P in rec["P"].items():
                proj[f"{tag}__{fs}"] = P
            for k, rows in rec["qp"].items():
                status["qp_rows"][f"{tag}__{k}"] = int(rows.size)
                if rows.size:
                    split = "test" if k == "test" else "val"
                    qp[f"{tag}__{k}__rows"] = rows
                    qp[f"{tag}__{k}__vals"] = rec[split][rows]
            info[f"{tag}__info"] = rec["info"]
            for split, base in (("val", val), ("test", test)):
                F = rec[split]  # val: embargoed rows NaN for every route (C8)
                inc = max_incoherence(F, h.children)
                status["max_incoherence"][f"{tag}__{split}"] = inc
                kw = {"method": name, "split": split, "lead": lead}
                nt = node_table(base["y"], F, h.nodes, h.level_of, sm, ss, q90, q95)
                tabs["nodes"].append(nt.assign(**kw))
                ol = origin_loss(base["y"], F, h.level_of, sm, base["origin_idx"])
                tabs["origin_loss"].append(ol.assign(**kw))
                ct = coherence_table(F, base["y"], h.children, h.nodes, h.level_of)
                tabs["coherence"].append(ct.assign(**kw))
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "proj.npz", **proj)
    np.savez(out / "qp.npz", **qp)
    ident = {"dataset": ds, "metric": metric, "model": model, "variant": variant, "fold": fold,
             "seed": seed}  # fmt: skip
    for k, v in tabs.items():
        d = pd.concat(v, ignore_index=True).assign(**ident)
        for c in ("method", "split", "level", "dataset", "metric", "model", "variant"):
            if c in d:
                d[c] = d[c].astype("category")
        d.to_parquet(out / f"{k}.parquet")
    man = {
        "status": "ok",
        **ident,
        "key": key,
        "methods": methods,
        "leads": leads,
        "max_lead": H,
        **status,
        "info": info,
        "outputs_sha256": {
            p.name: sha256_file(p) for p in sorted(out.glob("*")) if p.name != "manifest.json"
        },
        "seconds": time.time() - t0,
        "git_commit": commit,
        "git_dirty": dirty,
        "finished_utc": datetime.now(UTC).isoformat(),
    }
    mp.write_text(json.dumps(man, indent=1, default=_json))
    return man


def _json(o: Any) -> Any:
    if isinstance(o, np.integer | np.floating):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def load_reconciled(
    ds: str, metric: str, model: str, variant: str, fold: int, seed: int, method: str,
    split: str, lead: int,
) -> pd.DataFrame:  # fmt: skip
    """Deterministic reconstruction of one reconciled forecast matrix from the stored
    projection / QP rows (or the base forecasts for td_fcst / mo). Returns origins × nodes."""
    h = hier_of(ds, metric)
    base = to_arrays(
        pd.read_parquet(partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"),
        h,
    )[(split, lead)]
    d = recon_dir(ds, metric, model, variant, fold, seed)
    man = json.loads((d / "manifest.json").read_text())
    H = man["max_lead"]
    tag = f"{method}__{lead}"
    if tag in man["not_estimable"]:
        raise NotEstimableError(man["not_estimable"][tag])
    if not METHODS[method].linear and not method.startswith("nn_"):
        config = {"train_means": train_means(ds, metric, fold), "middle_level": MIDDLE_LEVEL,
                  "hier": h}  # fmt: skip
        F = make(method).fit(None, None, None, h.S, config).apply(base["yhat"])
    else:
        P = np.load(d / "proj.npz")
        fs = "full" if f"{tag}__V1" not in P else None

        def ap(Y: np.ndarray, M: np.ndarray) -> np.ndarray:
            return apply_via_bottom(Y, M, h.S) if method == "erm" else Y @ M.T

        if split == "test" or fs == "full":
            F = ap(base["yhat"], P[f"{tag}__full"])
        else:
            v1, v2, _ = halves(base["origin_idx"], H)
            F = np.full_like(base["yhat"], np.nan)
            F[v2] = ap(base["yhat"][v2], P[f"{tag}__V1"])
            F[v1] = ap(base["yhat"][v1], P[f"{tag}__V2"])
        Q = np.load(d / "qp.npz")
        for k in ("test",) if split == "test" else ("val_V1", "val_V2"):
            if f"{tag}__{k}__rows" in Q:
                F[Q[f"{tag}__{k}__rows"]] = Q[f"{tag}__{k}__vals"]
    if split == "val":
        v1, v2, _ = halves(base["origin_idx"], H)
        F[~(v1 | v2)] = np.nan
    return pd.DataFrame(F, index=base["origin_idx"], columns=h.nodes)
