"""Pooling-calibrated coherent reservation (PCR; prereg v1.3 F2–F3, F9–F10, D-041).

For a route (base model, method), lead and margin level q:

* coherent point ŷᶜ = S·ŷ_bottom; residuals e = y − ŷᶜ at every node;
* own margins m = type-7 quantile of e; pooled top-down allocation a of the top margin with the
  positive-part rule (D-036/D-037);
* bottom margins m_b(λ) = λ·m_b + (1 − λ)·a_b, λ ∈ {0, 0.1, …, 1};
* R(λ) = S·(ŷ_bottom + m_b(λ)) = ŷᶜ + S·m_b(λ), coherent by construction.

λ = 1 is Phase 4 M-BU; λ = 0 is Phase 4 M-TD for coherent routes and the D-040
residual-consistent M-TD for ``independent``. One λ per hierarchy, chosen on validation (F3),
ties within 1e-9 relative → largest λ.

Row sets (F3), each with the margins it is evaluated with:

* ``test``: test rows, margins from the cross-fitted residuals on V1 ∪ V2;
* ``cv_V1`` / ``cv_V2``: a half's cross-fitted forecasts, margins from the *other* half's
  in-half residuals (the Phase 4 validation evaluation); λ*_test minimises their union;
* ``in_V1`` / ``in_V2``: a half's in-half forecasts with that half's own in-half margins; λ_V1
  (chosen on ``in_V1``) scores ``cv_V2`` and λ_V2 scores ``cv_V1`` (the honest validation score).

Normalisation: each row set by the Phase 4 reactive reference evaluated on the same rows.
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from decision_aware.decision import core
from decision_aware.decision import runner as dr
from decision_aware.manifest import git_state, sha256_file
from decision_aware.models.store import V10, partition_dir
from decision_aware.reconcile.methods import Hier
from decision_aware.reconcile.runner import halves, hier_of, recon_dir, to_arrays, train_means
from decision_aware.settings import data_paths

PCR_VERSION = "1.1"  # 1.1: R(λ) = (ŷ_b + m_b(λ))·Sᵀ in core.reservations order
LAMBDAS = np.round(np.linspace(0.0, 1.0, 11), 10)
I_HALF = 5  # LAMBDAS[5] == 0.5 (PCR-0.5 ablation)
TIE_RTOL = 1e-9
SCEN = {s.sid: s for s in core.scenarios()}
ROWSETS = ("test", "cv_V1", "cv_V2", "in_V1", "in_V2")
REF_OF = {"test": "test", "cv_V1": "V1", "cv_V2": "V2", "in_V1": "V1", "in_V2": "V2"}
SUMS = ("over", "under", "viol", "neg", "cap")
INCOHERENT = "independent"  # the only route whose own output is not coherent (D-040)
D040_POLICY = "m_td_d040"
# D-042 (user decision 2026-12-08): inherited M-TD input tolerance of the reconciled routes and
# the allocation-discontinuity partitions (D2 persistence: child margins at rounding noise
# around 0 make the D-036 positive-part shares noise-driven). Used by pcr-check and T1.
D042_TOL = 5e-9
D042_DISCONTINUITY = frozenset({
    ("alibaba2018", "cpu", "persistence", "prereg_v1.0", 3, 0),
    ("alibaba2018", "mem", "persistence", "prereg_v1.0", 2, 0),
})  # fmt: skip


# ----------------------------------------------------------------------------- pure math


def coherent(F: np.ndarray, S: np.ndarray) -> np.ndarray:
    """ŷᶜ = S·ŷ_bottom for forecasts F (..., n) in S order (bottoms last)."""
    return F[..., -S.shape[1] :] @ S.T


def node_margins(m: np.ndarray, a: np.ndarray, S: np.ndarray, lam: np.ndarray) -> np.ndarray:
    """Per-node PCR margins S·m_b(λ) (L, n) from one margin level's own margins m and
    allocation a (n,)."""
    nb = S.shape[1]
    mb = lam[:, None] * m[None, -nb:] + (1.0 - lam)[:, None] * a[None, -nb:]
    return mb @ S.T


def pcr_reservations(Fc: np.ndarray, m: np.ndarray, a: np.ndarray, S: np.ndarray,
                     lam: np.ndarray = LAMBDAS) -> np.ndarray:  # fmt: skip
    """R(λ) (L, T, n) = (ŷ_b + m_b(λ)) · Sᵀ, exactly as F2.6 and in the same floating-point
    order as ``core.reservations`` (so λ = 1 / λ = 0 reproduce M-BU / M-TD bit for bit on the
    same inputs, including y = R ties). Only the bottom columns of Fc (T, n) are used."""
    nb = S.shape[1]
    mb = lam[:, None] * m[None, -nb:] + (1.0 - lam)[:, None] * a[None, -nb:]
    return (Fc[None, :, -nb:] + mb[:, None, :]) @ S.T


def select_lambda(cost: np.ndarray, lam: np.ndarray = LAMBDAS) -> int:
    """Index of the λ with minimal cost; ties within ``TIE_RTOL`` relative → largest λ."""
    cost = np.asarray(cost, dtype=np.float64)
    ok = np.isfinite(cost)
    if not ok.any():
        raise ValueError("no finite cost to select λ from")
    best = cost[ok].min()
    tol = TIE_RTOL * max(abs(best), np.finfo(float).tiny)
    cand = np.flatnonzero(ok & (cost <= best + tol))
    return int(cand[np.argmax(lam[cand])])


def level_cost(c_sum: np.ndarray, ref_sum: np.ndarray, valid: np.ndarray,
               rows: dict[str, list[int]]) -> tuple[dict[str, np.ndarray], np.ndarray]:  # fmt: skip
    """E9 normalised cost from node sums over one row set: per node Σc / Σref, mean over the
    nodes of each level that are valid with ref > 0; and the equal-level mean.
    c_sum (..., n), ref_sum (n,)."""
    ok = valid & (ref_sum > 0)
    ratio = c_sum / np.where(ok, ref_sum, 1.0)
    lv = {}
    for name, rr in rows.items():
        sel = [i for i in rr if ok[i]]
        lv[name] = ratio[..., sel].mean(axis=-1) if sel else np.full(c_sum.shape[:-1], np.nan)
    return lv, np.mean(np.stack(list(lv.values())), axis=0)


def max_incoherence(R: np.ndarray, h: Hier) -> float:
    """max over parents and rows of |R_p − Σ R_children| / max(1, |R_p|) (as Phase 4)."""
    cf = core.conflict(R, h.children)
    absR = np.abs(R[..., list(h.children)])
    return float((cf / np.maximum(1.0, absR)).max()) if cf.size else 0.0


# --------------------------------------------------------------------------- reference


@lru_cache(maxsize=16)
def reference_parts(ds: str, metric: str, fold: int) -> dict[tuple[str, int], np.ndarray]:
    """Reactive reference (E9: persistence + independent + M-IND) as node **sums** (2, k, n)
    per (row set, lead): ``test``, ``V1`` and ``V2`` (each half with the other half's margins,
    exactly as ``runner.reference``, whose validation mean is (V1 + V2) / (n1 + n2))."""
    h = hier_of(ds, metric)
    H = dr.max_lead(ds)
    src = partition_dir(ds, metric, "persistence", fold, 0, V10) / "part.parquet"
    arr = to_arrays(pd.read_parquet(src), h)
    out: dict[tuple[str, int], np.ndarray] = {}
    for lead in sorted({k[1] for k in arr}):
        val, test = arr[("val", lead)], arr[("test", lead)]
        v1, v2, _ = halves(val["origin_idx"], H)
        m = dr.calibrate(val["y"], val["yhat"], val["yhat"], v1, v2)
        R = core.reservations(test["yhat"], m["test"], "m_ind", h.S)
        o, u = core.cost_parts(R, test["y"])
        out[("test", lead)] = np.stack([o.sum(axis=1), u.sum(axis=1)])
        for ev, mask in (("V1", v1), ("V2", v2)):
            R = core.reservations(val["yhat"][mask], m[ev], "m_ind", h.S)
            o, u = core.cost_parts(R, val["y"][mask])
            out[(ev, lead)] = np.stack([o.sum(axis=1), u.sum(axis=1)])
    return out


def ref_cost(ref: dict[tuple[str, int], np.ndarray], sets: tuple[str, ...], lead: int,
             qidx: int, r: float) -> np.ndarray:  # fmt: skip
    """Reference cost sum (n,) of a union of row sets at one margin level and ratio r."""
    return sum(ref[(REF_OF[s], lead)][0, qidx] + r * ref[(REF_OF[s], lead)][1, qidx] for s in sets)


# ---------------------------------------------------------------------------- per route


def route_inputs(
    F: dict[str, np.ndarray], base: dict[str, dict[str, np.ndarray]], h: Hier, H: int,
    fallback: np.ndarray, registered: bool = False,
) -> dict[str, Any]:  # fmt: skip
    """Coherent points, margins and allocations of one route at one lead (F2–F3).
    ``registered``: the D-036 registered (unbounded) allocation rule (F9 sensitivity)."""
    val, test = base["val"], base["test"]
    v1, v2, _ = halves(val["origin_idx"], H)
    Fc = {k: coherent(v, h.S) for k, v in F.items()}
    mg = dr.calibrate(val["y"], Fc["cross"], Fc["in"], v1, v2)  # keys: test, V2 (from V1), V1
    top = h.level_of.index(h.levels[0])
    al = {k: core.td_allocate(v, top, h.children, fallback, registered=registered)
          for k, v in mg.items()}  # fmt: skip
    rs = {  # row set → (actuals, coherent forecasts, margin key, validation mask or None)
        "test": (test["y"], Fc["test"], "test", None),
        "cv_V1": (val["y"][v1], Fc["cross"][v1], "V1", v1),  # margins from V2 in-half
        "cv_V2": (val["y"][v2], Fc["cross"][v2], "V2", v2),  # margins from V1 in-half
        "in_V1": (val["y"][v1], Fc["in"][v1], "V2", v1),  # V1 in-half margins ("V2" key)
        "in_V2": (val["y"][v2], Fc["in"][v2], "V1", v2),
    }
    return {"Fc": Fc, "m": mg, "a": al, "rowsets": rs}


def rowset_res(inp: dict[str, Any], rs: str, qidx: int, h: Hier,
             lam: np.ndarray = LAMBDAS) -> np.ndarray:  # fmt: skip
    _, Fc, mk, _ = inp["rowsets"][rs]
    return pcr_reservations(Fc, inp["m"][mk][qidx], inp["a"][mk][qidx], h.S, lam)


def grid_sums(inp: dict[str, Any], h: Hier, cap: np.ndarray,
              qidx: tuple[int, ...] | None = None) -> dict[str, dict[str, np.ndarray]]:  # fmt: skip
    """Node sums per row set: name → (k, L, n) (margin levels not in ``qidx`` are NaN);
    'absy', 'n' → (n,)."""
    k, L = len(core.QS), len(LAMBDAS)
    qs = range(k) if qidx is None else qidx
    out: dict[str, dict[str, np.ndarray]] = {}
    for rs, (y, _, _, _) in inp["rowsets"].items():
        acc = {s: np.full((k, L, h.n), np.nan) for s in SUMS}
        for qi in qs:
            R = rowset_res(inp, rs, qi, h)
            o, u = core.cost_parts(R, y)
            acc["over"][qi], acc["under"][qi] = o.sum(axis=1), u.sum(axis=1)
            acc["viol"][qi] = (y[None] > R).sum(axis=1)
            acc["neg"][qi] = (R < 0).sum(axis=1)
            acc["cap"][qi] = (cap[None, None, :] < R).sum(axis=1)
        acc["absy"] = np.abs(y).sum(axis=0)
        acc["n"] = np.full(h.n, float(y.shape[0]))
        out[rs] = acc
    return out


def union(gs: dict[str, dict[str, np.ndarray]], sets: tuple[str, ...]) -> dict[str, np.ndarray]:
    return {c: sum(gs[r][c] for r in sets) for c in (*SUMS, "absy", "n")}


def choose(gs: dict[str, dict[str, np.ndarray]], ref: dict[tuple[str, int], np.ndarray],
           lead: int, valid: np.ndarray, rows: dict[str, list[int]],
           sids: tuple[str, ...] = tuple(SCEN)) -> dict[str, dict[str, int]]:  # fmt: skip
    """λ indices per scenario (F3): ``test`` (λ*, minimises the cross-fitted V1 ∪ V2 cost),
    ``V1`` (minimises the in-sample V1 cost; scores cv_V2), ``V2`` (in-sample V2; scores cv_V1)."""
    out: dict[str, dict[str, int]] = {"test": {}, "V1": {}, "V2": {}}
    for sid in sids:
        s = SCEN[sid]
        for key, sets in (("test", ("cv_V1", "cv_V2")), ("V1", ("in_V1",)), ("V2", ("in_V2",))):
            g = union(gs, sets)
            c = g["over"][s.qidx] + s.r * g["under"][s.qidx]
            eq = level_cost(c, ref_cost(ref, sets, lead, s.qidx, s.r), valid, rows)[1]
            out[key][sid] = select_lambda(eq)
    return out


# ----------------------------------------------------------------------------- storage


ROOT_OVERRIDE: Path | None = None  # benchmark runs write elsewhere (B3)


def pcr_root() -> Path:
    return ROOT_OVERRIDE or data_paths().artifacts / "pcr"


def pcr_dir(ds: str, metric: str, model: str, variant: str, fold: int, seed: int) -> Path:
    return (pcr_root() / f"dataset={ds}" / f"metric={metric}" / f"model={model}"
            / f"variant={variant}" / f"fold={fold}" / f"seed={seed}")  # fmt: skip


def d040_dir(ds: str, metric: str, model: str, variant: str, fold: int, seed: int) -> Path:
    rel = dr.decision_dir(ds, metric, model, variant, fold, seed).relative_to(dr.decision_root())
    return data_paths().artifacts / "decision_d040" / rel


def _key(inputs: list[Path]) -> dict[str, Any]:
    root = data_paths().artifacts
    return {"inputs_sha256": {p.relative_to(root).as_posix(): sha256_file(p) for p in inputs},
            "pcr_version": PCR_VERSION, "decision_version": dr.DECISION_VERSION}  # fmt: skip


def _cached(out: Path, key: dict[str, Any]) -> bool:
    mp = out / "manifest.json"
    if not mp.exists():
        return False
    man = json.loads(mp.read_text())
    return man.get("status") == "ok" and man.get("key") == key


class _Cols:
    """Columnar accumulator: one append per block of rows, one DataFrame at the end."""

    def __init__(self) -> None:
        self.d: dict[str, list[np.ndarray]] = defaultdict(list)

    def add(self, size: int, **cols: Any) -> None:
        for c, v in cols.items():
            v = np.asarray(v)
            self.d[c].append(np.broadcast_to(v, (size,)) if v.ndim == 0 else v)

    def frame(self) -> pd.DataFrame:
        df = pd.DataFrame({c: np.concatenate(v) for c, v in self.d.items()})
        for c in df.columns:
            if df[c].dtype == object or df[c].dtype.kind == "U":
                df[c] = df[c].astype(str).astype("category")
        return df


# ---------------------------------------------------------------------- endpoint checks


def _stored(ddir: Path, policies: list[str]) -> pd.DataFrame:
    if not (ddir / "nodes.parquet").exists():
        return pd.DataFrame()
    d = pd.read_parquet(ddir / "nodes.parquet", columns=["split", "lead", "method", "policy",
                        "qidx", "node", "over", "under", "viol"],
                        filters=[("split", "==", "test"), ("policy", "in", policies)])  # fmt: skip
    return d.assign(lead=d.lead.astype(int), method=d.method.astype(str),
                    policy=d.policy.astype(str))  # fmt: skip


def _endpoint_diff(st: pd.DataFrame, t: dict[str, np.ndarray], li: int, n: int,
                   cols: tuple[str, ...] = ("over", "under", "viol")) -> float:  # fmt: skip
    """Max relative difference (|Δ| / max(1, |stored|)) of node sums, test split."""
    s = st.sort_values(["qidx", "node"])
    if len(s) != len(core.QS) * n:
        raise RuntimeError("stored endpoint rows incomplete")
    d = 0.0
    for c in cols:
        ref = s[c].to_numpy().reshape(len(core.QS), n)
        d = max(d, float((np.abs(t[c][:, li, :] - ref) / np.maximum(1.0, np.abs(ref))).max()))
    return d


# ------------------------------------------------------------------------------ partition


def run_partition(ds: str, metric: str, model: str, variant: str, fold: int, seed: int,
                  force: bool = False, allow_dirty: bool = False) -> dict[str, Any]:  # fmt: skip
    """PCR for every route × lead × scenario of one base-forecast partition (F2–F3, F9–F10).

    Outputs: ``grid.parquet`` (per-λ level aggregates for every row set, the validation union
    ``val_cv`` and every scenario), ``score.parquet`` (level aggregates of PCR-λ* and PCR-0.5:
    test, honest validation score; registered-allocation sensitivity), ``nodes.parquet`` (test
    node sums for λ* and PCR-0.5), ``origin.parquet`` (per-origin level costs, primary scenario,
    λ* and PCR-0.5, test and validation), ``lambda.parquet`` and ``manifest.json``."""
    src = partition_dir(ds, metric, model, fold, seed, variant) / "part.parquet"
    rdir = recon_dir(ds, metric, model, variant, fold, seed)
    ddir = dr.decision_dir(ds, metric, model, variant, fold, seed)
    ref_src = partition_dir(ds, metric, "persistence", fold, 0, V10) / "part.parquet"
    inputs = [src, rdir / "proj.npz", rdir / "qp.npz", rdir / "manifest.json", ref_src]
    key = _key(inputs)
    out = pcr_dir(ds, metric, model, variant, fold, seed)
    if not force and _cached(out, key):
        return {"skipped": True}
    commit, dirty = git_state()
    if dirty and not allow_dirty:
        raise RuntimeError("PCR runs are claim-generating: commit first")
    t0 = time.time()
    h = hier_of(ds, metric)
    H = dr.max_lead(ds)
    rman = json.loads((rdir / "manifest.json").read_text())
    fb = train_means(ds, metric, fold)
    config = {"train_means": fb, "middle_level": dr.MIDDLE_LEVEL}
    arr = to_arrays(pd.read_parquet(src), h)
    P, Q = np.load(rdir / "proj.npz"), np.load(rdir / "qp.npz")
    ref = reference_parts(ds, metric, fold)
    cap = dr.capacity(ds, metric)
    rows = {lv: h.rows(lv) for lv in h.levels}
    lvl_arr = np.asarray(h.level_of)
    st4 = _stored(ddir, ["m_bu", "m_td"])
    st40 = _stored(d040_dir(ds, metric, model, variant, fold, seed), [D040_POLICY])
    grid, score, nodes, origin, lams = _Cols(), _Cols(), _Cols(), _Cols(), []
    max_inc = 0.0
    endpoint: dict[str, float | None] = {"m_bu": None, "m_td": None, D040_POLICY: None}
    secs: dict[str, float] = {}
    pri = SCEN[core.PRIMARY]
    L = len(LAMBDAS)

    by_method: dict[str, dict[str, float]] = {}

    viol_diff: dict[str, float] = {}

    def upd(k: str, st_: pd.DataFrame, li: int, method: str) -> None:
        """Endpoint check: cost sums (over, under) relative; violation counts separately
        (they can flip at exact y = R ties when inputs differ by rounding, D-042)."""
        v = _endpoint_diff(st_, gs["test"], li, h.n, ("over", "under"))
        endpoint[k] = max(endpoint[k] or 0.0, v)
        bm = by_method.setdefault(k, {})
        bm[method] = max(bm.get(method, 0.0), v)
        vc = _endpoint_diff(st_, gs["test"], li, h.n, ("viol",))
        viol_diff[k] = max(viol_diff.get(k, 0.0), vc)

    for lead in sorted({k[1] for k in arr}):
        base = {"val": arr[("val", lead)], "test": arr[("test", lead)]}
        valid = dr.valid_nodes(ds, metric, fold, lead)
        for method in rman["methods"]:
            if f"{method}__{lead}" in rman["not_estimable"]:
                continue
            t1 = time.perf_counter()
            F = dr.route_forecasts(method, base, h, rdir, lead, H, config, P, Q)
            inp = route_inputs(F, base, h, H, fb)
            gs = grid_sums(inp, h, cap)
            ch = choose(gs, ref, lead, valid, rows)
            # --- endpoints vs the Phase 4 / D-040 stores (test node sums, all margin levels)
            if len(st4):
                st = st4[(st4.method == method) & (st4.lead == lead)]
                upd("m_bu", st[st.policy == "m_bu"], L - 1, method)
                if method != INCOHERENT:
                    upd("m_td", st[st.policy == "m_td"], 0, method)
            if method == INCOHERENT and len(st40):
                s40 = st40[(st40.method == method) & (st40.lead == lead)]
                upd(D040_POLICY, s40, 0, method)
            # --- coherence of every λ and margin level, test
            for qi in range(len(core.QS)):
                max_inc = max(max_inc, max_incoherence(rowset_res(inp, "test", qi, h), h))
            # --- per-λ level aggregates
            for rs in (*ROWSETS, "val_cv"):
                sets = ("cv_V1", "cv_V2") if rs == "val_cv" else (rs,)
                g = union(gs, sets)
                for sid, s in SCEN.items():
                    c = g["over"][s.qidx] + s.r * g["under"][s.qidx]
                    lv, eq = level_cost(c, ref_cost(ref, sets, lead, s.qidx, s.r), valid, rows)
                    vr = g["viol"][s.qidx] / g["n"]
                    ov = np.where(g["absy"] > 0, g["over"][s.qidx] / np.where(
                        g["absy"] > 0, g["absy"], 1.0), np.nan)  # fmt: skip
                    for lvl, rr in rows.items():
                        grid.add(L, lead=lead, method=method, rowset=rs, scenario=sid,
                                 level=lvl, lam=LAMBDAS, cost_norm=lv[lvl], cost_eq=eq,
                                 viol=vr[:, rr].mean(axis=1),
                                 over_rel=np.nanmean(ov[:, rr], axis=1))  # fmt: skip
            # --- λ choices; PCR-λ* and PCR-0.5: test, honest validation score, nodes, origins
            for sid, s in SCEN.items():
                lams.append({"lead": lead, "method": method, "scenario": sid,
                             **{f"lam_{k}": float(LAMBDAS[ch[k][sid]]) for k in ch}})  # fmt: skip
                for kind, lt, l1, l2 in (("star", ch["test"][sid], ch["V1"][sid], ch["V2"][sid]),
                                         ("half", I_HALF, I_HALF, I_HALF)):  # fmt: skip
                    t = gs["test"]
                    nodes.add(
                        h.n,
                        lead=lead,
                        method=method,
                        kind=kind,
                        scenario=sid,
                        node=np.arange(h.n),
                        level=lvl_arr,
                        lam=LAMBDAS[lt],
                        **{c: t[c][s.qidx, lt] for c in SUMS},
                        absy=t["absy"],
                        n=t["n"],
                    )
                    # test level aggregates and honest validation (V2 at λ_V1 + V1 at λ_V2)
                    vs = {c: gs["cv_V2"][c][s.qidx, l1] + gs["cv_V1"][c][s.qidx, l2]
                          for c in ("over", "under", "viol")}  # fmt: skip
                    nv = gs["cv_V1"]["n"] + gs["cv_V2"]["n"]
                    for split, o_, u_, v_, nn, sets in (
                        ("test", t["over"][s.qidx, lt], t["under"][s.qidx, lt],
                         t["viol"][s.qidx, lt], t["n"], ("test",)),
                        ("val", vs["over"], vs["under"], vs["viol"], nv, ("cv_V1", "cv_V2")),
                    ):  # fmt: skip
                        lv, eq = level_cost(o_ + s.r * u_, ref_cost(ref, sets, lead, s.qidx, s.r),
                                            valid, rows)  # fmt: skip
                        for lvl, rr in rows.items():
                            score.add(1, lead=lead, method=method, kind=kind, split=split,
                                      scenario=sid, level=lvl, cost_norm=lv[lvl], cost_eq=eq,
                                      viol=(v_ / nn)[rr].mean())  # fmt: skip
                    if sid != core.PRIMARY:
                        continue
                    # per-origin normalised level costs (Phase 4 convention), primary scenario
                    for split, parts, sets in (("test", (("test", lt),), ("test",)),
                                               ("val", (("cv_V1", l2), ("cv_V2", l1)),
                                                ("cv_V1", "cv_V2"))):  # fmt: skip
                        refc = ref_cost(ref, sets, lead, s.qidx, s.r) / union(gs, sets)["n"]
                        ok = valid & (refc > 0)
                        for rs, li in parts:
                            y, _, _, mask = inp["rowsets"][rs]
                            R = rowset_res(inp, rs, s.qidx, h, LAMBDAS[[li]])[0]
                            o, u = core.cost_parts(R, y)
                            cc = core.cost(o, u, s.r)
                            oi = (base["test"] if mask is None else base["val"])["origin_idx"]
                            oi = oi if mask is None else oi[mask]
                            for lvl, rr in rows.items():
                                origin.add(len(oi), split=split, lead=lead, method=method,
                                           kind=kind, level=lvl, origin_idx=oi,
                                           cost=core.level_mean_norm(
                                               cc, np.where(ok, refc, 1.0), rr, ok
                                           ).astype(np.float32))  # fmt: skip
            # --- F9: registered (unbounded) allocation inside PCR, primary scenario
            inp_r = route_inputs(F, base, h, H, fb, registered=True)
            gs_r = grid_sums(inp_r, h, cap, qidx=(pri.qidx,))
            lt = choose(gs_r, ref, lead, valid, rows, sids=(core.PRIMARY,))["test"][core.PRIMARY]
            t = gs_r["test"]
            c = t["over"][pri.qidx, lt] + pri.r * t["under"][pri.qidx, lt]
            lv, eq = level_cost(c, ref_cost(ref, ("test",), lead, pri.qidx, pri.r), valid, rows)
            for lvl, rr in rows.items():
                score.add(1, lead=lead, method=method, kind="star_regtd", split="test",
                          scenario=core.PRIMARY, level=lvl, cost_norm=lv[lvl], cost_eq=eq,
                          viol=(t["viol"][pri.qidx, lt] / t["n"])[rr].mean())  # fmt: skip
            for d in lams[-len(SCEN) :]:
                is_pri = d["scenario"] == core.PRIMARY
                d["lam_test_regtd"] = float(LAMBDAS[lt]) if is_pri else np.nan
            secs[method] = secs.get(method, 0.0) + time.perf_counter() - t1
    out.mkdir(parents=True, exist_ok=True)
    for nm, acc in (("grid", grid), ("score", score), ("nodes", nodes), ("origin", origin)):
        acc.frame().to_parquet(out / f"{nm}.parquet")
    pd.DataFrame(lams).to_parquet(out / "lambda.parquet")
    man = {"status": "ok", "dataset": ds, "metric": metric, "model": model, "variant": variant,
           "fold": fold, "seed": seed, "key": key, "seconds": time.time() - t0,
           "seconds_by_method": secs, "git_commit": commit, "git_dirty": dirty,
           "pcr_version": PCR_VERSION, "max_reservation_incoherence": max_inc,
           "endpoint_max_rel_diff": endpoint, "endpoint_by_method": by_method,
           "endpoint_viol_max_rel_diff": viol_diff,
           "outputs_sha256": {p.name: sha256_file(p)
                              for p in sorted(out.glob("*.parquet"))}}  # fmt: skip
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    return man
