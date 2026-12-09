"""`da paper figures`: render every paper figure (PDF + PNG + JSON sidecar) and FIGURES.md."""

from __future__ import annotations

import importlib

from decision_aware.paper import inputs, style

MODULES = ["fig1_design", "fig2_accuracy", "fig3_policy_vs_recon", "fig4_nonadditivity",
           "fig5_pcr_frontier", "fig6_selector", "fig7_pareto"]  # fmt: skip


# compact single-column variants for the 6-page manuscript (paper/), Phase 7
COMPACT = ["fig3_policy_vs_recon", "fig4_nonadditivity", "fig5_pcr_frontier"]
# "scitepress": every figure at the SCITEPRESS column / text widths, for paper-closer/ (Phase 8)
VARIANTS = ("full", "compact", "scitepress")


def render(only: list[str] | None = None, variant: str | None = None) -> dict[str, dict]:
    """Render the figures. ``variant``: "full", "compact", "scitepress", or None for all."""
    out = {}
    for v in VARIANTS if variant is None else (variant,):
        for name in COMPACT if v == "compact" else MODULES:
            if only and not any(name.startswith(o) for o in only):
                continue
            inputs.reset()
            mod = importlib.import_module(f"decision_aware.paper.{name}")
            if v == "scitepress":
                sizes = style.SINGLE, style.DOUBLE
                style.SINGLE, style.DOUBLE = style.SCITEPRESS_SINGLE, style.SCITEPRESS_DOUBLE
                style.SUFFIX = "_scitepress"
                try:
                    out[mod.NAME + "_scitepress"] = mod.make()
                finally:
                    style.SINGLE, style.DOUBLE = sizes
                    style.SUFFIX = ""
            elif v == "compact":
                out[mod.NAME + "_compact"] = mod.make(v)
            else:
                out[mod.NAME] = mod.make()
    return out
