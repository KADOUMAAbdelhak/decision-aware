"""Candidate tables for the selector from the Phase 4 decision store and the PCR store.

* ``p4_levels``: every Phase 4 partition (primary and v1.0 sets, static profiles included) →
  per fold, seed-averaged level table for all 12 scenarios and both splits.
* ``pcr_levels``: every PCR partition → the same for PCR(λ*) (policy ``pcr``), PCR-0.5
  (``pcr_half``) and the registered-allocation sensitivity (``pcr_regtd``, test, primary
  scenario); validation = the honest F3 score.
* ``candidates``: level-equal validation and test cost per candidate and fold (F4).
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from decision_aware.decision import core, pcr
from decision_aware.eval.phase3 import eval_dir

LKEY = ["set", "dataset", "metric", "model", "method", "policy", "split", "level", "lead",
        "scenario", "fold"]  # fmt: skip
LVALS = ["cost_norm", "viol", "over_rel"]
CANDIDATE_POLICIES = ("m_ind", "m_bu", "m_td", "pcr", "static")
KIND_POLICY = {"star": "pcr", "half": "pcr_half", "star_regtd": "pcr_regtd"}
TARGET = {s.sid: core.TARGET_VIOL[s.qidx] for s in core.scenarios()}


def _p4_one(row: pd.Series) -> pd.DataFrame:
    from decision_aware.eval.phase4 import level_table

    t = level_table(row)
    return t[["split", "lead", "method", "policy", "level", "scenario", *LVALS, "dataset",
              "metric", "model", "variant", "fold", "seed"]]  # fmt: skip


def _pcr_one(row: pd.Series) -> pd.DataFrame:
    d = pcr.pcr_dir(row.dataset, row.metric, row.model, row.variant, int(row.fold), int(row.seed))
    s = pd.read_parquet(d / "score.parquet")
    for c in ("method", "kind", "split", "scenario", "level"):
        s[c] = s[c].astype(str)
    s = s.assign(policy=s.kind.map(KIND_POLICY), over_rel=np.nan).drop(columns=["kind"])
    return s[["split", "lead", "method", "policy", "level", "scenario", *LVALS]].assign(
        dataset=row.dataset, metric=row.metric, model=row.model, variant=row.variant,
        fold=int(row.fold), seed=int(row.seed))  # fmt: skip


def _seed_mean(parts: list[pd.DataFrame], inv: pd.DataFrame) -> pd.DataFrame:
    from decision_aware.eval.phase4 import tag_sets

    lv = pd.concat(parts, ignore_index=True)
    for c in ("split", "method", "policy", "level", "scenario"):
        lv[c] = lv[c].astype(str)
    lv = tag_sets(lv, inv)
    out = lv.groupby(LKEY, as_index=False, observed=True)[LVALS].mean()
    out["target"] = out.scenario.map(TARGET)
    for c in ("set", "dataset", "metric", "model", "method", "policy", "split", "level",
              "scenario"):  # fmt: skip
        out[c] = out[c].astype("category")
    return out


def p4_levels(workers: int = 4) -> pd.DataFrame:
    from decision_aware.eval.phase4 import inventory

    inv = inventory()
    inv = inv[inv.present & (inv.primary | inv.sens_v10)]
    with ProcessPoolExecutor(workers) as ex:
        parts = list(ex.map(_p4_one, [r for _, r in inv.iterrows()], chunksize=4))
    out = _seed_mean(parts, inv)
    out.to_parquet(eval_dir() / "phase5_p4_levels.parquet")
    return out


def pcr_inventory() -> pd.DataFrame:
    from decision_aware.decision.pcr_bench import jobs

    inv = jobs().copy()
    inv["pcr_dir"] = [str(pcr.pcr_dir(r.dataset, r.metric, r.model, r.variant, int(r.fold),
                                      int(r.seed))) for _, r in inv.iterrows()]  # fmt: skip
    inv["pcr_present"] = [(Path(d) / "manifest.json").exists() for d in inv.pcr_dir]
    return inv


def pcr_levels(workers: int = 4) -> pd.DataFrame:
    inv = pcr_inventory()
    if not inv.pcr_present.all():
        raise RuntimeError(f"{(~inv.pcr_present).sum()} PCR partitions missing")
    with ProcessPoolExecutor(workers) as ex:
        parts = list(ex.map(_pcr_one, [r for _, r in inv.iterrows()], chunksize=4))
    out = _seed_mean(parts, inv)
    out.to_parquet(eval_dir() / "phase5_pcr_levels.parquet")
    return out


def candidates(levels: pd.DataFrame, sset: str = "primary",
               scenarios: tuple[str, ...] | None = None) -> pd.DataFrame:  # fmt: skip
    """Level-equal (E9) validation and test cost per candidate × fold (seed means already
    taken per level). Candidates: M-IND, M-BU, M-TD, PCR(λ*) and the static profiles."""
    d = levels[(levels.set == sset) & levels.policy.isin(CANDIDATE_POLICIES)]
    if scenarios is not None:
        d = d[d.scenario.isin(scenarios)]
    k = ["dataset", "metric", "lead", "scenario", "fold", "model", "method", "policy", "split"]
    eq = d.groupby(k, as_index=False, observed=True).cost_norm.mean()
    w = eq.pivot_table(index=k[:-1], columns="split", values="cost_norm", observed=True)
    w = w.reset_index().rename_axis(columns=None)
    for c in ("dataset", "metric", "scenario", "model", "method", "policy"):
        w[c] = w[c].astype(str)
    return w
