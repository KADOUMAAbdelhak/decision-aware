"""Figure 1 (double column): study design. Pipeline from data to selection, with the counts read
from the stored evaluation outputs (models, methods, folds, scenarios, comparators)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from decision_aware.paper import style
from decision_aware.paper.inputs import load

NAME = "fig1_design"


def data() -> pd.DataFrame:
    inv = load("phase4_inventory")
    inv = inv[inv.primary & (inv.model != "static")]
    rel = load("phase3_rel", ["method"])
    rt = load("phase4_route_table", ["scenario", "policy"])
    sel = load("phase5_selection_summary", ["who"])
    comps = sorted(w for w in sel.who.unique() if w[:2] in {"c1", "c2", "c3", "c4", "c5"})
    return pd.DataFrame([{
        "models_D1": inv[inv.dataset == "timetrack"].model.nunique(),
        "models_D2": inv[inv.dataset == "alibaba2018"].model.nunique(),
        "folds_D1": inv[inv.dataset == "timetrack"].fold.nunique(),
        "folds_D2": inv[inv.dataset == "alibaba2018"].fold.nunique(),
        "methods": rel.method.nunique(),
        "scenarios": rt.scenario.nunique(),
        "comparators": len({c[:2] for c in comps}),
    }])  # fmt: skip


def _box(ax, x, y, w, h, head, body, col, k=1.0):
    """``k`` scales the fonts with the figure width (1 at the IEEE double-column width)."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.003,rounding_size=0.012",
                                linewidth=0.7, edgecolor=col, facecolor="white"))  # fmt: skip
    band = "round,pad=0.003,rounding_size=0.012"
    ax.add_patch(FancyBboxPatch((x, y + h - 0.13), w, 0.13, boxstyle=band, linewidth=0,
                                facecolor=col, alpha=0.14))  # fmt: skip
    ax.text(x + w / 2, y + h - 0.065, head, ha="center", va="center", fontsize=8 * k,
            fontweight="bold")  # fmt: skip
    ax.text(x + 0.006, y + h - 0.16, body, ha="left", va="top", fontsize=7 * k, linespacing=1.18)


def make() -> dict:
    style.setup()
    n = data().iloc[0]
    fig, ax = plt.subplots(figsize=(style.DOUBLE, 2.05))
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    w, h, y, gap = 0.148, 0.9, 0.04, 0.018
    boxes = [
        ("Data", "D1 TimeTrack:\n cluster →\n 7 machines\n (cpu, disk, mem)\nD2 Alibaba 2018:\n"
                 " cluster → domains\n → machines\n (cpu, mem)\n"
                 f"folds: {n.folds_D1} / {n.folds_D2}", style.GREY),
        ("Base forecasts", f"{n.models_D1} (D1) / {n.models_D2} (D2):\npersistence,\n"
                           "sNaive, ETS,\nARIMA, Ridge,\nLightGBM (2),\nChronos-Bolt,\n"
                           "DLinear, PatchTST,\niTransformer", style.BLACK),
        ("Reconciliation", f"{n.methods} methods:\nindependent, BU,\nTD-hist, TD-fcst,\n"
                           "OLS, WLS (2),\nMinT (3), NN (3),\nMO, ERM\naccuracy: MASE",
         style.METHOD["mint_shrink"][0]),
        ("Margins", "type-7 residual\nquantiles, cross-\nfitted on validation\n"
                    "M-IND, M-BU,\nM-TD,\nPCR (λ = 0…1),\nstatic p95 / p99",
         style.POLICY["pcr"][0]),
        ("Decision cost", f"{n.scenarios} scenarios:\nSLA τ = 1, 5 %\n× r = 1, 5, 10, 20;\n"
                          "cost-matched (4 r)\nprimary: τ = 5 %,\nr = 10",
         style.POLICY["m_bu"][0]),
        ("Selection", "route = model ×\nmethod × policy,\nchosen on\nvalidation cost;\n"
                      f"vs {n.comparators} comparators\nand an oracle;\nHolm, MCS,\n"
                      "≥ 75 % rule", style.POLICY["m_td"][0]),
    ]  # fmt: skip
    for i, (head, body, col) in enumerate(boxes):
        x = 0.004 + i * (w + gap)
        _box(ax, x, y, w, h, head, body, col, k=min(1.0, style.DOUBLE / 7.16))
        if i:
            ax.add_patch(FancyArrowPatch((x - gap - 0.001, y + h / 2), (x - 0.003, y + h / 2),
                                         arrowstyle="-|>", mutation_scale=7, lw=0.7,
                                         color="#444444"))  # fmt: skip
    return style.save(
        fig,
        NAME,
        {"counts": data()},
        note="Counts read from the stored inventory, Phase 3 / 4 / 5 outputs.",
    )
