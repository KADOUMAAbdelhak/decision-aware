"""`da paper figures`: render every paper figure (PDF + PNG + JSON sidecar) and FIGURES.md."""

from __future__ import annotations

import importlib

from decision_aware.paper import inputs

MODULES = ["fig1_design", "fig2_accuracy", "fig3_policy_vs_recon", "fig4_nonadditivity",
           "fig5_pcr_frontier", "fig6_selector", "fig7_pareto"]  # fmt: skip


def render(only: list[str] | None = None) -> dict[str, dict]:
    out = {}
    for name in MODULES:
        if only and not any(name.startswith(o) for o in only):
            continue
        inputs.reset()
        mod = importlib.import_module(f"decision_aware.paper.{name}")
        out[mod.NAME] = mod.make()
    return out
