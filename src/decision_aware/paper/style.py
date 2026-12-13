"""Shared figure style for the paper (IEEE two-column): sizes, fonts, palette, save + sidecar.

Palette: Okabe–Ito hues, one fixed colour per margin policy and per reconciliation method
(checked with the dataviz palette validator: adjacent-pair CVD ΔE ≥ 9.6; PCR / M-TD fall to
7.6 under deuteranopia when compared all-pairs, so every policy also has its own marker and line
style; orange and sky blue are below 3:1 contrast on white, so they always come with a marker
and a legend or direct label)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from decision_aware.paper import inputs

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "paper" / "figures"

SINGLE = 3.5  # in, IEEE single column
DOUBLE = 7.16  # in, IEEE double column
# SCITEPRESS (CLOSER, Phase 8): 7.5 cm column, 15.8 cm text width (SCITEPRESS.sty)
SCITEPRESS_SINGLE = 7.5 / 2.54
SCITEPRESS_DOUBLE = 6.221
# Springer LNCS / svproc (AINA, Phase 9): one 12.2 cm text column, so every float is full width
LNCS_WIDTH = 12.2 / 2.54
LNCS_HSCALE = 0.8  # the wider LNCS column keeps the panels legible at four fifths of the height
HSCALE = 1.0  # height factor; set by figures.render for the lncs variant only
SUFFIX = ""  # set by figures.render for the scitepress variant

DS_LABEL = {"timetrack": "D1 TimeTrack", "alibaba2018": "D2 Alibaba 2018"}
DS_SHORT = {"timetrack": "D1", "alibaba2018": "D2"}
DT_S = {"timetrack": 42.29, "alibaba2018": 60.0}  # native step (PHASE1_REPORT §4)


def lead_min(ds: str, steps: int) -> float:
    """Lead in wall-clock minutes."""
    return steps * DT_S[ds] / 60.0


def lead_label(ds: str, steps: int) -> str:
    m = lead_min(ds, steps)
    return f"{m:.0f}" if m >= 1 else f"{m:.1f}"


# --- fixed colours (Okabe–Ito) -----------------------------------------------------------
BLACK, BLUE, VERM, GREEN, ORANGE, PURPLE, SKY = (
    "#000000", "#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9")  # fmt: skip
GREY = "#808080"

POLICY = {  # colour, marker, linestyle, label
    "m_ind": (BLACK, "o", "-", "M-IND"),
    "m_bu": (BLUE, "s", "--", "M-BU"),
    "m_td": (GREEN, "^", "-.", "M-TD"),
    "pcr": (PURPLE, "D", "-", "PCR"),
    "static": (ORANGE, "P", ":", "static"),
}
METHOD = {  # colour, marker, label
    "independent": (BLACK, "o", "independent"),
    "bu": (BLUE, "s", "BU"),
    "td_hist": (GREEN, "^", "TD-hist"),
    "mint_shrink": (VERM, "v", "MinT-shrink"),
    "wls_var": (SKY, "<", "WLS-var"),
    "ols": (ORANGE, "P", "OLS"),
    "mint_sample": (PURPLE, "D", "MinT-sample"),
}
COMPARATOR = {  # selector comparators share the colour of the policy / method they stand for
    "c1_acc_mint_bu": (VERM, "v", "c1 accuracy, MinT-shrink + M-BU"),
    "c2_acc_ind_mind": (BLACK, "o", "c2 accuracy, independent + M-IND"),
    "c3_acc_bu_mbu": (BLUE, "s", "c3 accuracy, BU + M-BU"),
    "c4_best_static": (ORANGE, "P", "c4 best static"),
    "c5_no_pcr": (PURPLE, "D", "c5 selector without PCR"),
    "oracle": (GREY, "x", "oracle"),
}

RC = {
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6,
    "axes.edgecolor": "#444444",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e6e6e6",
    "grid.linewidth": 0.4,
    "xtick.major.width": 0.5,
    "ytick.major.width": 0.5,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "lines.linewidth": 1.2,
    "lines.markersize": 3.5,
    "legend.frameon": False,
    "legend.handlelength": 1.6,
    "pdf.fonttype": 42,  # embed TrueType (IEEE PDF eXpress)
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "figure.dpi": 100,
}


def setup() -> None:
    mpl.rcParams.update(RC)
    mpl.rcParams["pdf.compression"] = 9
    mpl.rcParams["svg.hashsalt"] = "decision-aware"


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    d = df.reset_index() if not isinstance(df.index, pd.RangeIndex) else df
    return json.loads(d.to_json(orient="records", double_precision=10))


def save(fig: plt.Figure, name: str, tables: dict[str, pd.DataFrame],
         extra_inputs: dict[str, str] | None = None, note: str = "") -> dict[str, Any]:  # fmt: skip
    """Write <name>.pdf (vector), <name>.png (preview, 300 dpi) and <name>.json (sidecar: the
    plotted tables, input file hashes and output hashes)."""
    OUT.mkdir(parents=True, exist_ok=True)
    name = name + SUFFIX
    pdf, png = OUT / f"{name}.pdf", OUT / f"{name}.png"
    fig.savefig(pdf, metadata={"CreationDate": None, "ModDate": None, "Producer": None,
                               "Creator": "decision-aware paper figures"})  # fmt: skip
    fig.savefig(png, dpi=300, metadata={"Software": None})
    plt.close(fig)
    side = {
        "figure": name,
        "note": note,
        "inputs": {**inputs.snapshot(), **(extra_inputs or {})},
        "tables": {k: _records(v) for k, v in tables.items()},
        "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
    }
    (OUT / f"{name}.json").write_text(json.dumps(side, indent=1, sort_keys=True) + "\n")
    return side
