"""Figure 6 (single column): decision-aware selector vs comparators. Relative test cost of the
selector against each comparator, (selector − comparator) / comparator in %, per lead (dots) and
median over leads (marker with outline); primary scenario, primary set, fold mean (Phase 5 T8)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from decision_aware.decision.core import PRIMARY
from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig6_selector"
CELLS = [("alibaba2018", "cpu"), ("alibaba2018", "mem"), ("timetrack", "cpu"),
         ("timetrack", "disk"), ("timetrack", "mem")]  # fmt: skip
WHO = list(style.COMPARATOR)
# compact (AINA/LNCS, Phase 9): c1, c2, c4 and the oracle; c3 is a figure-only comparator and c5 is
# the H4 contrast, reported in the outcome table
COMPACT_WHO = ["c1_acc_mint_bu", "c2_acc_ind_mind", "c4_best_static", "oracle"]


def data() -> pd.DataFrame:
    s = load("phase5_selection_summary")
    s = s[(s.set == "primary") & (s.scenario == PRIMARY)]
    w = s.pivot_table(index=["dataset", "metric", "lead"], columns="who", values="test")
    rel = pd.DataFrame({c: 100 * (w["selector"] - w[c]) / w[c] for c in WHO})
    return rel.reset_index().melt(id_vars=["dataset", "metric", "lead"], var_name="comparator",
                                  value_name="rel_pct")  # fmt: skip


def make(variant: str = "full") -> dict:
    """``variant="compact"``: four comparators (COMPACT_WHO) and a shorter panel."""
    style.setup()
    compact = variant == "compact"
    who_list = COMPACT_WHO if compact else WHO
    d = data()
    d = d[d.comparator.isin(who_list)]
    fig, ax = plt.subplots(figsize=(style.SINGLE, style.HSCALE * (2.4 if compact else 2.9)))
    off = np.linspace(*((0.27, -0.27) if compact else (0.3, -0.3)), len(who_list))
    for i, (ds, met) in enumerate(CELLS):
        y0 = len(CELLS) - 1 - i
        for k, who in enumerate(who_list):
            col, mk, _ = style.COMPARATOR[who]
            g = d[(d.dataset == ds) & (d.metric == met) & (d.comparator == who)]
            yy = y0 + off[k]
            ax.hlines(yy, g.rel_pct.min(), g.rel_pct.max(), color=col, lw=0.7, alpha=0.8)
            ax.scatter([g.rel_pct.median()], [yy], marker=mk, s=16, color=col, zorder=3,
                       linewidths=0.9 if mk == "x" else 0.4,
                       edgecolors=None if mk == "x" else "white")  # fmt: skip
    ax.axvline(0, color="#444444", lw=0.6)
    ax.set_yticks(range(len(CELLS))[::-1], [f"{style.DS_SHORT[a]} {b}" for a, b in CELLS])
    ax.set_ylim(-0.6, len(CELLS) - 0.4)
    ax.grid(axis="y", visible=False)
    ax.axhline(2.5, color="#bbbbbb", lw=0.5)
    ax.set_xlabel("selector vs comparator: relative test cost (%)\n(< 0: selector cheaper)")
    h = [Line2D([], [], ls="-", lw=0.7, marker=m, color=c, label=lab)
         for c, m, lab in (style.COMPARATOR[w] for w in who_list)]  # fmt: skip
    ax.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7,
              columnspacing=0.6, handletextpad=0.3)  # fmt: skip
    return style.save(
        fig,
        NAME + ("_compact" if compact else ""),
        {"rel_pct": d},
        note="Marker: median over leads; line: range over leads. Phase 5 selection "
        "summary (fold mean of test normalised cost).",
    )
