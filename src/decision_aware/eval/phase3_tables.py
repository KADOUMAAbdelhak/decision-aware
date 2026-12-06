"""Phase 3 report tables (C5): deterministic markdown summaries of the ``phase3_*`` outputs
written by ``eval.phase3.run``. ``PHASE3_REPORT.md`` quotes numbers from these tables only.

Conventions: ``rel`` = test MASE of route / test MASE of the same base model's independent
route − 1 (negative = reconciliation helps). "Better" = Holm-significant (5 %) and rel < 0;
"better ≥ 5 %" additionally |rel| > 5 % (practical-relevance threshold, v1.1 C6).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from decision_aware.eval.phase3 import eval_dir, inventory
from decision_aware.settings import DOCS_REPORTS

METHOD_ORDER = [
    "bu", "td_hist", "td_fcst", "mo", "ols", "wls_struct", "wls_var", "mint_sample",
    "mint_shrink", "mint_robust", "nn_ols", "nn_wls_var", "nn_mint_shrink", "erm",
]  # fmt: skip
KEY3 = ["dataset", "metric", "level"]
LV = {"cluster": 0, "domain": 1, "machine": 2}


def _rd(name: str) -> pd.DataFrame:
    return pd.read_parquet(eval_dir() / f"phase3_{name}.parquet")


def _sort(df: pd.DataFrame) -> pd.DataFrame:
    if "level" in df.columns:
        df = df.assign(_l=df["level"].map(LV)).sort_values(
            [c for c in ("dataset", "metric", "_l") if c in df.columns or c == "_l"]
        )
        return df.drop(columns="_l")
    return df


def _md(df: pd.DataFrame, fmt: str = ".1f") -> str:
    return df.to_markdown(index=False, floatfmt=fmt)


def _pct(s: pd.Series) -> pd.Series:
    return (100 * s).round(1)


def method_summary(rel: pd.DataFrame, dm: pd.DataFrame, sset: str = "primary") -> pd.DataFrame:
    """Median rel (%) over base models × leads, per dataset × metric × level × method."""
    r = rel[(rel.set == sset) & (rel.split == "test") & (rel.method != "independent")]
    t = r.groupby([*KEY3, "method"]).rel.median().unstack("method")
    t = _pct(t[[m for m in METHOD_ORDER if m in t.columns]])
    return _sort(t.reset_index())


def frec_counts(dm: pd.DataFrame, sset: str = "primary") -> pd.DataFrame:
    """Per method: model × lead cells significantly better ≥ 5 % / significantly worse."""
    d = dm[(dm.set == sset) & (dm.family == "F-REC")].copy()
    d["b5"] = d.significant & d.practical & (d.rel < 0)
    d["w"] = d.significant & (d.rel > 0)
    g = d.groupby([*KEY3, "method"]).agg(b5=("b5", "sum"), w=("w", "sum"), n=("p", "size"))
    g["cell"] = g.b5.astype(int).astype(str) + " / " + g.w.astype(int).astype(str)
    t = g["cell"].unstack("method")
    t = t[[m for m in METHOD_ORDER if m in t.columns]].fillna("—")
    n = g["n"].groupby(level=[0, 1, 2]).max().rename("cells")
    return _sort(t.join(n).reset_index())


def family_summary(dm: pd.DataFrame, fam: str, sset: str = "primary") -> pd.DataFrame:
    d = dm[(dm.set == sset) & (dm.family == fam)].copy()
    d["better"] = d.significant & (d.rel < 0)
    d["worse"] = d.significant & (d.rel > 0)
    d["better5"] = d.better & d.practical
    g = d.groupby(KEY3).agg(
        cells=("p", "size"), better=("better", "sum"), better_5pct=("better5", "sum"),
        worse=("worse", "sum"), median_rel_pct=("rel", "median"),
        ci_lo_median=("ci_lo", "median"), ci_hi_median=("ci_hi", "median"),
    )  # fmt: skip
    for c in ("median_rel_pct", "ci_lo_median", "ci_hi_median"):
        g[c] = _pct(g[c])
    return _sort(g.reset_index())


def d1cpu_detail(dm: pd.DataFrame) -> pd.DataFrame:
    d = dm[(dm.set == "primary") & (dm.family == "F-REC") & (dm.dataset == "timetrack")
           & (dm.metric == "cpu") & (dm.level == "cluster")
           & dm.method.isin(["bu", "wls_var", "mint_shrink", "nn_mint_shrink"])].copy()  # fmt: skip
    d["cell"] = [
        f"{100 * r:+.1f}{'*' if s else ''}" for r, s in zip(d.rel, d.significant, strict=True)
    ]
    t = d.pivot_table(index=["model", "lead"], columns="method", values="cell", aggfunc="first")
    return t.reset_index()


def bu_share_table(bs: pd.DataFrame) -> pd.DataFrame:
    b = bs[(bs.set == "primary") & (bs.split == "test")]
    g = b.groupby(KEY3).agg(
        cells=("gain_mint", "size"),
        mint_gain_cells=("bu_share", "count"),
        median_bu_share=("bu_share", "median"),
        iqr_lo=("bu_share", lambda s: s.quantile(0.25)),
        iqr_hi=("bu_share", lambda s: s.quantile(0.75)),
    )
    return _sort(g.round(2).reset_index())


def interaction_table(ia: pd.DataFrame) -> pd.DataFrame:
    d = ia[ia.method.isin(["bu", "mint_shrink", "wls_var", "td_hist", "erm"])]
    g = d.groupby([*KEY3, "method"]).agg(
        median_rho=("rho", "median"), leads_p05=("p", lambda p: int((p < 0.05).sum())),
        leads=("p", "size"),
    )  # fmt: skip
    return _sort(g.round(2).reset_index())


def d2_domain(rel: pd.DataFrame) -> pd.DataFrame:
    r = rel[(rel.set == "primary") & (rel.split == "test") & (rel.dataset == "alibaba2018")
            & rel.method.isin(["bu", "mo", "td_hist", "td_fcst", "mint_shrink"])]  # fmt: skip
    g = r.groupby(["metric", "level", "method", "lead"]).rel.median().unstack("lead")
    return _sort(_pct(g).reset_index())


def sensitivity_v10(rel: pd.DataFrame, dm: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    """Amended model cells only: rel (%) of key methods under primary (v1.1) vs v1.0 base
    forecasts, and agreement of F-REC significance direction."""
    am = inv[~inv.primary][["dataset", "metric", "model"]].drop_duplicates()
    r = rel[(rel.split == "test") & rel.method.isin(["bu", "wls_var", "mint_shrink"])]
    r = r.merge(am, on=["dataset", "metric", "model"])
    p = r.pivot_table(index=[*KEY3, "model", "method"], columns="set", values="rel",
                      aggfunc="median")  # fmt: skip
    d = dm[dm.family == "F-REC"].merge(am, on=["dataset", "metric", "model"])
    d["dir"] = np.sign(d.rel) * d.significant
    q = d.pivot_table(index=[*KEY3, "model", "method", "lead"], columns="set", values="dir")
    agree = (q["primary"] == q["v1.0"]).groupby(level=[0, 1, 2, 3, 4]).mean()
    out = p.join(agree.rename("frec_agreement"), how="left")
    out["primary"], out["v1.0"] = _pct(out["primary"]), _pct(out["v1.0"])
    out = out.reset_index().rename(columns={"primary": "rel_v11_pct", "v1.0": "rel_v10_pct"})
    return _sort(out[out.method == "mint_shrink"].drop(columns="method").round(2))


def frec_agreement_all(dm: pd.DataFrame, inv: pd.DataFrame) -> float:
    am = inv[~inv.primary][["dataset", "metric", "model"]].drop_duplicates()
    d = dm[dm.family == "F-REC"].merge(am, on=["dataset", "metric", "model"])
    d["dir"] = np.sign(d.rel) * d.significant
    q = d.pivot_table(index=[*KEY3, "model", "method", "lead"], columns="set", values="dir")
    return float((q["primary"] == q["v1.0"]).mean())


def hour181_table(h: pd.DataFrame) -> pd.DataFrame:
    """Relative change vs independent with all test origins vs without the hour-181 origins."""
    k = ["metric", "model", "level", "lead"]
    ind = h[h.method == "independent"].set_index(k)[["all", "excl"]]
    x = h[h.method != "independent"].join(ind, on=k, rsuffix="_ind")
    x["rel_all"] = x["all"] / x["all_ind"] - 1
    x["rel_excl"] = x["excl"] / x["excl_ind"] - 1
    x["shift_pp"] = 100 * (x.rel_excl - x.rel_all)
    g = x.groupby(["metric", "level"]).agg(
        median_loss_change_pct=("change", lambda s: 100 * s.median()),
        max_abs_shift_pp=("shift_pp", lambda s: s.abs().max()),
        median_abs_shift_pp=("shift_pp", lambda s: s.abs().median()),
    )
    return _sort(g.round(2).reset_index())


def foldwise(ft: pd.DataFrame) -> pd.DataFrame:
    """Share of model × lead × fold cells where the method beats independent on test MASE."""
    f = ft[(ft.set == "primary") & (ft.split == "test")]
    k = ["dataset", "metric", "model", "level", "lead", "fold"]
    ind = f[f.method == "independent"].set_index(k)["mase"].rename("ind")
    x = f[f.method.isin(["bu", "wls_var", "mint_shrink"])].join(ind, on=k)
    x["win"] = x.mase < x.ind - 1e-12
    x["rel"] = x.mase / x.ind - 1
    g = x.groupby([*KEY3, "method"]).agg(
        share_folds_better=("win", "mean"),
        worst_fold_rel_pct=("rel", lambda s: 100 * s.max()),
        best_fold_rel_pct=("rel", lambda s: 100 * s.min()),
    )
    return _sort(g.round(2).reset_index())


def peaks(rel_t: pd.DataFrame) -> pd.DataFrame:
    t = rel_t[(rel_t.set == "primary") & (rel_t.split == "test")]
    k = ["dataset", "metric", "model", "level", "lead"]
    rows = []
    for col in ("q90_f1", "q95_f1", "q95_high_mae"):
        p = t.pivot_table(index=k, columns="method", values=col)
        for m in ("bu", "wls_var", "mint_shrink"):
            d = p[m] - p["independent"] if col.endswith("f1") else p[m] / p["independent"] - 1
            g = d.groupby(level=[0, 1, 3]).median()
            for (ds, met, lvl), v in g.items():
                rows.append({"dataset": ds, "metric": met, "level": lvl, "method": m,
                             "stat": col, "value": v})  # fmt: skip
    o = pd.DataFrame(rows).pivot_table(index=[*KEY3, "method"], columns="stat", values="value")
    o["q95_high_mae"] = _pct(o["q95_high_mae"])
    o = o.rename(columns={"q90_f1": "Δq90_F1", "q95_f1": "Δq95_F1",
                          "q95_high_mae": "q95_high_MAE_rel_pct"})  # fmt: skip
    return _sort(o.round(3).reset_index())


def seed_spread(t: pd.DataFrame) -> pd.DataFrame:
    s = t[(t.set == "primary") & (t.split == "test") & (t.n_seeds > 1)].copy()
    s["cv"] = s.mase_seed_std / s.mase
    g = s.groupby([*KEY3, "model"]).cv.median().unstack("model")
    return _sort((100 * g).round(2).reset_index())


def coherence_summary(coh: pd.DataFrame, inv: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    c = coh[(coh.set == "primary") & (coh.split == "test") & (coh.method == "independent")]
    base = c.groupby(["dataset", "metric", "model"]).coh_rel.median().unstack("model")
    base = (100 * base).round(2).reset_index()
    worst: dict[str, float] = {}
    for d in inv["dir"]:
        man = json.loads((Path(d) / "manifest.json").read_text())
        for k, v in man.get("max_incoherence", {}).items():
            m = k.split("__")[0]
            if m != "independent":
                worst[m] = max(worst.get(m, 0.0), float(v))
    w = pd.DataFrame({"method": list(worst), "max_rel_incoherence": list(worst.values())})
    w = w.set_index("method").reindex([m for m in METHOD_ORDER if m in worst]).reset_index()
    return base, w


def not_estimable(inv: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    rows = []
    n_cells = 0
    for r in inv.itertuples():
        man = json.loads((Path(r.dir) / "manifest.json").read_text())
        n_cells += len(man.get("leads", []))
        for k, why in man.get("not_estimable", {}).items():
            rows.append({"dataset": r.dataset, "metric": r.metric, "model": r.model,
                         "variant": r.variant, "fold": r.fold, "seed": r.seed,
                         "lead": int(k.split("__")[1]), "reason": why})  # fmt: skip
    d = pd.DataFrame(rows)
    d["rank"] = d.reason.str.extract(r"rank (\d+/\d+)")[0]
    g = d.groupby(["dataset", "metric", "model", "variant"]).agg(
        cells=("lead", "size"), folds=("fold", lambda s: ",".join(map(str, sorted(set(s))))),
        ranks=("rank", lambda s: ", ".join(sorted(set(s), key=lambda x: int(x.split("/")[0])))),
    )  # fmt: skip
    return g.reset_index(), len(d), n_cells


def mcs_table(mcs: pd.DataFrame) -> pd.DataFrame:
    m = mcs[mcs.set == "primary"]
    rows = []
    for (ds, met, lvl, h), g in m.groupby([*KEY3, "lead"]):
        inc = g[g.in_mcs]
        best = g.loc[g.mean_loss.idxmin()]
        rows.append({
            "dataset": ds, "metric": met, "level": lvl, "lead": h, "routes": len(g),
            "in_mcs": len(inc), "base_models_in_mcs": inc.model.nunique(),
            "methods_in_mcs": inc.method.nunique(),
            "best_route": f"{best.model}|{best.method}",
            "independent_in_mcs": int((inc.method == "independent").sum()),
        })  # fmt: skip
    return _sort(pd.DataFrame(rows))


def mcs_methods(mcs: pd.DataFrame) -> pd.DataFrame:
    """Share of (base model × lead) cells whose route with each method is in the MCS."""
    m = mcs[mcs.set == "primary"]
    g = m.groupby([*KEY3, "method"]).in_mcs.mean().unstack("method")
    cols = ["independent", *[c for c in METHOD_ORDER if c in g.columns]]
    return _sort((100 * g[cols]).round(0).reset_index())


def ridge_table(rc: pd.DataFrame) -> pd.DataFrame:
    r = rc[rc.split == "test"]
    g = r.groupby(["dataset", "metric", "level"]).agg(
        corr=("corr", "mean"), diff_over_persist_mae=("diff_over_persist_mae", "mean"),
        ridge_vs_persist_mae_pct=("ridge_vs_persist_mae", lambda s: 100 * s.mean()),
    )  # fmt: skip
    return _sort(g.round(3).reset_index())


def write() -> str:
    inv = inventory()
    rel, dm, t = _rd("rel"), _rd("dm"), _rd("route_table")
    secs: list[tuple[str, str]] = []
    secs.append(("T1. Median test-MASE change vs independent (%), primary set",
                 _md(method_summary(rel, dm))))  # fmt: skip
    secs.append(("T1b. Same, v1.0 sensitivity set", _md(method_summary(rel, dm, "v1.0"))))
    secs.append(("T2. F-REC: model × lead cells significantly better by > 5 % / significantly "
                 "worse (Holm within base model)", _md(frec_counts(dm))))  # fmt: skip
    for fam, lab in (("F-BU", "MinT-shrink vs BU (rel < 0: MinT-shrink better)"),
                     ("F-TD", "BU vs TD-hist (rel < 0: BU better)")):  # fmt: skip
        secs.append((f"T3 {fam}. {lab}", _md(family_summary(dm, fam))))
    secs.append(("T4. D1 CPU cluster: rel (%) by base model and lead (* Holm-significant)",
                 d1cpu_detail(dm).to_markdown(index=False)))  # fmt: skip
    secs.append(("T5. Share of the MinT-shrink gain delivered by BU (cells with a MinT gain)",
                 _md(bu_share_table(_rd("bu_share")), ".2f")))  # fmt: skip
    secs.append(("T6. Method ranking: first vs last lead (Kendall τ of mean ranks)",
                 _md(_rd("lead_tau"), ".2f")))  # fmt: skip
    secs.append(("T7. Model × method: Spearman ρ(independent MASE, rel) over base models",
                 _md(interaction_table(_rd("interaction")), ".2f")))  # fmt: skip
    secs.append(("T8. D2: median rel (%) by lead for BU, MO, TD and MinT-shrink",
                 _md(d2_domain(rel))))  # fmt: skip
    secs.append(("T9. MCS (10 %) over all routes", _md(mcs_table(_rd("mcs")))))
    secs.append(("T10. Share (%) of base model × lead routes in the MCS, by method",
                 _md(mcs_methods(_rd("mcs")), ".0f")))  # fmt: skip
    sv = sensitivity_v10(rel, dm, inv)
    secs.append(("T11. Sensitivity: amended models, MinT-shrink rel (%) on v1.1 vs v1.0 base "
                 f"forecasts; F-REC direction agreement (overall "
                 f"{frec_agreement_all(dm, inv):.3f})", _md(sv, ".2f")))  # fmt: skip
    h = _rd("hour181")
    secs.append(("T12. Sensitivity: D2 without the hour-181 test origins",
                 _md(hour181_table(h), ".2f")))  # fmt: skip
    secs.append(("T13. Fold-wise: share of model × lead × fold cells better than independent",
                 _md(foldwise(_rd("fold_table")), ".2f")))  # fmt: skip
    secs.append(("T14. Peaks: change in q90/q95 F1 (absolute) and q95 high-load MAE (%) vs "
                 "independent, median over models × leads", _md(peaks(t), ".3f")))  # fmt: skip
    secs.append(("T15. Neural seeds: median seed std / mean of test MASE (%), independent "
                 "and reconciled routes", _md(seed_spread(t), ".2f")))  # fmt: skip
    base, worst = coherence_summary(_rd("coherence"), inv)
    secs.append(("T16a. Base-forecast incoherence: median mean |parent − Σ children| / mean "
                 "|y_parent| (%), test", _md(base, ".2f")))  # fmt: skip
    secs.append(("T16b. Reconciled forecasts: max |parent − Σ children| / max(1, |parent|) "
                 "over all partitions, leads, splits", _md(worst, ".2e")))  # fmt: skip
    secs.append(("T17. Ridge (primary) vs persistence, test", _md(ridge_table(
        _rd("ridge_closeness")), ".3f")))  # fmt: skip
    ne, n_ne, n_cells = not_estimable(inv)
    secs.append((f"T18. MinT-sample not estimable (cond > 1e10): {n_ne} of {n_cells} "
                 "partition × lead cells", _md(ne)))  # fmt: skip
    b = _rd("blocks")
    secs.append(("T19. Block lengths (validation differentials, floored at max lead)",
                 _md(b[b.set == "primary"].groupby(KEY3).block.agg(["min", "median", "max"])
                     .reset_index(), ".0f")))  # fmt: skip
    lines = [
        "# Phase 3 — tables",
        "",
        "Generated by `da reconcile tables` from the `phase3_*` evaluation outputs "
        "(`da reconcile eval`). Definitions: see `eval/phase3_tables.py`.",
        "",
    ]
    for title, body in secs:
        lines += [f"## {title}", "", body, ""]
    text = "\n".join(lines)
    (DOCS_REPORTS / "PHASE3_TABLES.md").write_text(text)
    return text
