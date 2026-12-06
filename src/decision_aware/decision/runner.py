"""Phase 4 decision run for one base partition (dataset × metric × model × variant × fold × seed),
or the static profiles of one fold (prereg v1.2 E5–E14).

For every lead and reconciliation route the point forecasts come from the Phase 3 store
(``proj.npz`` / ``qp.npz``; nothing new is materialised on disk). Margins (E7):

* test — quantiles of the route's validation residuals on V1 ∪ V2 (cross-fitted for
  reconciled routes, raw for independent);
* validation — to evaluate on V2: reconciler fitted on V1, margins from that reconciler's
  V1 residuals, both applied to V2; V1 symmetric. The evaluated half is never used.

Outputs per partition (``artifacts/decision/...``):
* ``nodes.parquet`` — per split × lead × method × policy × margin level × node: sums of
  over- and under-provisioning, violations, negative and above-capacity reservations, |y|,
  and the origin count (all scenarios follow linearly: cost = over + r·under);
* ``parents.parquet`` — reservation conflict (M-IND; ≈ 0 for M-BU / M-TD by construction) and
  the M-BU − M-TD pooling gap per parent;
* ``origin.parquet`` — per-origin normalised cost, mean over the valid nodes of each level,
  for the test primary scenario and the validation primary + cost-matched scenarios;
* ``manifest.json`` — content-hash key, max reservation incoherence per policy, timings.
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

from decision_aware.decision import core
from decision_aware.eval.metrics import fold_scales
from decision_aware.manifest import git_state, sha256_file
from decision_aware.models.data import load_fold
from decision_aware.models.store import V10, partition_dir
from decision_aware.reconcile.methods import METHODS, Hier, apply_via_bottom, make
from decision_aware.reconcile.runner import (
    MIDDLE_LEVEL,
    halves,
    hier_of,
    recon_dir,
    to_arrays,
    train_means,
)
from decision_aware.settings import data_paths

DECISION_VERSION = "1.1"  # 1.1: positive-part M-TD allocation (D-036)
VAL_SCEN = ("sla5_r10", "cm_r1", "cm_r5", "cm_r10", "cm_r20")
TEST_SCEN = ("sla5_r10",)


ROOT_OVERRIDE: Path | None = None  # benchmark runs write elsewhere (B3)


def decision_root() -> Path:
    return ROOT_OVERRIDE or data_paths().artifacts / "decision"


def decision_dir(ds: str, metric: str, model: str, variant: str, fold: int, seed: int) -> Path:
    return (decision_root() / f"dataset={ds}" / f"metric={metric}" / f"model={model}"
            / f"variant={variant}" / f"fold={fold}" / f"seed={seed}")  # fmt: skip


def max_lead(ds: str) -> int:
    sp = json.loads((data_paths().processed / ds / "splits.json").read_text())
    return int(max(sp["leads_steps"].values()))


# --------------------------------------------------------------------------- capacities


@lru_cache(maxsize=8)
def capacity(ds: str, metric: str) -> np.ndarray:
    """Physical capacity per node in S order (E6); NaN where none is documented."""
    h = hier_of(ds, metric)
    nb = h.m
    cap_b = np.full(nb, np.nan)
    bottoms = h.nodes[-nb:]
    if ds == "timetrack" and metric == "cpu":
        cc = json.loads((data_paths().processed / ds / "core_counts.json").read_text())
        cap_b = np.array([float(cc["cores_from_per_core"][b]) for b in bottoms])
    elif ds == "alibaba2018":
        cap_b = np.full(nb, 96.0 if metric == "cpu" else 100.0)
    return h.S @ cap_b


# ------------------------------------------------------------------------- calibration


def calibrate(
    y_val: np.ndarray, F_cross: np.ndarray, F_in: np.ndarray, v1: np.ndarray, v2: np.ndarray,
) -> dict[str, np.ndarray]:  # fmt: skip
    """Margins (k, n) per evaluation set (E7). ``F_cross``: V1 rows from the V2 fit and V2 rows
    from the V1 fit; ``F_in``: each half from its own fit. Test actuals are not an input."""
    cal = v1 | v2
    return {
        "test": core.quantile_margins(y_val[cal] - F_cross[cal]),
        "V2": core.quantile_margins(y_val[v1] - F_in[v1]),  # evaluate V2 with V1-calibrated
        "V1": core.quantile_margins(y_val[v2] - F_in[v2]),
    }


# ------------------------------------------------------------------------ route forecasts


def route_forecasts(
    method: str, base: dict[str, dict[str, np.ndarray]], h: Hier, rdir: Path, lead: int,
    H: int, config: dict[str, Any], P: Any, Q: Any,
) -> dict[str, np.ndarray]:  # fmt: skip
    """Point forecasts of one route at one lead: 'test', 'cross' (cross-fitted validation),
    'in' (each validation half from its own fit). Rebuilt from the Phase 3 store exactly as
    ``reconcile.runner.load_reconciled``; the in-half QP forecasts of the non-negative methods
    are recomputed from a refit on that half (verified against the stored projection)."""
    val, test = base["val"], base["test"]
    v1, v2, _ = halves(val["origin_idx"], H)
    tag = f"{method}__{lead}"
    cls = METHODS[method]
    if not cls.linear and not method.startswith("nn_"):  # td_fcst, mo: no fitted parameters
        r = make(method).fit(None, None, None, h.S, {**config, "hier": h})
        Fv = r.apply(val["yhat"])
        return {"test": r.apply(test["yhat"]), "cross": Fv, "in": Fv}

    def ap(Y: np.ndarray, M: np.ndarray) -> np.ndarray:
        return apply_via_bottom(Y, M, h.S) if method == "erm" else Y @ M.T

    Ft = ap(test["yhat"], P[f"{tag}__full"])
    if f"{tag}__test__rows" in Q:
        Ft[Q[f"{tag}__test__rows"]] = Q[f"{tag}__test__vals"]
    if not cls.fitted:  # independent, bu, td_hist, ols, wls_struct
        Fv = ap(val["yhat"], P[f"{tag}__full"])
        return {"test": Ft, "cross": Fv, "in": Fv}
    Fc = np.full_like(val["yhat"], np.nan)
    Fi = np.full_like(val["yhat"], np.nan)
    Fc[v2] = ap(val["yhat"][v2], P[f"{tag}__V1"])
    Fc[v1] = ap(val["yhat"][v1], P[f"{tag}__V2"])
    for k in ("val_V1", "val_V2"):
        if f"{tag}__{k}__rows" in Q:
            Fc[Q[f"{tag}__{k}__rows"]] = Q[f"{tag}__{k}__vals"]
    for fit_on in (v1, v2):
        if method.startswith("nn_"):
            y, f = val["y"][fit_on], val["yhat"][fit_on]
            r = make(method).fit(y - f, y, f, h.S, {**config, "hier": h})
            key = f"{tag}__V1" if fit_on is v1 else f"{tag}__V2"
            if not np.allclose(r.P, P[key], rtol=1e-9, atol=1e-12):
                raise RuntimeError(f"refit of {key} does not reproduce the stored projection")
            Fi[fit_on] = r.apply(f)
        else:
            Fi[fit_on] = ap(val["yhat"][fit_on], P[f"{tag}__V1" if fit_on is v1 else f"{tag}__V2"])
    return {"test": Ft, "cross": Fc, "in": Fi}


# ----------------------------------------------------------------------- reference cost


def _eval_sets(origin_idx: np.ndarray, H: int) -> dict[str, np.ndarray]:
    v1, v2, _ = halves(origin_idx, H)
    return {"V1": v1, "V2": v2}


@lru_cache(maxsize=16)
def reference(ds: str, metric: str, fold: int) -> dict[tuple[str, int], np.ndarray]:
    """Reactive reference (E9): persistence + independent + M-IND. Per (split, lead): mean
    over- and under-provisioning per margin level and node, (2, k, n), over the evaluated
    origins (test; validation = V1 ∪ V2)."""
    h = hier_of(ds, metric)
    H = max_lead(ds)
    src = partition_dir(ds, metric, "persistence", fold, 0, V10) / "part.parquet"
    arr = to_arrays(pd.read_parquet(src), h)
    out = {}
    for lead in sorted({k[1] for k in arr}):
        val, test = arr[("val", lead)], arr[("test", lead)]
        v1, v2, _ = halves(val["origin_idx"], H)
        m = calibrate(val["y"], val["yhat"], val["yhat"], v1, v2)
        R = core.reservations(test["yhat"], m["test"], "m_ind", h.S)
        o, u = core.cost_parts(R, test["y"])
        out[("test", lead)] = np.stack([o.mean(axis=1), u.mean(axis=1)])
        so, su, cnt = 0.0, 0.0, 0
        for ev, mask in (("V1", v1), ("V2", v2)):
            R = core.reservations(val["yhat"][mask], m[ev], "m_ind", h.S)
            o, u = core.cost_parts(R, val["y"][mask])
            so, su, cnt = so + o.sum(axis=1), su + u.sum(axis=1), cnt + int(mask.sum())
        out[("val", lead)] = np.stack([so / cnt, su / cnt])
    return out


@lru_cache(maxsize=16)
def _scales(ds: str, metric: str, fold: int) -> pd.DataFrame:
    return fold_scales(ds, metric, fold).set_index(["node_id", "lead"])


def valid_nodes(ds: str, metric: str, fold: int, lead: int) -> np.ndarray:
    """Nodes with a non-zero training scale (D-027); a positive reference cost is required
    in addition, per scenario, where the normalised averages are formed (E9)."""
    h = hier_of(ds, metric)
    s = _scales(ds, metric, fold).loc[[(n, lead) for n in h.nodes]].scale_mae.to_numpy()
    return s > 0


def route_margins(base: dict[str, dict[str, np.ndarray]], F: dict[str, np.ndarray], H: int
                  ) -> dict[str, np.ndarray]:  # fmt: skip
    """Margins of one route at one lead from the validation block only (E7)."""
    v1, v2, _ = halves(base["val"]["origin_idx"], H)
    return calibrate(base["val"]["y"], F["cross"], F["in"], v1, v2)


def static_profile(y_full: np.ndarray, train_block: tuple[int, int], S: np.ndarray
                   ) -> dict[str, np.ndarray]:  # fmt: skip
    """Static p95 / p99 profiles from the outer-train rows ``y_full[a:b]`` only (E7)."""
    a, b = train_block
    return core.static_reservations(core.static_levels(y_full[a:b]), S)


# ------------------------------------------------------------------------------ evaluate


class _Acc:
    """Collects the per-partition output tables."""

    def __init__(self) -> None:
        self.nodes: list[pd.DataFrame] = []
        self.parents: list[pd.DataFrame] = []
        self.origin: list[pd.DataFrame] = []
        self.max_incoh: dict[str, float] = {}


def evaluate_route(
    acc: _Acc, name: str, F: dict[str, np.ndarray], margins: dict[str, np.ndarray] | None,
    static_R: np.ndarray | None, base: dict[str, dict[str, np.ndarray]], h: Hier, lead: int,
    H: int, ref: dict[tuple[str, int], np.ndarray], valid: np.ndarray, cap: np.ndarray,
    fallback: np.ndarray,
) -> None:  # fmt: skip
    """All policies × margin levels of one route at one lead, on test and both validation
    halves. ``static_R`` (n,) replaces forecasts + margins for the static profiles."""
    k = len(core.QLEVELS)
    top = h.level_of.index(h.levels[0])
    parents = list(h.children)
    scen = {s.sid: s for s in core.scenarios()}
    level_rows = {lv: h.rows(lv) for lv in h.levels}
    val, test = base["val"], base["test"]
    sets = {"test": (test, np.ones(test["y"].shape[0], bool), "test")}
    for ev, mask in _eval_sets(val["origin_idx"], H).items():
        sets[ev] = (val, mask, ev)
    sums: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    psums: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    origin_parts: dict[tuple[str, str], list[tuple[np.ndarray, dict[str, np.ndarray]]]] = {}
    policies = ("static",) if static_R is not None else core.POLICIES
    for ev, (blk, mask, mkey) in sets.items():
        split = "test" if ev == "test" else "val"
        y = blk["y"][mask]
        if static_R is None:
            Fp = F["test"] if ev == "test" else F["cross"][mask]
            m = margins[mkey]
            a = core.td_allocate(m, top, h.children, fallback)
        for pol in policies:
            if static_R is None:
                R = core.reservations(Fp, m, pol, h.S, a)
            else:
                R = np.broadcast_to(static_R, (k, y.shape[0], h.n))
            o, u = core.cost_parts(R, y)
            key = (split, pol)
            acc_s = sums.setdefault(key, {})
            for nm, v in (("over", o.sum(axis=1)), ("under", u.sum(axis=1)),
                          ("viol", (y[None] > R).sum(axis=1)), ("neg", (R < 0).sum(axis=1)),
                          ("cap", (cap[None, None, :] < R).sum(axis=1)),
                          ("absy", np.broadcast_to(np.abs(y).sum(axis=0), (k, h.n))),
                          ("n", np.full((k, h.n), y.shape[0]))):  # fmt: skip
                acc_s[nm] = acc_s.get(nm, 0) + v
            cf = core.conflict(R, h.children)  # (k, T, P)
            absR = np.abs(R[..., parents])
            ps = psums.setdefault(key, {})
            ps["conf"] = ps.get("conf", 0) + cf.sum(axis=1)
            ps["absR"] = ps.get("absR", 0) + absR.sum(axis=1)
            ps["absy"] = ps.get("absy", 0) + np.abs(y[:, parents]).sum(axis=0)
            ps["n"] = ps.get("n", 0) + y.shape[0]
            if pol == "m_ind" and static_R is None:
                ps["gap"] = core.pooling_gap(m, a, h.S, parents) * y.shape[0] + ps.get("gap", 0)
            if pol in ("m_bu", "m_td") or (pol == "static" and name.endswith("_coh")):
                inc = float((cf / np.maximum(1.0, absR)).max()) if cf.size else 0.0
                tag = f"{name}__{pol}"
                acc.max_incoh[tag] = max(acc.max_incoh.get(tag, 0.0), inc)
            # per-origin normalised level-mean costs for the stored scenarios
            r0 = ref[(split, lead)]
            for sid in TEST_SCEN if split == "test" else VAL_SCEN:
                s = scen[sid]
                refc = r0[0, s.qidx] + s.r * r0[1, s.qidx]
                ok = valid & (refc > 0)
                c = core.cost(o[s.qidx], u[s.qidx], s.r)
                lv = {lvl: core.level_mean_norm(c, np.where(ok, refc, 1.0), rows, ok)
                      for lvl, rows in level_rows.items()}  # fmt: skip
                origin_parts.setdefault((split, pol, sid), []).append((blk["origin_idx"][mask], lv))
    # node table
    rows = []
    for (split, pol), d in sums.items():
        for qi in range(k):
            rows.append(pd.DataFrame({
                "split": split, "lead": lead, "method": name, "policy": pol, "qidx": qi,
                "node": np.arange(h.n), "level": h.level_of,
                **{nm: np.asarray(v[qi], dtype=np.float64) for nm, v in d.items()},
            }))  # fmt: skip
    acc.nodes.append(pd.concat(rows, ignore_index=True))
    prow = []
    for (split, pol), d in psums.items():
        for qi in range(k):
            prow.append(pd.DataFrame({
                "split": split, "lead": lead, "method": name, "policy": pol, "qidx": qi,
                "parent": parents, "level": [h.level_of[p] for p in parents],
                "conf_sum": d["conf"][qi], "absR_sum": d["absR"][qi], "absy_sum": d["absy"],
                "gap_sum": d["gap"][qi] if "gap" in d else np.nan, "n": d["n"],
            }))  # fmt: skip
    acc.parents.append(pd.concat(prow, ignore_index=True))
    orow = []
    for (split, pol, sid), parts in origin_parts.items():
        oi = np.concatenate([p[0] for p in parts])
        order = np.argsort(oi, kind="stable")
        for lvl in level_rows:
            v = np.concatenate([p[1][lvl] for p in parts])[order]
            orow.append(pd.DataFrame({
                "split": split, "lead": lead, "method": name, "policy": pol, "scenario": sid,
                "level": lvl, "origin_idx": oi[order], "cost": v.astype(np.float32),
            }))  # fmt: skip
    acc.origin.append(pd.concat(orow, ignore_index=True))


def _write(out: Path, acc: _Acc, man: dict[str, Any]) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    cats = ("split", "method", "policy", "level", "scenario")
    for nm, parts in (("nodes", acc.nodes), ("parents", acc.parents), ("origin", acc.origin)):
        d = pd.concat(parts, ignore_index=True)
        for c in cats:
            if c in d:
                d[c] = d[c].astype("category")
        d.to_parquet(out / f"{nm}.parquet")
    man["max_reservation_incoherence"] = acc.max_incoh
    man["outputs_sha256"] = {p.name: sha256_file(p) for p in sorted(out.glob("*.parquet"))}
    man["finished_utc"] = datetime.now(UTC).isoformat()
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    return man


def _key(inputs: list[Path]) -> dict[str, Any]:
    root = data_paths().artifacts
    return {"inputs_sha256": {p.relative_to(root).as_posix(): sha256_file(p) for p in inputs},
            "decision_version": DECISION_VERSION}  # fmt: skip


def _cached(out: Path, key: dict[str, Any]) -> bool:
    mp = out / "manifest.json"
    if not mp.exists():
        return False
    man = json.loads(mp.read_text())
    return man.get("status") == "ok" and man.get("key") == key


def run_partition(ds: str, metric: str, model: str, variant: str, fold: int, seed: int,
                  force: bool = False, allow_dirty: bool = False) -> dict[str, Any]:  # fmt: skip
    src = partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"
    rdir = recon_dir(ds, metric, model, variant, fold, seed)
    ref_src = partition_dir(ds, metric, "persistence", fold, 0, V10) / "part.parquet"
    inputs = [src, rdir / "proj.npz", rdir / "qp.npz", rdir / "manifest.json", ref_src]
    key = _key(inputs)
    out = decision_dir(ds, metric, model, variant, fold, seed)
    if not force and _cached(out, key):
        return {"skipped": True}
    commit, dirty = git_state()
    if dirty and not allow_dirty:
        raise RuntimeError("decision runs are claim-generating: commit first")
    t0 = time.time()
    h = hier_of(ds, metric)
    H = max_lead(ds)
    rman = json.loads((rdir / "manifest.json").read_text())
    config = {"train_means": train_means(ds, metric, fold), "middle_level": MIDDLE_LEVEL}
    arr = to_arrays(pd.read_parquet(src), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    ref = reference(ds, metric, fold)
    cap = capacity(ds, metric)
    acc = _Acc()
    secs: dict[str, float] = {}
    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        valid = valid_nodes(ds, metric, fold, lead)
        for method in rman["methods"]:
            if f"{method}__{lead}" in rman["not_estimable"]:
                continue
            t1 = time.perf_counter()
            F = route_forecasts(method, base, h, rdir, lead, H, config, P, Q)
            margins = route_margins(base, F, H)
            evaluate_route(acc, method, F, margins, None, base, h, lead, H, ref, valid, cap,
                           config["train_means"])  # fmt: skip
            secs[method] = secs.get(method, 0.0) + time.perf_counter() - t1
    man = {"status": "ok", "dataset": ds, "metric": metric, "model": model, "variant": variant,
           "fold": fold, "seed": seed, "key": key, "seconds_by_method": secs,
           "seconds": time.time() - t0, "git_commit": commit, "git_dirty": dirty}  # fmt: skip
    return _write(out, acc, man)


def run_static(ds: str, metric: str, fold: int, force: bool = False,
               allow_dirty: bool = False) -> dict[str, Any]:  # fmt: skip
    """Static p95 / p99 profiles (E7) of one fold, evaluated on the persistence partition's
    origin and target sets (identical for every base model)."""
    ref_src = partition_dir(ds, metric, "persistence", fold, 0, V10) / "part.parquet"
    key = _key([ref_src])
    out = decision_dir(ds, metric, "static", "none", fold, 0)
    if not force and _cached(out, key):
        return {"skipped": True}
    commit, dirty = git_state()
    if dirty and not allow_dirty:
        raise RuntimeError("decision runs are claim-generating: commit first")
    t0 = time.time()
    h = hier_of(ds, metric)
    H = max_lead(ds)
    fd = load_fold(ds, metric, fold)
    col = {n: j for j, n in enumerate(fd.full.nodes)}
    statics = static_profile(fd.full.y[:, [col[n] for n in h.nodes]], fd.train.block, h.S)
    arr = to_arrays(pd.read_parquet(ref_src), h)
    ref = reference(ds, metric, fold)
    cap = capacity(ds, metric)
    acc = _Acc()
    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        valid = valid_nodes(ds, metric, fold, lead)
        for name, R in statics.items():
            evaluate_route(acc, name, {}, None, R, base, h, lead, H, ref, valid, cap,
                           np.ones(h.n))  # fmt: skip
    man = {"status": "ok", "dataset": ds, "metric": metric, "model": "static",
           "variant": "none", "fold": fold, "seed": 0, "key": key,
           "seconds": time.time() - t0, "git_commit": commit, "git_dirty": dirty}  # fmt: skip
    return _write(out, acc, man)
