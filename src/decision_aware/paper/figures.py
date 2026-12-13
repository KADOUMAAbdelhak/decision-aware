"""`da paper figures`: render every paper figure (PDF + PNG + JSON sidecar) and FIGURES.md."""

from __future__ import annotations

import importlib

from decision_aware.paper import inputs, style

MODULES = ["fig1_design", "fig2_accuracy", "fig3_policy_vs_recon", "fig4_nonadditivity",
           "fig5_pcr_frontier", "fig6_selector", "fig7_pareto"]  # fmt: skip


# compact single-column variants for the 6-page manuscript (paper/), Phase 7
COMPACT = ["fig3_policy_vs_recon", "fig4_nonadditivity", "fig5_pcr_frontier"]
# "scitepress": every figure at the SCITEPRESS column / text widths, for paper-closer/ (Phase 8)
# "lncs": the figures kept in the AINA paper at the LNCS text width, for paper-aina/ (Phase 9);
# Figs. 5 and 6 in compact form (two cells; four comparators) for the 12-page limit
VARIANTS = ("full", "compact", "scitepress", "lncs")
LNCS = [("fig3_policy_vs_recon", "full"), ("fig4_nonadditivity", "full"),
        ("fig5_pcr_frontier", "compact"), ("fig6_selector", "compact")]  # fmt: skip


def _resized(mod, single: float, double: float, suffix: str, variant: str = "full",
             hscale: float = 1.0) -> dict:  # fmt: skip
    """Render ``mod`` with the figure widths, height factor and file-name suffix of another
    manuscript."""
    sizes = style.SINGLE, style.DOUBLE
    style.SINGLE, style.DOUBLE, style.SUFFIX, style.HSCALE = single, double, suffix, hscale
    try:
        return mod.make(variant) if variant != "full" else mod.make()
    finally:
        style.SINGLE, style.DOUBLE = sizes
        style.SUFFIX, style.HSCALE = "", 1.0


def render(only: list[str] | None = None, variant: str | None = None) -> dict[str, dict]:
    """Render the figures. ``variant``: "full", "compact", "scitepress", "lncs", or None for all."""
    out = {}
    for v in VARIANTS if variant is None else (variant,):
        jobs = (LNCS if v == "lncs" else
                [(n, "compact") for n in COMPACT] if v == "compact" else
                [(n, "full") for n in MODULES])  # fmt: skip
        for name, mv in jobs:
            if only and not any(name.startswith(o) for o in only):
                continue
            inputs.reset()
            mod = importlib.import_module(f"decision_aware.paper.{name}")
            if v == "scitepress":
                out[mod.NAME + "_scitepress"] = _resized(
                    mod, style.SCITEPRESS_SINGLE, style.SCITEPRESS_DOUBLE, "_scitepress"
                )
            elif v == "lncs":
                key = mod.NAME + ("_compact" if mv == "compact" else "") + "_lncs"
                out[key] = _resized(
                    mod, style.LNCS_WIDTH, style.LNCS_WIDTH, "_lncs", mv, style.LNCS_HSCALE
                )
            elif v == "compact":
                out[mod.NAME + "_compact"] = mod.make(v)
            else:
                out[mod.NAME] = mod.make()
    return out
