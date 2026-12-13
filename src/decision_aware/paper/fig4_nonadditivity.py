"""Figure 4 (single column, two panels sharing rows): (a) non-additivity of residual quantiles at
parent nodes — Σ child margins / parent margin at q = 0.95 (PCR residuals; exploratory, FU4);
(b) test violation rate at the same parents under M-BU and M-IND, primary scenario (target 5 %)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from decision_aware.decision.core import PRIMARY
from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig4_nonadditivity"
ROWS = [("timetrack", m, "cluster") for m in ("cpu", "disk", "mem")] + [
    ("alibaba2018", m, lv) for m in ("cpu", "mem") for lv in ("cluster", "domain")
]


def data() -> tuple[pd.DataFrame, pd.DataFrame]:
    na = load("phase5_fu_nonadd_summary")
    na = na[na.q == 0.95].rename(columns={"parent_level": "level"})
    na = na[["dataset", "metric", "level", "lead", "ratio_median", "ratio_q25", "ratio_q75",
             "coverage_sum_children", "coverage_parent_own"]]  # fmt: skip
    rt = load("phase4_route_table", ["set", "dataset", "metric", "model", "policy", "split",
                                     "level", "lead", "scenario", "viol"])  # fmt: skip
    r = rt[(rt.set == "primary") & (rt.split == "test") & (rt.scenario == PRIMARY)
           & rt.policy.isin(["m_bu", "m_ind"]) & (rt.model != "static")
           & (rt.level != "machine")]  # fmt: skip
    v = (r.groupby(["dataset", "metric", "level", "lead", "policy"], observed=True).viol.median()
         * 100).rename("viol_pct").reset_index()  # fmt: skip
    return na.reset_index(drop=True), v


def make(variant: str = "full") -> dict:
    """``variant="compact"``: the 6-page manuscript version (shorter)."""
    style.setup()
    na, v = data()
    compact = variant == "compact"
    h = style.HSCALE * (1.95 if compact else 2.3)
    fig, (a, b) = plt.subplots(1, 2, figsize=(style.SINGLE, h), sharey=True,
                               gridspec_kw={"wspace": 0.08})  # fmt: skip
    y = {k: len(ROWS) - 1 - i for i, k in enumerate(ROWS)}
    for k, yy in y.items():
        g = na[(na.dataset == k[0]) & (na.metric == k[1]) & (na.level == k[2])]
        a.hlines(yy, g.ratio_q25.min(), g.ratio_q75.max(), color="#9a9a9a", lw=0.8)
        a.scatter(g.ratio_median, np.full(len(g), yy), s=40, color="#222222", marker="|",
                  zorder=3, linewidths=1.1)  # fmt: skip
        for pol, dy in (("m_bu", 0.13), ("m_ind", -0.13)):
            col, mk, _, _ = style.POLICY[pol]
            x = v[(v.dataset == k[0]) & (v.metric == k[1]) & (v.level == k[2]) & (v.policy == pol)]
            b.scatter(x.viol_pct, np.full(len(x), yy + dy), s=10, color=col, marker=mk,
                      zorder=3, linewidths=0)  # fmt: skip
    a.axvline(1, color="#444444", lw=0.6)
    a.set_xlabel("Σ child / parent margin\n(q = 0.95)")
    b.axvline(5, color="#444444", lw=0.6, ls="--")
    b.set_xlabel("test violation rate (%)\nSLA τ = 5 %, r = 10")
    b.set_xlim(0, 10.5)
    a.set_yticks(list(y.values()), [f"{style.DS_SHORT[d]} {m} {lv}" for d, m, lv in y])
    a.set_ylim(-0.6, len(ROWS) - 0.4)
    for ax in (a, b):
        ax.grid(axis="y", visible=False)
        ax.axhline(3.5, color="#bbbbbb", lw=0.5)
    a.text(0.02, 1.01, "(a)", transform=a.transAxes, fontsize=8, va="bottom")
    b.text(0.02, 1.01, "(b)", transform=b.transAxes, fontsize=8, va="bottom")
    h = [
        Line2D([], [], ls="", marker="|", color="#333333", label="ratio (median, per lead)"),
        Line2D([], [], color="#9a9a9a", lw=0.8, label="IQR range over leads"),
        Line2D([], [], ls="", marker="s", color=style.POLICY["m_bu"][0], label="M-BU"),
        Line2D([], [], ls="", marker="o", color=style.POLICY["m_ind"][0], label="M-IND"),
        Line2D([], [], ls="--", lw=0.6, color="#444444", label="target 5 %"),
    ]
    fig.legend(handles=h, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 0.93), fontsize=7,
               columnspacing=0.7, handletextpad=0.2)  # fmt: skip
    return style.save(
        fig,
        NAME + ("_compact" if compact else ""),
        {"nonadd_q95": na, "viol_parents": v},
        note="(a) PCR residuals S·ŷ_bottom, cross-fitted validation margins, q = 0.95; "
        "exploratory (FU4). (b) Phase 4 route table, primary set, test, median "
        "over base models × methods per lead.",
    )
