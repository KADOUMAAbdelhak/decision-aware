"""C1 report: hyperparameters chosen on validation, read from the partition manifests.

Selection itself happens inside each wrapper's ``fit`` (validation MAE over leads and nodes,
pre-registration v1.0 §6); this module only collects what was chosen, so the report is a
by-product of the stored runs and cannot drift from them.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import pandas as pd

from decision_aware.models.completeness import expected_partitions
from decision_aware.models.registry import models_config
from decision_aware.models.store import partition_dir
from decision_aware.settings import DOCS_REPORTS


def collect() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for e in expected_partitions():
        m = partition_dir(e["dataset"], e["metric"], e["model"], e["fold"], e["seed"], e["variant"])
        p = m / "manifest.json"
        if not p.exists():
            continue
        man = json.loads(p.read_text())
        info, chosen = man.get("info", {}), man.get("chosen", {})
        r: dict[str, Any] = {
            k: e[k] for k in ("dataset", "metric", "model", "variant", "fold", "seed")
        }
        if "alpha" in chosen:
            r["choice"] = f"alpha={chosen['alpha']:g}"
        elif "num_leaves" in chosen:
            r["choice"] = f"num_leaves={chosen['num_leaves']}"
        elif "input_size" in chosen:
            r["choice"] = f"input={chosen['input_size']}"
        elif "specs" in info:
            r["choice"] = ", ".join(f"{k}:{v}" for k, v in info["specs"].items())
        elif "orders" in info:
            top = Counter(info["orders"]).most_common(3)
            r["choice"] = ", ".join(f"{k}:{v}" for k, v in top) + (
                f" (+{len(info['orders']) - 3} more)" if len(info["orders"]) > 3 else ""
            )
        else:
            r["choice"] = "—"
        grid = info.get("val_mae_grid")
        r["val_mae_grid"] = (
            "; ".join(f"{k}: {float(v):.4g}" for k, v in grid.items()) if grid else ""
        )
        if "best_iter_median" in info:
            r["extra"] = (
                f"best_iter median {info['best_iter_median']:.0f}, max {info['best_iter_max']}"
            )
        elif "best_iter" in info:
            r["extra"] = "best_iter " + ", ".join(f"h{h}:{v}" for h, v in info["best_iter"].items())
        elif "train" in info:
            tr = info["train"].get(str(chosen.get("input_size")), {})
            r["steps_run"], r["best_step"] = tr.get("steps_run"), tr.get("best_step")
            r["max_steps"] = tr.get("max_steps")
            r["extra"] = (
                f"best step {tr.get('best_step')}/{tr.get('steps_run')}, "
                f"{man.get('device')}{' (MPS→CPU fallback)' if tr.get('mps_fallback') else ''}"
            )
        else:
            r["extra"] = ""
        r["train_s"] = round(float(man.get("train_seconds", 0.0)), 1)
        rows.append(r)
    return pd.DataFrame(rows)


def _md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


def v11_section(df: pd.DataFrame) -> list[str]:
    """Amendment v1.1 outcomes (C1-C3): re-selected Ridge α on the extended grid, and
    whether early stopping now triggers before the 6,000-step cap. Under the v1.1 rules each
    rule is applied once; cells still at the edge / cap are kept and reported."""
    v = df[df["variant"] == "prereg_v1.1"]
    if v.empty:
        return []
    out = ["## Amendment v1.1 reruns", ""]
    r = v[v["model"] == "ridge"].copy()
    if len(r):
        r["alpha"] = r["choice"].str.removeprefix("alpha=").astype(float)
        g = (
            r.groupby(["dataset", "metric"])
            .agg(runs=("alpha", "size"), share_at_1e6=("alpha", lambda a: (a >= 1e6).mean()),
                 choices=("alpha", lambda a: ", ".join(
                     f"{k:g}×{n}" for k, n in a.value_counts().sort_index().items())))
            .reset_index()
        )  # fmt: skip
        g["still_at_edge"] = g["share_at_1e6"] >= 0.5
        out += [
            "Ridge, extended grid (…, 1000, 1e4, 1e5, 1e6). Still at the new upper edge in",
            "≥ 50 % of runs → kept and reported (no second extension).",
            "",
            _md(g.round(2)),
            "",
        ]
    n = v[v["steps_run"].notna()].copy() if "steps_run" in v else v.iloc[0:0]
    if len(n):
        n["no_early_stop"] = n["steps_run"] >= n["max_steps"]
        n["best_at_cap"] = n["best_step"] >= n["max_steps"]
        g = (
            n.groupby(["model", "dataset", "metric"])
            .agg(runs=("no_early_stop", "size"), cap=("max_steps", "max"),
                 share_no_early_stop=("no_early_stop", "mean"),
                 share_best_at_cap=("best_at_cap", "mean"),
                 median_steps=("steps_run", "median"), median_best=("best_step", "median"))
            .reset_index()
        )  # fmt: skip
        g["still_at_cap"] = g["share_no_early_stop"] >= 0.5
        out += [
            "Neural models, cap 6,000 steps (same patience and seeds). Shares refer to the",
            "validation-selected input size. Still at the cap in ≥ 50 % of runs → kept and",
            "reported (no second increase).",
            "",
            _md(g.round(2)),
            "",
        ]
    return out


def write_report() -> str:
    df = collect()
    if df.empty:
        raise RuntimeError("no partition manifests in the forecast store")
    fams = models_config()["families"]
    lines = [
        "# Phase 2 — hyperparameters chosen on validation (C1)",
        "",
        "Generated by `da forecast hyperparams` from the partition manifests in the forecast",
        "store. Selection rule (pre-registration v1.0 §6): validation MAE averaged over all leads",
        "and nodes, per dataset × metric × fold (× seed for neural models, D-024). ETS and",
        "ARIMA select per node by AICc on the last training segment (counts shown).",
        "",
        "## Grids",
        "",
    ]
    for name, f in fams.items():
        g = {k: v for k, v in f.items() if k not in ("only", "seeds")}
        lines.append(f"- **{name}**: {json.dumps(g) if g else 'no grid'}")
    lines += ["", "## Choice frequencies", ""]
    tuned = df[df["choice"].str.contains("=", regex=False)]
    if len(tuned):
        freq = (
            tuned.groupby(["dataset", "metric", "model", "variant", "choice"])
            .size()
            .rename("n")
            .reset_index()
        )
        lines.append(_md(freq))
    v10 = df[df["variant"] == "prereg_v1.0"]
    edge = v10[(v10["model"] == "ridge") & (v10["choice"] == "alpha=1000")]
    n_r = int((v10["model"] == "ridge").sum())
    lines += [
        "",
        f"v1.0: Ridge chose the upper grid edge α = 1000 in {len(edge)} of {n_r} partitions.",
        "",
        *v11_section(df),
        "## All partitions",
        "",
        _md(df.drop(columns=["steps_run", "best_step", "max_steps"], errors="ignore")),
        "",
    ]
    text = "\n".join(lines)
    (DOCS_REPORTS / "PHASE2_HYPERPARAMS.md").write_text(text)
    return text
