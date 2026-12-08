"""Figure 2 (single column): reconciliation accuracy. Median change in test MASE vs independent
(%) per dataset · metric · level, for six reconciliation methods (Phase 3 T1 definition)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig2_accuracy"
METHODS = ["bu", "mint_shrink", "wls_var", "mint_sample", "ols", "td_hist"]
ORDER = [("timetrack", m, lv) for m in ("cpu", "disk", "mem") for lv in ("cluster", "machine")] + [
    ("alibaba2018", m, lv) for m in ("cpu", "mem") for lv in ("cluster", "domain", "machine")
]


def data() -> pd.DataFrame:
    from decision_aware.eval.phase3_tables import method_summary

    ms = method_summary(load("phase3_rel"), load("phase3_dm"))
    ms = ms.set_index(["dataset", "metric", "level"])
    return ms.loc[ORDER, METHODS]


def make() -> dict:
    style.setup()
    t = data()
    fig, ax = plt.subplots(figsize=(style.SINGLE, 3.1))
    y = np.arange(len(t))[::-1]
    off = np.linspace(-0.3, 0.3, len(METHODS))
    for k, m in enumerate(METHODS):
        col, mk, lab = style.METHOD[m]
        ax.scatter(t[m].to_numpy(), y + off[k], s=11, marker=mk, color=col, label=lab,
                   linewidths=0.4, edgecolors="white", zorder=3)  # fmt: skip
    ax.axvline(0, color="#444444", lw=0.6)
    ax.set_xscale("symlog", linthresh=2, linscale=0.6)
    ticks = [-10, -2, 0, 2, 10, 100, 1000, 10000]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace("-", "−")))
    ax.set_xlim(-12, 3e4)
    ax.set_yticks(y, [f"{style.DS_SHORT[d]} {m} {lv}" for d, m, lv in t.index])
    ax.set_ylim(-0.7, len(t) - 0.3)
    ax.grid(axis="y", visible=False)
    for b in (5.5,):  # D1 | D2 separator
        ax.axhline(b, color="#bbbbbb", lw=0.5)
    ax.set_xlabel("median change in test MASE vs independent (%, symlog)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.42, 1.0), columnspacing=0.8,
              handletextpad=0.2, borderaxespad=0.1)  # fmt: skip
    return style.save(
        fig,
        NAME,
        {"median_rel_pct": t},
        note="Phase 3 T1 (primary set, test): median over base model × lead "
        "of the relative MASE change; negative = better than independent.",
    )
