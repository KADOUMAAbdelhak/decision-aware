"""Figure 7 (double column, five panels): violation rate vs over-provisioning per route (model ×
method, mean over leads), test, primary scenario, for M-IND / M-BU / M-TD / PCR, with the four
static profiles (p95 / p99, coherent / independent) as labelled points (Phase 5 Pareto data)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

from decision_aware.decision.core import PRIMARY
from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig7_pareto"
CELLS = [("alibaba2018", "cpu"), ("alibaba2018", "mem"), ("timetrack", "cpu"),
         ("timetrack", "disk"), ("timetrack", "mem")]  # fmt: skip
POLS = ["m_ind", "m_bu", "m_td", "pcr", "static"]
STATIC = {  # marker, filled — shape: percentile; fill: coherent (filled) / independent (open)
    "static_p95_coh": ("P", True, "static p95, coherent"),
    "static_p95_ind": ("P", False, "static p95, independent"),
    "static_p99_coh": ("X", True, "static p99, coherent"),
    "static_p99_ind": ("X", False, "static p99, independent"),
}


def data() -> pd.DataFrame:
    e = load("phase5_route_eq")
    e = e[(e.split == "test") & (e.scenario == PRIMARY) & e.policy.isin(POLS)]
    return e.groupby(["dataset", "metric", "model", "method", "policy"], as_index=False,
                     observed=True)[["viol", "over_rel", "cost"]].mean()  # fmt: skip


def make() -> dict:
    style.setup()
    pa = data()
    fig, axes = plt.subplots(1, 5, figsize=(style.DOUBLE, 1.95),
                             gridspec_kw={"wspace": 0.32})  # fmt: skip
    for ax, (ds, met) in zip(axes, CELLS, strict=True):
        g = pa[(pa.dataset == ds) & (pa.metric == met)]
        for pol in POLS[:-1]:
            col, mk, _, _ = style.POLICY[pol]
            x = g[g.policy == pol]
            ax.scatter(100 * x.viol, 100 * x.over_rel, s=4, marker=mk, color=col, alpha=0.55,
                       linewidths=0, zorder=2)  # fmt: skip
        col = style.POLICY["static"][0]
        for r in g[g.policy == "static"].itertuples():
            mk, filled, _ = STATIC[r.method]
            ax.scatter([100 * r.viol], [100 * r.over_rel], s=30, marker=mk, zorder=4,
                       facecolors=col if filled else "white", edgecolors=col if not filled
                       else "#333333", linewidths=0.9 if not filled else 0.3)  # fmt: skip
        ax.axvline(5, color="#444444", lw=0.6, ls="--")
        ax.set_xscale("log")
        ax.set_yscale("log")
        for a in (ax.xaxis, ax.yaxis):
            a.set_major_locator(LogLocator(subs=(1, 2, 5)))
            a.set_minor_formatter(NullFormatter())
            a.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_title(f"{style.DS_SHORT[ds]} {met}", fontsize=8)
        ax.set_xlabel("violation rate (%)")
    axes[0].set_ylabel("over-provisioning\n(% of level)")
    h = [Line2D([], [], ls="", marker=style.POLICY[p][1], color=style.POLICY[p][0],
                label=style.POLICY[p][3]) for p in POLS[:-1]]  # fmt: skip
    col = style.POLICY["static"][0]
    h += [Line2D([], [], ls="", marker=m, ms=5, mfc=col if f else "white", mec=col if not f
                 else "#333333", label=lab) for m, f, lab in STATIC.values()]  # fmt: skip
    h.append(Line2D([], [], color="#444444", ls="--", lw=0.6, label="SLA target 5 %"))
    fig.legend(handles=h, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.99),
               columnspacing=1.0, handletextpad=0.2)  # fmt: skip
    return style.save(
        fig,
        NAME,
        {"routes": pa},
        note="Phase 5 level-equal route table (route_eq), test, primary scenario; "
        "mean over leads per route.",
    )
