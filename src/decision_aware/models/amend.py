"""Pre-registration amendment v1.1, rules A2: which cells trigger, from validation-side
diagnostics stored in the v1.0 partition manifests (nothing here reads test data).

* Grid-boundary rule: per family × dataset × metric, the validation-selected value of a tuned
  hyperparameter equals an endpoint of its pre-declared grid in >= 50 % of runs. Two-point grids
  are exempt (every choice is an endpoint, so the rule carries no information; author decision
  2026-12-05, D-029). Runs = partitions (folds, × seeds for neural); the value is chosen once
  per partition (validation MAE averaged over leads and nodes, prereg §6).
* Training-budget rule: per neural family × dataset × metric, early stopping did not trigger
  before the step cap (``steps_run == cap`` for the selected input size) in >= 50 % of runs.

``plan()`` recomputes the triggers; ``check_config()`` fails if ``configs/models.yaml``
(the frozen v1.1 cell list) disagrees with them.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from decision_aware.models.completeness import expected_partitions
from decision_aware.models.registry import models_config
from decision_aware.models.store import V10, V11, partition_dir
from decision_aware.settings import DOCS_REPORTS

THRESHOLD = 0.5
NEURAL = ("dlinear", "patchtst", "itransformer")
NEW_CAP = 6000
GRID_KEYS = {"alpha": "alpha", "num_leaves": "num_leaves", "input_size": "input_sizes"}


def v10_runs() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for e in expected_partitions(variants=(V10,)):
        d = partition_dir(e["dataset"], e["metric"], e["model"], e["fold"], e["seed"], V10)
        p = d / "manifest.json"
        if not p.exists():
            continue
        m = json.loads(p.read_text())
        ch, cfg, info = m.get("chosen", {}), m["config"], m.get("info", {})
        r: dict[str, Any] = {k: e[k] for k in ("dataset", "metric", "model", "fold", "seed")}
        for key, gkey in GRID_KEYS.items():
            if key in ch:
                grid = [float(x) for x in cfg[gkey]]
                v = float(ch[key])
                r.update(
                    param=key,
                    value=v,
                    grid_n=len(grid),
                    at_lo=v == min(grid),
                    at_hi=v == max(grid),
                )
        if "train" in info:
            t = info["train"][str(ch["input_size"])]
            cap = int(t.get("max_steps", 2000))
            r.update(
                steps_run=t["steps_run"],
                best_step=t["best_step"],
                cap=cap,
                no_early_stop=t["steps_run"] >= cap,
                best_at_cap=t["best_step"] >= cap,
                train_s={k: v["train_seconds"] for k, v in info["train"].items()},
                best={k: v["best_step"] for k, v in info["train"].items()},
                ran={k: v["steps_run"] for k, v in info["train"].items()},
                predict_s=m.get("predict_seconds", 0.0),
            )
        rows.append(r)
    return pd.DataFrame(rows)


def grid_rule(runs: pd.DataFrame) -> pd.DataFrame:
    t = runs.dropna(subset=["param"])
    g = (
        t.groupby(["model", "dataset", "metric", "param"])
        .agg(
            runs=("value", "size"),
            grid_n=("grid_n", "max"),
            share_lo=("at_lo", "mean"),
            share_hi=("at_hi", "mean"),
        )
        .reset_index()
    )
    g["exempt"] = g.grid_n <= 2
    g["edge"] = None
    g.loc[~g.exempt & (g.share_hi >= THRESHOLD), "edge"] = "upper"
    g.loc[~g.exempt & (g.share_lo >= THRESHOLD), "edge"] = "lower"
    g["triggered"] = g.edge.notna()
    return g


def budget_rule(runs: pd.DataFrame) -> pd.DataFrame:
    t = runs[runs.model.isin(NEURAL)]
    g = (
        t.groupby(["model", "dataset", "metric"])
        .agg(
            runs=("steps_run", "size"),
            share_no_early_stop=("no_early_stop", "mean"),
            share_best_at_cap=("best_at_cap", "mean"),
        )
        .reset_index()
    )
    g["triggered"] = g.share_no_early_stop >= THRESHOLD
    return g


def project_hours(runs: pd.DataFrame, budget: pd.DataFrame) -> pd.DataFrame:
    """Rerun time at a 6,000-step cap from the v1.0 per-step training time.

    For every trained input size: a run that early-stopped is assumed to stop at the same step;
    a run that hit the cap continues to (low) best_step + patience (no further improvement),
    (central) 6,000 if its best checkpoint was at the cap, else best_step + patience,
    (high) 6,000. Prediction time is added unchanged."""
    from decision_aware.models.neural import MAX_STEPS, PATIENCE, VAL_EVERY

    trig = budget[budget.triggered][["model", "dataset", "metric"]]
    t = runs.merge(trig, on=["model", "dataset", "metric"])
    out = []
    for r in t.itertuples():
        lo = mid = hi = 0.0
        for k, sec in r.train_s.items():
            ran, best = r.ran[k], r.best[k]
            sps = sec / max(ran, 1)
            if ran < MAX_STEPS:
                s_lo = s_mid = s_hi = ran
            else:
                stop = min(NEW_CAP, max(MAX_STEPS, best + PATIENCE * VAL_EVERY))
                s_lo, s_hi = stop, NEW_CAP
                s_mid = NEW_CAP if best >= MAX_STEPS else stop
            lo, mid, hi = lo + sps * s_lo, mid + sps * s_mid, hi + sps * s_hi
        out.append(
            {
                "model": r.model,
                "dataset": r.dataset,
                "metric": r.metric,
                "low_h": (lo + r.predict_s) / 3600,
                "central_h": (mid + r.predict_s) / 3600,
                "high_h": (hi + r.predict_s) / 3600,
            }
        )
    return pd.DataFrame(out).groupby(["model", "dataset", "metric"]).sum().reset_index()


def plan() -> dict[str, pd.DataFrame]:
    runs = v10_runs()
    grid, budget = grid_rule(runs), budget_rule(runs)
    return {"runs": runs, "grid": grid, "budget": budget, "hours": project_hours(runs, budget)}


def triggered_cells(p: dict[str, pd.DataFrame]) -> dict[str, set[tuple[str, str]]]:
    cells: dict[str, set[tuple[str, str]]] = {}
    for df in (p["grid"], p["budget"]):
        for r in df[df.triggered].itertuples():
            cells.setdefault(r.model, set()).add((r.dataset, r.metric))
    return cells


def check_config(p: dict[str, pd.DataFrame]) -> list[str]:
    """Differences between the computed triggers and the frozen v1.1 cell list."""
    want = triggered_cells(p)
    have = {
        m: {tuple(c) for c in a["cells"]}
        for m, a in models_config().get("amendments", {}).get(V11, {}).items()
    }
    errs = []
    for m in sorted(set(want) | set(have)):
        if want.get(m, set()) != have.get(m, set()):
            w, h = sorted(want.get(m, set())), sorted(have.get(m, set()))
            errs.append(f"{m}: rules give {w}, config {h}")
    return errs


def _md(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False, floatfmt=".2f")


def write_report(p: dict[str, pd.DataFrame]) -> str:
    grid, budget, hours = p["grid"], p["budget"], p["hours"]
    tot = hours[["low_h", "central_h", "high_h"]].sum()
    fam = hours.groupby("model")[["low_h", "central_h", "high_h"]].sum().reset_index()
    trig = ", ".join(
        f"{r.model} {r.dataset}/{r.metric} ({r.edge})" for r in grid[grid.triggered].itertuples()
    )
    grid = grid.assign(grid_n=grid.grid_n.astype(int))
    lines = [
        "# Phase 3 — rerun plan under pre-registration amendment v1.1 (A2/A3)",
        "",
        "Generated by `da forecast amend-plan` from the **v1.0 partition manifests** (validation",
        "selections and training logs only). Rules and thresholds: `PREREGISTRATION.md` v1.1.",
        "",
        "## Grid-boundary rule",
        "",
        "Share of runs whose validation-selected value is the lower / upper grid endpoint.",
        "Two-point grids are exempt (D-029): every choice is an endpoint.",
        "",
        _md(grid),
        "",
        f"Triggered: {int(grid.triggered.sum())} family × dataset × metric cells ({trig}).",
        "",
        "## Training-budget rule",
        "",
        "Share of runs (folds × seeds) whose selected input size ran to the 2,000-step cap without",
        "early stopping; for information, the share whose best checkpoint was at the cap.",
        "",
        _md(budget),
        "",
        f"Triggered: {int(budget.triggered.sum())} of {len(budget)} neural cells.",
        "",
        "## Projected rerun hours (6,000-step cap, same patience and seeds)",
        "",
        "Per-step time from the v1.0 logs. Low: a run that hit the cap stops at best step +",
        "patience (1,000 steps). Central: as low, except runs whose best checkpoint was at the cap",
        "run the full 6,000 steps. High: every capped run runs 6,000 steps. Ridge reruns take",
        "seconds and are omitted.",
        "",
        _md(hours),
        "",
        _md(fam),
        "",
        f"**Total: low {tot.low_h:.1f} h, central {tot.central_h:.1f} h, "
        f"high {tot.high_h:.1f} h.**",
        "Gate (A3): total > 20 h or any family > 12 h. The high bound exceeds the gate; the",
        "author decided on 2026-12-05 to run the literal rule (D-029).",
        "",
    ]
    text = "\n".join(lines)
    (DOCS_REPORTS / "PHASE3_RERUN_PLAN.md").write_text(text)
    return text
