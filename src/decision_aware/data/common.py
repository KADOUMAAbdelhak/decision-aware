"""Dataset-agnostic Phase 1 steps operating on processed hierarchy panels.

Contract (written by ``hierarchy build``): for every metric ``m`` of a dataset,
``processed/<ds>/panel_<m>.parquet`` has a float column ``t`` (epoch seconds on a regular
grid of step ``dt``) and one column per hierarchy node (NaN = not observed), and
``processed/<ds>/hierarchy_<m>.json`` holds the :class:`HierarchySpec`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from rich.console import Console

from decision_aware.config import load_leads, load_splits, save_yaml
from decision_aware.data.timeline import fmt_dur, fmt_ts
from decision_aware.diagnostics.descriptive import acf_at, describe, resets, stationarity
from decision_aware.diagnostics.naive import paired_naive_comparison, persistence_mae
from decision_aware.hierarchy.spec import HierarchySpec
from decision_aware.settings import CONFIG_DIR, DOCS_FIGURES, DOCS_REPORTS, data_paths
from decision_aware.splits.folds import (
    attach_origins,
    folds_to_json,
    grid_segments,
    make_folds,
    max_feasible_folds,
)
from decision_aware.splits.leakage import check_all

console = Console()
DAY = 86400.0


def processed_dir(ds: str) -> Path:
    p = data_paths().processed / ds
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_panels(ds: str) -> dict[str, tuple[pd.DataFrame, HierarchySpec]]:
    out = {}
    for spec_path in sorted(processed_dir(ds).glob("hierarchy_*.json")):
        if spec_path.name.startswith("._"):
            continue
        m = spec_path.stem.removeprefix("hierarchy_")
        spec = HierarchySpec.from_dict(json.loads(spec_path.read_text()))
        panel = pd.read_parquet(processed_dir(ds) / f"panel_{m}.parquet")
        out[m] = (panel, spec)
    if not out:
        raise RuntimeError(f"no hierarchy panels for {ds}; run `da hierarchy build {ds}` first")
    return out


def lead_steps(dt: float) -> dict[str, int]:
    """Wall-clock lead targets -> grid steps (nearest, ≥ 1, strictly increasing)."""
    cfg = load_leads()
    out: dict[str, int] = {}
    for tgt in cfg.targets_seconds:
        if tgt == "native":
            out["native"] = 1
        else:
            out[f"{int(tgt)}s"] = max(1, round(float(tgt) / dt))
    return out


def _parse_td(s: str) -> float:
    return pd.Timedelta(s).total_seconds()


def joint_observed(
    panels: dict[str, tuple[pd.DataFrame, HierarchySpec]],
) -> tuple[np.ndarray, np.ndarray]:
    """(grid t, observed mask across ALL nodes of ALL metric hierarchies)."""
    ts = None
    obs = None
    for panel, _ in panels.values():
        t = panel["t"].to_numpy()
        if ts is None:
            ts = t
            obs = np.ones(t.size, dtype=bool)
        elif not np.array_equal(ts, t):
            raise RuntimeError("panels of one dataset must share the same grid")
        cols = [c for c in panel.columns if c != "t"]
        obs &= np.isfinite(panel[cols].to_numpy(dtype="float64")).all(axis=1)
    assert ts is not None and obs is not None
    return ts, obs


def dataset_split_params(ds: str, dt: float) -> dict[str, Any]:
    sc = load_splits()
    over = sc.datasets.get(ds, {})
    ctx_s = _parse_td(over.get("feature_context", "60min"))
    return {
        "n_folds": int(over.get("n_outer_folds", sc.n_outer_folds)),
        "test_len": round(_parse_td(over.get("test_block", sc.test_block)) / dt),
        "val_len": round(_parse_td(over.get("val_block", sc.val_block)) / dt),
        "min_train": round(_parse_td(over.get("min_initial_train", sc.min_initial_train)) / dt),
        "context": int(sc.origin_context_steps),
        "feature_context": round(ctx_s / dt),
        "embargo": round(_parse_td(over.get("embargo", sc.embargo)) / dt),
        "max_missing_run": math.floor(sc.gap_factor) - 1,
    }


def make_splits(ds: str, rm: Any) -> None:
    panels = load_panels(ds)
    t, obs = joint_observed(panels)
    dt = float(t[1] - t[0])
    leads = lead_steps(dt)
    p = dataset_split_params(ds, dt)
    seg = grid_segments(obs, p["max_missing_run"])
    lead_list = sorted(set(leads.values()))
    kmax = max_feasible_folds(
        t.size, p["test_len"], p["val_len"], p["embargo"], lead_list, p["min_train"]
    )
    k = min(p["n_folds"], kmax)
    if k < p["n_folds"]:
        console.print(f"[yellow]{ds}: only {k} folds feasible (requested {p['n_folds']})")
    folds = make_folds(
        t.size, k, p["test_len"], p["val_len"], p["embargo"], lead_list, p["min_train"]
    )
    attach_origins(folds, obs, seg, lead_list, p["context"])
    check_all(folds, obs, seg, lead_list, p["context"])
    out = folds_to_json(
        folds,
        t,
        leads,
        p["context"],
        extra={
            "dataset": ds,
            "params": p,
            "requested_folds": p["n_folds"],
            "max_feasible_folds": kmax,
            "n_observed_grid_points": int(obs.sum()),
            "n_segments": int(seg.max() + 1),
            "metrics": sorted(panels),
        },
    )
    sens = load_splits().datasets.get(ds, {}).get("sensitivity_exclude_windows", [])
    out["sensitivity_exclude_windows"] = sens
    sensitivity_flags(out, t, sens)
    path = processed_dir(ds) / "splits.json"
    path.write_text(json.dumps(out))
    rm.add_outputs([path], processed_dir(ds))
    # persist lead steps in configs/leads.yaml
    lc = load_leads().model_dump()
    lc["steps"][ds] = leads
    save_yaml(lc, CONFIG_DIR / "leads.yaml")
    _write_fold_table(ds, out, dt)


def sensitivity_flags(out: dict[str, Any], t: np.ndarray, windows: list[list[float]]) -> None:
    """Mark origins whose context or target window overlaps a pre-registered exclusion window
    (secondary sensitivity analysis; primary results keep every origin)."""
    C = out["context_steps"]
    H = max(out["leads_steps"].values())
    for f in out["folds"]:
        for name in ("train", "val", "test"):
            o = np.asarray(f[name]["origins_idx"], dtype=np.int64)
            lo, hi = t[np.maximum(o - C + 1, 0)], t[np.minimum(o + H, t.size - 1)]
            hit = np.zeros(o.size, dtype=bool)
            for a, b in windows:
                hit |= (lo <= b) & (hi >= a)
            f[name]["sensitivity_excluded_idx"] = o[hit].astype(int).tolist()


def _write_fold_table(ds: str, out: dict[str, Any], dt: float) -> None:
    rows = []
    old_path = processed_dir(ds) / "splits_phase1.json"
    old = json.loads(old_path.read_text()) if old_path.exists() else None
    for f in out["folds"]:
        rows.append(
            {
                "fold": f["k"],
                "train": f"{f['train']['start'][:16]} → {f['train']['last'][:16]}",
                "train_span_d": round(f["train"]["n_steps"] * dt / DAY, 2),
                "val": f"{f['val']['start'][:16]} → {f['val']['last'][:16]}",
                "test": f"{f['test']['start'][:16]} → {f['test']['last'][:16]}",
                "origins_train": f["train"]["n_origins"],
                "origins_val": f["val"]["n_origins"],
                "origins_test": f["test"]["n_origins"],
                "test_origin_share": round(f["test"]["n_origins"] / f["test"]["n_steps"], 3),
                "sens_excl_val": len(f["val"].get("sensitivity_excluded_idx", [])),
                "sens_excl_test": len(f["test"].get("sensitivity_excluded_idx", [])),
            }
        )
    df = pd.DataFrame(rows)
    if not df[["sens_excl_val", "sens_excl_test"]].to_numpy().any():
        df = df.drop(columns=["sens_excl_val", "sens_excl_test"])
    p = out["params"]
    f1 = out["folds"][0]["train"]
    lines = [
        f"# {ds} — outer folds (origin rule v1.0, D-021)",
        "",
        f"Grid step dt = {dt:g} s; leads (steps) = {out['leads_steps']}; "
        f"embargo = {p['embargo']} steps ({fmt_dur(p['embargo'] * dt)}) ≥ max lead.",
        f"Origin rule: origin and all targets inside the block; context of "
        f"**{out['context_steps']} steps ({fmt_dur(out['context_steps'] * dt)})** may extend into "
        "earlier data (earlier blocks, embargo) but must lie in the same gap segment as the "
        "targets; every lead's target observed for all series of all metrics. "
        f"Feature context of the lag models: {p['feature_context']} steps "
        f"({fmt_dur(p['feature_context'] * dt)}).",
        f"Requested folds {out['requested_folds']}, max feasible {out['max_feasible_folds']}. "
        "Origin counts are identical for every lead, every hierarchy series, every metric and "
        "every model (common origin set).",
        "",
        f"**Fold-1 training span: {f1['n_steps'] * dt / DAY:.2f} days** "
        f"({f1['start'][:16]} → {f1['last'][:16]}).",
        "",
        df.to_markdown(index=False),
        "",
    ]
    if old is not None:
        lines += [
            "## Comparison with the Phase 1 rule (D-004: whole window inside the block, "
            f"context {old['context_steps']} steps)",
            "",
            "| fold | Phase 1 val | Phase 1 test | v1.0 val | v1.0 test |",
            "|---:|---:|---:|---:|---:|",
        ]
        for k, f in enumerate(out["folds"]):
            of = old["folds"][k] if k < len(old["folds"]) else None
            ov = of["val"]["n_origins"] if of else "—"
            ot = of["test"]["n_origins"] if of else "—"
            lines.append(
                f"| {f['k']} | {ov} | {ot} | {f['val']['n_origins']} | {f['test']['n_origins']} |"
            )
        lines += [
            "",
            "Phase 1 folds are not comparable one-to-one where the number of folds changed "
            "(fold k of a different layout covers different days).",
            "",
        ]
    (DOCS_REPORTS / f"{ds}_folds.md").write_text("\n".join(lines))


# ----------------------------------------------------------------------------- diagnostics


def diagnostics(ds: str, rm: Any) -> None:
    """Characterisation on the fold-1 outer-train span (contained in every fold's train)."""
    panels = load_panels(ds)
    sp = json.loads((processed_dir(ds) / "splits.json").read_text())
    f1 = sp["folds"][0]["train"]
    lo, hi = f1["start_idx"], f1["end_idx_exclusive"]
    t, _obs = joint_observed(panels)
    dt = float(t[1] - t[0])
    leads = sp["leads_steps"]
    params = sp["params"]
    day = round(DAY / dt)
    rows: list[dict[str, Any]] = []
    for metric, (panel, spec) in panels.items():
        sub = panel.iloc[lo:hi]
        for lvl, node in spec.nodes():
            x = sub[node].to_numpy(dtype="float64")
            seg = grid_segments(np.isfinite(x), params["max_missing_run"])
            x_in = x.copy()
            r: dict[str, Any] = {"metric": metric, "level": lvl, "node": node}
            r.update({f"d_{k}": v for k, v in describe(x_in).items()})
            r.update({f"r_{k}": v for k, v in resets(x_in, seg).items()})
            r["acf_daily"] = acf_at(x_in, seg, day)
            for name, h in leads.items():
                r[f"acf_{name}"] = acf_at(x_in, seg, h)
                mae, n = persistence_mae(x_in, seg, h)
                r[f"pers_mae_{name}"] = mae
                r[f"pers_n_{name}"] = n
                cmp = paired_naive_comparison(x_in, seg, h, day)
                r[f"snaive_ratio_{name}"] = cmp.get("ratio_seasonal_over_persistence")
                r[f"snaive_n_{name}"] = cmp.get("n", 0)
            st = stationarity(x_in, seg)
            r.update({f"st_{k}": v for k, v in st.items()})
            # daily variability of persistence MAE (noise floor for practical relevance)
            daily = []
            for d0 in range(0, x_in.size - day + 1, day):
                xd = x_in[d0 : d0 + day]
                sd = seg[d0 : d0 + day]
                m_, n_ = persistence_mae(xd, sd, leads[list(leads)[-1]])
                if n_ > day // 4:
                    daily.append(m_)
            r["n_days_daily_mae"] = len(daily)
            r["daily_mae_cv"] = (
                float(np.std(daily, ddof=1) / np.mean(daily)) if len(daily) > 1 else float("nan")
            )
            rows.append(r)
    df = pd.DataFrame(rows)
    out = processed_dir(ds) / "characterisation.parquet"
    df.to_parquet(out)
    rm.add_outputs([out], processed_dir(ds))
    _write_characterisation(ds, df, panels, sp, lo, hi, dt, leads)


def _fig_path(name: str) -> Path:
    DOCS_FIGURES.mkdir(parents=True, exist_ok=True)
    return DOCS_FIGURES / name


def _write_characterisation(
    ds: str,
    df: pd.DataFrame,
    panels: dict[str, tuple[pd.DataFrame, HierarchySpec]],
    sp: dict[str, Any],
    lo: int,
    hi: int,
    dt: float,
    leads: dict[str, int],
) -> None:
    t = panels[next(iter(panels))][0]["t"].to_numpy()
    lines = [
        f"# {ds} — data characterisation (NOT results)",
        "",
        "All numbers are **data characterisation** on the fold-1 outer-train span "
        f"({fmt_ts(t[lo])} → {fmt_ts(t[hi - 1])} UTC, {fmt_dur((hi - lo) * dt)}), which is "
        "contained in every fold's training data. Persistence / seasonal-naive errors are used "
        "only to (i) check lead-to-step conversion, (ii) set the practical-relevance "
        "threshold, (iii) confirm or reject daily seasonality.",
        "",
        f"Grid step {dt:g} s; leads (steps): {leads}; daily lag = {round(DAY / dt)} steps.",
        "",
    ]
    # summary per metric × level
    agg_cols = {
        "n_series": ("node", "size"),
        "share_zero_median": ("d_share_zero", "median"),
        "resets_total": ("r_n_resets", "sum"),
        "acf_daily_median": ("acf_daily", "median"),
    }
    for name in leads:
        agg_cols[f"acf_{name}_median"] = (f"acf_{name}", "median")
    summ = df.groupby(["metric", "level"]).agg(**agg_cols).reset_index()
    lines += ["## Summary per metric × level", "", summ.to_markdown(index=False), ""]
    # naive error scale: persistence MAE relative to series mean
    lines += ["## Naive error scale (persistence MAE / mean level, median over series)", ""]
    rel = df.copy()
    for name in leads:
        rel[f"relMAE_{name}"] = rel[f"pers_mae_{name}"] / rel["d_mean"].abs()
    tab = rel.groupby(["metric", "level"])[[f"relMAE_{n}" for n in leads]].median()
    lines += [tab.round(4).reset_index().to_markdown(index=False), ""]
    lines += ["## Seasonal naive (daily) vs persistence — MAE ratio (median over series)", ""]
    tab2 = df.groupby(["metric", "level"])[[f"snaive_ratio_{n}" for n in leads]].median()
    lines += [tab2.round(3).reset_index().to_markdown(index=False), ""]
    lines += ["## Stationarity (longest segment; ADF + KPSS)", ""]
    if "st_summary" in df:
        tab3 = df.groupby(["metric", "level", "st_summary"]).size().rename("n").reset_index()
        lines += [tab3.to_markdown(index=False), ""]
    lines += ["## Between-day variability of daily persistence MAE (longest lead)", ""]
    tab4 = df.groupby(["metric", "level"])[["n_days_daily_mae", "daily_mae_cv"]].median()
    lines += [tab4.round(3).reset_index().to_markdown(index=False), ""]
    lines += [
        "## Per-series table",
        "",
        "Full table: `processed/" + ds + "/characterisation"
        ".parquet` (not committed). Aggregate levels:",
        "",
    ]
    keep = [
        "metric",
        "level",
        "node",
        "d_mean",
        "d_p95",
        "d_share_zero",
        "r_n_resets",
        "acf_daily",
        *[f"pers_mae_{n}" for n in leads],
        "st_summary",
    ]
    keep = [c for c in keep if c in df]
    lines += [df[df.level != "machine"][keep].round(4).to_markdown(index=False), ""]
    # figures
    for metric, (panel, spec) in panels.items():
        fig, ax = plt.subplots(figsize=(9, 2.8), dpi=90)
        top = spec.nodes()[0][1]
        tt = pd.to_datetime(panel["t"], unit="s")
        ax.plot(tt, panel[top], lw=0.4, color="#1f4e79")
        ax.axvspan(tt.iloc[lo], tt.iloc[hi - 1], color="#999", alpha=0.15, label="fold-1 train")
        ax.set_title(f"{ds} · {metric} · {top} ({spec.unit})", fontsize=9)
        ax.legend(fontsize=7, loc="upper right")
        fig.tight_layout()
        p = _fig_path(f"{ds}_{metric}_top.png")
        fig.savefig(p)
        plt.close(fig)
        lines += [f"![{metric} top](figures/{p.name})", ""]
    fig, ax = plt.subplots(figsize=(6, 3), dpi=90)
    lag_names = list(leads)
    for (metric, level), g in df.groupby(["metric", "level"]):
        ax.plot(
            [*lag_names, "daily"],
            [g[f"acf_{n}"].median() for n in lag_names] + [g["acf_daily"].median()],
            marker="o",
            label=f"{metric}/{level}",
            lw=1,
        )
    ax.set_ylabel("median ACF")
    ax.legend(fontsize=6)
    fig.tight_layout()
    p = _fig_path(f"{ds}_acf.png")
    fig.savefig(p)
    plt.close(fig)
    lines += [f"![ACF](figures/{p.name})", ""]
    (DOCS_REPORTS / f"{ds}_characterisation.md").write_text("\n".join(lines))
