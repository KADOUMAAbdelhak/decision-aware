"""Figure 5 (double column, 2 × 3): PCR frontier over λ ∈ {0, 0.1, …, 1} for the D2 cpu domain,
D2 mem domain and D1 cpu cluster levels. Top: test violation rate; bottom: test normalised cost.
λ = 0 is M-TD, λ = 1 is M-BU. Primary scenario (SLA τ = 5 %, r = 10), primary base-forecast set.

This is the one paper number recomputed from stored PCR outputs (brief C2.4): the per-λ level
aggregates in each partition's ``grid.parquet`` (row set "test"). Per route (model × method ×
lead) the fold / seed mean is taken first, then the median and IQR over routes. The aggregate is
cached under ``artifacts/paper/`` keyed by the SHA-256 of every grid file read."""

from __future__ import annotations

import hashlib
import json

import matplotlib.pyplot as plt
import pandas as pd
import pyarrow.parquet as pq

from decision_aware.decision.core import PRIMARY
from decision_aware.decision.pcr import pcr_dir
from decision_aware.paper import style
from decision_aware.paper.inputs import load, sha256
from decision_aware.settings import data_paths

NAME = "fig5_pcr_frontier"
PANELS = [("alibaba2018", "cpu", "domain"), ("alibaba2018", "mem", "domain"),
          ("timetrack", "cpu", "cluster")]  # fmt: skip


def grid_files() -> list[tuple[tuple, object]]:
    inv = load("phase4_inventory")
    inv = inv[inv.primary & (inv.model != "static")]
    out = []
    for ds, met, lv in PANELS:
        for r in inv[(inv.dataset == ds) & (inv.metric == met)].itertuples():
            p = pcr_dir(ds, met, r.model, r.variant, int(r.fold), int(r.seed)) / "grid.parquet"
            out.append(((ds, met, lv, r.model, r.variant, int(r.fold), int(r.seed)), p))
    return out


def data() -> tuple[pd.DataFrame, dict[str, str]]:
    files = grid_files()
    missing = [str(p) for _, p in files if not p.exists()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} PCR grid files missing, e.g. {missing[0]}")
    hashes = {str(p.relative_to(data_paths().artifacts)): sha256(p) for _, p in files}
    key = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:16]
    cache = data_paths().artifacts / "paper" / f"{NAME}_{key}.parquet"
    if cache.exists():
        return pd.read_parquet(cache), hashes
    parts = []
    for (ds, met, lv, model, _variant, fold, seed), p in files:
        t = pq.read_table(p, columns=["lead", "method", "rowset", "scenario", "level", "lam",
                                      "cost_norm", "viol"],
                          filters=[("rowset", "==", "test"), ("scenario", "==", PRIMARY),
                                   ("level", "==", lv)]).to_pandas()  # fmt: skip
        t = t.assign(dataset=ds, metric=met, model=model, fold=fold, seed=seed)
        parts.append(
            t[
                [
                    "dataset",
                    "metric",
                    "level",
                    "model",
                    "method",
                    "lead",
                    "fold",
                    "seed",
                    "lam",
                    "cost_norm",
                    "viol",
                ]
            ].astype({"method": str, "level": str})
        )
    g = pd.concat(parts, ignore_index=True)
    route = g.groupby(["dataset", "metric", "level", "model", "method", "lead", "lam"],
                      observed=True)[["cost_norm", "viol"]].mean().reset_index()  # fmt: skip
    agg = route.groupby(["dataset", "metric", "level", "lam"]).agg(
        n_routes=("viol", "size"),
        viol_med=("viol", "median"), viol_q25=("viol", lambda v: v.quantile(0.25)),
        viol_q75=("viol", lambda v: v.quantile(0.75)),
        cost_med=("cost_norm", "median"), cost_q25=("cost_norm", lambda v: v.quantile(0.25)),
        cost_q75=("cost_norm", lambda v: v.quantile(0.75))).reset_index()  # fmt: skip
    cache.parent.mkdir(parents=True, exist_ok=True)
    agg.to_parquet(cache, index=False)
    return agg, hashes


COMPACT = [
    PANELS[0],
    PANELS[2],
]  # D2 cpu domain (widest frontier), D1 cpu cluster (λ* = 1 most often)


def make(variant: str = "full") -> dict:
    """``variant="compact"``: single column, the two most informative cells (COMPACT)."""
    style.setup()
    agg, hashes = data()
    compact = variant == "compact"
    panels = COMPACT if compact else PANELS
    fig, axes = plt.subplots(
        2,
        len(panels),
        figsize=(style.SINGLE, style.HSCALE * 2.45) if compact else (style.DOUBLE, 2.9),
        sharex=True,
        gridspec_kw={"hspace": 0.12, "wspace": 0.42 if compact else 0.28},
    )
    col = style.POLICY["pcr"][0]
    for j, (ds, met, lv) in enumerate(panels):
        g = agg[(agg.dataset == ds) & (agg.metric == met) & (agg.level == lv)].sort_values("lam")
        for i, (k, sc) in enumerate((("viol", 100.0), ("cost", 1.0))):
            ax = axes[i, j]
            ax.fill_between(g.lam, sc * g[f"{k}_q25"], sc * g[f"{k}_q75"], color=col, alpha=0.18,
                            linewidth=0)  # fmt: skip
            ax.plot(g.lam, sc * g[f"{k}_med"], color=col, marker="D", ms=2.6, lw=1.1)
            for lam, pol in ((0.0, "m_td"), (1.0, "m_bu")):
                c, m, _, lab = style.POLICY[pol]
                yv = sc * float(g.loc[g.lam == lam, f"{k}_med"].iloc[0])
                ax.scatter([lam], [yv], marker=m, s=26, color=c, zorder=4, edgecolors="white",
                           linewidths=0.5)  # fmt: skip
                if i == 0 and j == 0:
                    ax.annotate(
                        lab,
                        (lam, yv),
                        xytext=(4, 4) if lam == 0 else ((-5, 3) if compact else (-2, -9)),
                        textcoords="offset points",
                        fontsize=7,
                        ha="left" if lam == 0 else "right",
                    )
            if i == 0:
                ax.axhline(5, color="#444444", lw=0.6, ls="--")
                lab = style.DS_SHORT[ds] if compact else style.DS_LABEL[ds]
                ax.set_title(f"{lab} · {met} · {lv}", fontsize=8)
        axes[1, j].set_xlabel("λ" if compact else "λ (0 = M-TD, 1 = M-BU)")
        axes[1, j].set_xticks([0, 0.5, 1] if compact else [0, 0.25, 0.5, 0.75, 1])
    axes[0, 0].set_ylabel("violation rate (%)")
    axes[1, 0].set_ylabel("normalised cost")
    axes[0, -1].text(1.0, 5.2, "target 5 %", fontsize=7, ha="right", va="bottom", color="#444444")
    keep = (
        agg.set_index(["dataset", "metric", "level"]).loc[panels].reset_index() if compact else agg
    )
    return style.save(
        fig,
        NAME + ("_compact" if compact else ""),
        {"frontier": keep},
        extra_inputs=hashes,
        note="Recomputed from stored PCR grid.parquet (row set test, primary "
        "scenario); fold/seed mean per route, then median and IQR over "
        "model × method × lead routes.",
    )
