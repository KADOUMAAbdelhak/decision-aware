"""Figure 3 (single column): margin policy vs point reconciliation (C4.1). Per parent cell
(dataset · metric · level · lead): median |rel| (%) of the margin policy (F-DEC1, coherent
routes) against median |rel| (%) of point reconciliation (F-DEC3), with the diagonal."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, NullFormatter

from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig3_policy_vs_recon"


def data():
    c = load("phase4_check2_c41")
    return c[c.level != "machine"].reset_index(drop=True)


def make(variant: str = "full") -> dict:
    """``variant="compact"``: the 6-page manuscript version (shorter, smaller legend)."""
    style.setup()
    c = data()
    compact = variant == "compact"
    fig, ax = plt.subplots(figsize=(style.SINGLE, style.HSCALE * (2.05 if compact else 2.6)))
    lo, hi = 5e-4, 40
    ax.plot([lo, hi], [lo, hi], color="#444444", lw=0.6, ls="--", zorder=1)
    ax.text(12, 6, "policy =\nreconciliation", fontsize=7, color="#444444", ha="left", va="top")
    mk = {("timetrack", "cluster"): ("o", style.BLACK),
          ("alibaba2018", "cluster"): ("s", style.BLUE),
          ("alibaba2018", "domain"): ("D", style.VERM)}  # fmt: skip
    for (ds, lv), g in c.groupby(["dataset", "level"]):
        m, col = mk[(ds, lv)]
        for met in sorted(g.metric.unique()):
            x = g[g.metric == met]
            ax.scatter(x.recon, np.maximum(x.policy_coherent, lo), marker=m, s=16,
                       facecolors="none" if met == "mem" else col, edgecolors=col,
                       linewidths=0.8, zorder=3)  # fmt: skip
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.2, hi)
    ax.set_ylim(lo, hi)
    for a in (ax.xaxis, ax.yaxis):
        a.set_minor_formatter(NullFormatter())
        a.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("point reconciliation: median |Δ cost| (%)")
    ax.set_ylabel(
        "margin policy:\nmedian |Δ cost| (%)" if compact else "margin policy: median |Δ cost| (%)"
    )
    h = [Line2D([], [], ls="", marker=m, color=col, label=f"{style.DS_SHORT[ds]} {lv}")
         for (ds, lv), (m, col) in mk.items()]  # fmt: skip
    h += [
        Line2D([], [], ls="", marker="o", color="#444444", label="cpu / disk (filled)"),
        Line2D([], [], ls="", marker="o", mfc="none", color="#444444", label="mem (open)"),
    ]
    extra = {"ncol": 2, "columnspacing": 0.6, "borderpad": 0.3} if compact else {}
    ax.legend(handles=h, loc="lower right", fontsize=7, handletextpad=0.2, **extra)
    return style.save(
        fig,
        NAME + ("_compact" if compact else ""),
        {"c41_parents": c},
        note="Values in %; policy values below 5e-4 % are drawn at the axis floor. "
        "Primary scenario, test, coherent routes (D-040). Points above the "
        "diagonal: the policy changes cost more than reconciliation.",
    )
