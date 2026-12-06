"""Phase 3 evaluation (RQ-A): accuracy and coherence of every route = base model × reconciliation
method, statistics for the Holm families F-REC / F-BU / F-TD, MCS over routes, and the C4
analyses. Reads the per-partition aggregates written by ``reconcile.runner``.

Sets of base forecasts (amendment v1.1 C5): ``primary`` = the primary variant of every
dataset × metric × model; ``v1.0`` = the frozen-v1.0 runs of every model (sensitivity).
Neural seeds: route metric = mean over seeds of the per-seed metric (std reported); per-origin
losses for the tests are averaged over seeds; test origins of all folds pooled in time order.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats as st

from decision_aware.eval.cache import write_output
from decision_aware.eval.stats import block_length, dm_hln, holm, mcs
from decision_aware.models.completeness import expected_partitions
from decision_aware.models.registry import primary_variant
from decision_aware.models.store import V10
from decision_aware.reconcile.runner import recon_dir
from decision_aware.settings import DOCS_FIGURES, data_paths

LEVEL_ORDER = {"cluster": 0, "domain": 1, "machine": 2}
PRACTICAL = 0.05
B_REPS = 999
METRIC_COLS = ["mae", "mse", "mase", "rmsse", "q90_f1", "q95_f1", "q95_high_mae", "q95_bias"]


def eval_dir() -> Path:
    d = data_paths().artifacts / "eval"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------------------- inventory


def inventory() -> pd.DataFrame:
    """Expected reconciliation partitions with status, set membership and manifest."""
    rows = []
    for e in expected_partitions():
        d = recon_dir(e["dataset"], e["metric"], e["model"], e["variant"], e["fold"], e["seed"])
        mp = d / "manifest.json"
        man = json.loads(mp.read_text()) if mp.exists() else {}
        prim = primary_variant(e["model"], e["dataset"], e["metric"])
        rows.append(
            {
                **{k: e[k] for k in ("dataset", "metric", "model", "variant", "fold", "seed")},
                "present": man.get("status") == "ok",
                "primary": e["variant"] == prim,
                "sens_v10": e["variant"] == V10,
                "dir": str(d),
                "n_not_estimable": len(man.get("not_estimable", {})),
                "seconds": man.get("seconds", np.nan),
            }
        )
    return pd.DataFrame(rows)


def _files(inv: pd.DataFrame, kind: str, **filters: Any) -> list[str]:
    sel = inv[inv.present]
    for k, v in filters.items():
        sel = sel[sel[k].isin(v if isinstance(v, list | tuple) else [v])]
    return [str(Path(d) / f"{kind}.parquet") for d in sel["dir"]]


def load(inv: pd.DataFrame, kind: str, **filters: Any) -> pd.DataFrame:
    import pyarrow.dataset as pds

    files = _files(inv, kind, **filters)
    if not files:
        return pd.DataFrame()
    tab = pds.dataset(files, format="parquet").to_table().unify_dictionaries()
    df = tab.to_pandas()
    for c in ("method", "split", "level", "dataset", "metric", "model", "variant"):
        if c in df:
            df[c] = df[c].astype(str)
    return df


def origin_series_set(inv: pd.DataFrame, ds: str, metric: str, sset: str) -> pd.DataFrame:
    """Seed-averaged per-origin loss for one dataset × metric and one set, aggregated in
    Arrow (the D1 tables have ~10^8 rows before averaging)."""
    import pyarrow.dataset as pds

    flag = "primary" if sset == "primary" else "sens_v10"
    files = _files(inv[inv[flag]], "origin_loss", dataset=ds, metric=metric)
    tab = pds.dataset(files, format="parquet").to_table(
        columns=["model", "method", "split", "level", "lead", "fold", "origin_idx", "loss"]
    )
    tab = tab.unify_dictionaries()
    keys = ["model", "method", "split", "level", "lead", "fold", "origin_idx"]
    g = tab.group_by(keys).aggregate([("loss", "mean")]).to_pandas()
    g = g.rename(columns={"loss_mean": "loss"})
    for c in ("model", "method", "split", "level"):
        g[c] = g[c].astype(str)
    return g.assign(set=sset, dataset=ds, metric=metric)


def tag_sets(df: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    """Duplicate rows into set ∈ {primary, v1.0} (a run valid under both appears in both)."""
    keys = ["dataset", "metric", "model", "variant"]
    flags = inv[[*keys, "primary", "sens_v10"]].drop_duplicates()
    d = df.merge(flags, on=keys)
    out = [d[d.primary].assign(set="primary"), d[d.sens_v10].assign(set="v1.0")]
    return pd.concat(out, ignore_index=True).drop(columns=["primary", "sens_v10"])


# ---------------------------------------------------------------------------- C2 tables


def route_table(nodes: pd.DataFrame) -> pd.DataFrame:
    """Level metric per route: mean over nodes → mean over folds → mean ± std over seeds."""
    n = nodes.copy()
    n["rmse"] = np.sqrt(n["mse"])
    cols = [*METRIC_COLS, "rmse"]
    key = ["set", "dataset", "metric", "model", "method", "split", "level", "lead"]
    lv = n.groupby([*key, "fold", "seed"], as_index=False, observed=True)[cols].mean()
    fm = lv.groupby([*key, "seed"], as_index=False, observed=True)[cols].mean()
    g = fm.groupby(key, observed=True)
    t = g[cols].mean()
    t = t.join(g["mase"].std().rename("mase_seed_std")).join(g.size().rename("n_seeds"))
    return t.reset_index()


def fold_table(nodes: pd.DataFrame) -> pd.DataFrame:
    key = ["set", "dataset", "metric", "model", "method", "split", "level", "lead", "fold"]
    lv = nodes.groupby([*key, "seed"], as_index=False, observed=True)["mase"].mean()
    return lv.groupby(key, as_index=False, observed=True)["mase"].mean()


def rel_vs_independent(t: pd.DataFrame, col: str = "mase") -> pd.DataFrame:
    key = ["set", "dataset", "metric", "model", "split", "level", "lead"]
    ind = t[t.method == "independent"][[*key, col]].rename(columns={col: "indep"})
    r = t.merge(ind, on=key)
    r["rel"] = r[col] / r["indep"] - 1
    return r


# -------------------------------------------------------------------------- statistics


def block_bootstrap_rel(
    A: np.ndarray, B: np.ndarray, block: int, reps: int = B_REPS, seed: int = 0
) -> np.ndarray:
    """Moving-block bootstrap of rel = mean(A)/mean(B) − 1 for paired series.
    A, B: (T, k). Returns (2, k) percentile 95 % CI. Blocks summed via cumulative sums."""
    T = A.shape[0]
    b = max(1, min(block, T))
    nb = int(np.ceil(T / b))
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, T - b + 1, size=(reps, nb))
    ca = np.vstack([np.zeros((1, A.shape[1])), np.cumsum(A, axis=0)])
    cb = np.vstack([np.zeros((1, B.shape[1])), np.cumsum(B, axis=0)])
    sa = (ca[starts + b] - ca[starts]).sum(axis=1)  # (reps, k)
    sb = (cb[starts + b] - cb[starts]).sum(axis=1)
    rel = sa / sb - 1
    return np.percentile(rel, [2.5, 97.5], axis=0)


def _test(W: pd.DataFrame, a: str, ref: str, h: int) -> tuple[float, float, float]:
    s, p = dm_hln((W[a] - W[ref]).to_numpy(), h)
    return float(W[a].mean() / W[ref].mean() - 1), s, p


def statistics(os_: pd.DataFrame, max_lead: dict[str, int], sets=("primary",)) -> dict:
    """F-REC, F-BU, F-TD (DM-HLN + Holm + block-bootstrap CIs) and MCS over routes."""
    dm_rows, mcs_rows, blocks = [], [], []
    for (sset, ds, m, lvl, h), g in os_[os_.set.isin(sets)].groupby(
        ["set", "dataset", "metric", "level", "lead"], observed=True
    ):
        g = g.assign(route=g.model + "|" + g.method)
        test = g[g.split == "test"].pivot_table(
            index=["fold", "origin_idx"], columns="route", values="loss", observed=True
        )
        test = test.dropna(axis=1, how="any").sort_index()
        val = g[g.split == "val"].pivot_table(
            index=["fold", "origin_idx"], columns="route", values="loss", observed=True
        )
        val = val.dropna(axis=1, how="any").sort_index()
        diffs = [
            (val[c] - val[c.split("|")[0] + "|independent"]).to_numpy()
            for c in val
            if not c.endswith("|independent") and c.split("|")[0] + "|independent" in val
        ]
        b = block_length(diffs, floor=max_lead[ds])
        blocks.append({"set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                       "block": b, "n_test": len(test), "n_val": len(val)})  # fmt: skip
        models = sorted({c.split("|")[0] for c in test})
        pairs = []  # (family, family_key, route_a, route_ref)
        for mod in models:
            ref = f"{mod}|independent"
            for c in test:
                if c.startswith(mod + "|") and c != ref and ref in test:
                    pairs.append(("F-REC", mod, c, ref))
            if f"{mod}|mint_shrink" in test and f"{mod}|bu" in test:
                pairs.append(("F-BU", "all", f"{mod}|mint_shrink", f"{mod}|bu"))
            if f"{mod}|bu" in test and f"{mod}|td_hist" in test:
                pairs.append(("F-TD", "all", f"{mod}|bu", f"{mod}|td_hist"))
        if pairs:
            A = np.column_stack([test[p[2]].to_numpy() for p in pairs])
            R = np.column_stack([test[p[3]].to_numpy() for p in pairs])
            ci = block_bootstrap_rel(A, R, b)
            for k, (fam, fkey, a, ref) in enumerate(pairs):
                rel, s, p = _test(test, a, ref, int(h))
                dm_rows.append({
                    "set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                    "family": fam, "family_key": fkey, "model": a.split("|")[0],
                    "method": a.split("|")[1], "reference": ref.split("|")[1], "rel": rel,
                    "ci_lo": ci[0, k], "ci_hi": ci[1, k], "dm": s, "p": p,
                })  # fmt: skip
        inc, pv = mcs(test, block=b)
        for c in test:
            mcs_rows.append({"set": sset, "dataset": ds, "metric": m, "level": lvl, "lead": h,
                             "model": c.split("|")[0], "method": c.split("|")[1],
                             "in_mcs": c in inc, "mcs_p": float(pv.get(c, np.nan)),
                             "mean_loss": float(test[c].mean()),
                             "n_routes": test.shape[1]})  # fmt: skip
    dm = pd.DataFrame(dm_rows)
    dm["p_holm"] = np.nan
    fam_key = ["set", "dataset", "metric", "level", "lead", "family", "family_key"]
    for _, idx in dm.groupby(fam_key).groups.items():
        dm.loc[idx, "p_holm"] = holm(dm.loc[idx, "p"]).to_numpy()
    dm["significant"] = dm.p_holm < 0.05
    dm["practical"] = dm.rel.abs() > PRACTICAL
    return {"dm": dm, "mcs": pd.DataFrame(mcs_rows), "blocks": pd.DataFrame(blocks)}


# ----------------------------------------------------------------------------- analyses


def bu_share(t: pd.DataFrame) -> pd.DataFrame:
    """C4.2: share of the MinT-shrink gain over independent already delivered by BU."""
    key = ["set", "dataset", "metric", "model", "split", "level", "lead"]
    p = t.pivot_table(index=key, columns="method", values="mase", observed=True).reset_index()
    p["gain_mint"] = p["independent"] - p["mint_shrink"]
    p["gain_bu"] = p["independent"] - p["bu"]
    p["bu_share"] = np.where(p.gain_mint > 0, p.gain_bu / p.gain_mint, np.nan)
    return p[[*key, "gain_mint", "gain_bu", "bu_share"]]


def lead_rankings(t: pd.DataFrame) -> pd.DataFrame:
    """C4.3: method ranking (mean rank over base models) per lead and Kendall τ between the
    first and last lead."""
    tt = t[(t.split == "test") & (t.set == "primary")].copy()
    tt["rank"] = tt.groupby(["dataset", "metric", "model", "level", "lead"], observed=True)[
        "mase"
    ].rank()
    r = tt.groupby(["dataset", "metric", "level", "lead", "method"], observed=True)["rank"].mean()
    r = r.reset_index()
    rows = []
    for (ds, m, lvl), g in r.groupby(["dataset", "metric", "level"], observed=True):
        leads = sorted(g.lead.unique())
        a = g[g.lead == leads[0]].set_index("method")["rank"]
        b = g[g.lead == leads[-1]].set_index("method")["rank"].reindex(a.index)
        tau, p = st.kendalltau(a, b)
        rows.append({"dataset": ds, "metric": m, "level": lvl, "lead_first": leads[0],
                     "lead_last": leads[-1], "kendall_tau": tau, "p": p,
                     "best_first": a.idxmin(), "best_last": b.idxmin()})  # fmt: skip
    return r, pd.DataFrame(rows)


def interaction(rel: pd.DataFrame) -> pd.DataFrame:
    """C4.4: does reconciliation help weak base models more? Spearman ρ between the base
    model's independent MASE and the relative change of each method, per cell."""
    rows = []
    sel = rel[(rel.split == "test") & (rel.set == "primary") & (rel.method != "independent")]
    for (ds, m, lvl, h, meth), g in sel.groupby(
        ["dataset", "metric", "level", "lead", "method"], observed=True
    ):
        if len(g) >= 4:
            rho, p = st.spearmanr(g.indep, g.rel)
            rows.append({"dataset": ds, "metric": m, "level": lvl, "lead": h, "method": meth,
                         "rho": rho, "p": p, "n_models": len(g)})  # fmt: skip
    return pd.DataFrame(rows)


def hour181(ol: pd.DataFrame) -> pd.DataFrame:
    """C4.7: D2 route test loss with and without the hour-181 sensitivity origins."""
    sp = json.loads((data_paths().processed / "alibaba2018" / "splits.json").read_text())
    excl = {
        (f["k"], int(o)) for f in sp["folds"] for o in f["test"].get("sensitivity_excluded_idx", [])
    }
    d = ol[(ol.dataset == "alibaba2018") & (ol.split == "test") & (ol.set == "primary")]
    mask = np.array([(f, o) in excl for f, o in zip(d.fold, d.origin_idx, strict=True)])
    key = ["metric", "model", "method", "level", "lead"]
    a = d.groupby(key, observed=True).loss.mean().rename("all")
    b = d[~mask].groupby(key, observed=True).loss.mean().rename("excl")
    out = pd.concat([a, b], axis=1).reset_index()
    out["change"] = out["excl"] / out["all"] - 1
    out.attrs["n_excluded_origins"] = int(mask.sum())
    return out


def ridge_closeness() -> pd.DataFrame:
    """C4.8 (v1.1 C1): primary Ridge vs persistence forecasts per level × lead × split:
    correlation and mean |ŷ_ridge − ŷ_persist| / persistence MAE (all folds)."""
    from decision_aware.models.store import read_partition

    rows = []
    for e in expected_partitions(models=["ridge"]):
        if e["variant"] != primary_variant("ridge", e["dataset"], e["metric"]):
            continue
        r = read_partition(e["dataset"], e["metric"], "ridge", e["fold"], 0, e["variant"])
        p = read_partition(e["dataset"], e["metric"], "persistence", e["fold"], 0, V10)
        k = ["split", "node_id", "origin_idx", "lead"]
        d = r.merge(p[[*k, "y_hat"]], on=k, suffixes=("", "_p"))
        for (split, lvl, h), g in d.groupby(["split", "level", "lead"]):
            rows.append({
                "dataset": e["dataset"], "metric": e["metric"], "variant": e["variant"],
                "fold": e["fold"], "split": split, "level": lvl, "lead": h,
                "corr": float(np.corrcoef(g.y_hat, g.y_hat_p)[0, 1]),
                "mean_abs_diff": float((g.y_hat - g.y_hat_p).abs().mean()),
                "persist_mae": float((g.y_hat_p - g.y_true).abs().mean()),
                "ridge_mae": float((g.y_hat - g.y_true).abs().mean()),
            })  # fmt: skip
    df = pd.DataFrame(rows)
    out = df.groupby(["dataset", "metric", "split", "level", "lead"], as_index=False).agg(
        corr=("corr", "mean"),
        mean_abs_diff=("mean_abs_diff", "mean"),
        persist_mae=("persist_mae", "mean"),
        ridge_mae=("ridge_mae", "mean"),
    )
    out["diff_over_persist_mae"] = out.mean_abs_diff / out.persist_mae
    out["ridge_vs_persist_mae"] = out.ridge_mae / out.persist_mae - 1
    return out


# ------------------------------------------------------------------------------- figures


def rel_figures(rel: pd.DataFrame) -> list[str]:
    """Compact 'relative change vs independent, by lead' per dataset × metric × level:
    median over base models (line) and inter-quartile range (band) per method."""
    sel = rel[(rel.split == "test") & (rel.set == "primary") & (rel.method != "independent")]
    names = []
    DOCS_FIGURES.mkdir(parents=True, exist_ok=True)
    meths = sorted(sel.method.unique())
    cmap = plt.get_cmap("tab20")
    style = {m: (cmap(i % 20), "-" if i < 10 else "--") for i, m in enumerate(meths)}
    for (ds, m), g in sel.groupby(["dataset", "metric"], observed=True):
        levels = sorted(g.level.unique(), key=lambda x: LEVEL_ORDER.get(x, 9))
        fig, axes = plt.subplots(1, len(levels), figsize=(4.4 * len(levels) + 1.4, 3.4), dpi=90,
                                 sharey=True)  # fmt: skip
        axes = np.atleast_1d(axes)
        for ax, lvl in zip(axes, levels, strict=True):
            q = (
                g[g.level == lvl]
                .groupby(["method", "lead"], observed=True)
                .rel.quantile([0.25, 0.5, 0.75])
                .unstack()
                .reset_index()
            )
            for meth, gg in q.groupby("method", observed=True):
                gg = gg.sort_values("lead")
                col, ls = style[meth]
                ax.plot(gg.lead, 100 * gg[0.5], marker="o", ms=3, lw=1, ls=ls, color=col,
                        label=meth)  # fmt: skip
                ax.fill_between(gg.lead, 100 * gg[0.25], 100 * gg[0.75], alpha=0.06,
                                color=col)  # fmt: skip
            ax.axhline(0, color="k", lw=0.6)
            for y in (-5, 5):
                ax.axhline(y, color="grey", lw=0.5, ls=":")
            ax.set_xscale("log")
            ax.set_yscale("symlog", linthresh=5)  # linear inside ±5 %, log beyond
            ax.set_title(lvl, fontsize=9)
            ax.set_xlabel("lead (steps)")
        axes[0].set_ylabel("test MASE change vs independent (%, symlog)")
        hs, ls_ = axes[0].get_legend_handles_labels()
        fig.legend(hs, ls_, fontsize=6.5, loc="center right", frameon=False)
        fig.suptitle(f"{ds} · {m} — median over base models (band: IQR); ±5 % dotted",
                     fontsize=9)  # fmt: skip
        fig.tight_layout(rect=(0, 0, 0.87, 1))
        p = DOCS_FIGURES / f"phase3_rel_{ds}_{m}.png"
        fig.savefig(p)
        plt.close(fig)
        names.append(p.name)
    return names


# ------------------------------------------------------------------------------------ run


def run() -> dict[str, Any]:
    inv = inventory()
    missing = inv[~inv.present]
    if len(missing):
        raise RuntimeError(f"{len(missing)} reconciliation partitions missing; run C1 first")
    max_lead = {
        ds: max(json.loads((data_paths().processed / ds / "splits.json").read_text())[
            "leads_steps"].values())
        for ds in inv.dataset.unique()
    }  # fmt: skip
    nodes = tag_sets(load(inv, "nodes"), inv)
    t = route_table(nodes)
    folds = fold_table(nodes)
    rel = rel_vs_independent(t)
    coh = tag_sets(load(inv, "coherence"), inv)
    ck = ["set", "dataset", "metric", "model", "method", "split", "level", "lead"]
    coh = coh.groupby(ck, as_index=False, observed=True)[["coh_abs", "coh_rel"]].mean()
    del nodes
    outs: dict[str, pd.DataFrame] = {
        "route_table": t, "fold_table": folds, "rel": rel, "coherence": coh,
        "bu_share": bu_share(t), "interaction": interaction(rel),
    }  # fmt: skip
    outs["lead_rank"], outs["lead_tau"] = lead_rankings(t)
    stats_parts: dict[str, list[pd.DataFrame]] = {"dm": [], "mcs": [], "blocks": []}
    h181 = []
    for (ds, m), _ in inv.groupby(["dataset", "metric"]):
        os_ = pd.concat(
            [origin_series_set(inv, ds, m, s) for s in ("primary", "v1.0")], ignore_index=True
        )
        r = statistics(os_, max_lead, sets=("primary", "v1.0"))
        for k in stats_parts:
            stats_parts[k].append(r[k])
        if ds == "alibaba2018":
            h181.append(hour181(os_))
        del os_
    for k, v in stats_parts.items():
        outs[k] = pd.concat(v, ignore_index=True)
    outs["hour181"] = pd.concat(h181, ignore_index=True)
    outs["ridge_closeness"] = ridge_closeness()
    outs["inventory"] = inv.drop(columns=["dir"])
    src = {Path(d).relative_to(data_paths().artifacts).as_posix(): json.loads(
        (Path(d) / "manifest.json").read_text())["outputs_sha256"]["nodes.parquet"]
        for d in inv["dir"]}  # fmt: skip
    for k, v in outs.items():
        write_output(v, eval_dir() / f"phase3_{k}.parquet", src)
    outs["figures"] = rel_figures(rel)
    return outs
