"""`da paper figures`: render every paper figure (PDF + PNG + JSON sidecar) and FIGURES.md."""

from __future__ import annotations

import importlib

from decision_aware.paper import inputs

MODULES = ["fig1_design", "fig2_accuracy", "fig3_policy_vs_recon", "fig4_nonadditivity",
           "fig5_pcr_frontier", "fig6_selector", "fig7_pareto"]  # fmt: skip


# compact single-column variants for the 6-page manuscript (paper/), Phase 7
COMPACT = ["fig3_policy_vs_recon", "fig4_nonadditivity", "fig5_pcr_frontier"]
VARIANTS = ("full", "compact")


def render(only: list[str] | None = None, variant: str | None = None) -> dict[str, dict]:
    """Render the figures. ``variant``: "full", "compact", or None for both."""
    out = {}
    for v in VARIANTS if variant is None else (variant,):
        for name in MODULES if v == "full" else COMPACT:
            if only and not any(name.startswith(o) for o in only):
                continue
            inputs.reset()
            mod = importlib.import_module(f"decision_aware.paper.{name}")
            key = mod.NAME + ("_compact" if v == "compact" else "")
            out[key] = mod.make(v) if v == "compact" else mod.make()
    return out
