"""docs/paper/FIGURES.md: figure captions. Every number in a caption is formatted from the
claims-ledger numbers or from the figure's own sidecar table, so captions cannot drift."""

from __future__ import annotations

import json

from decision_aware.paper import style
from decision_aware.paper.claims import p, r, s
from decision_aware.paper.numbers import numbers

OUT = style.ROOT / "docs" / "paper" / "FIGURES.md"


def _side(name: str) -> dict:
    return json.loads((style.OUT / f"{name}.json").read_text())


def captions(N: dict) -> list[tuple[str, str, str]]:
    c1, c3, c4, c5, c6, c8 = N["c1"], N["c3"], N["c4"], N["c5"], N["c6"], N["c8"]
    n1 = _side("fig1_design")["tables"]["counts"][0]
    f5 = {(t["dataset"], t["metric"], t["level"], t["lam"]): t
          for t in _side("fig5_pcr_frontier")["tables"]["frontier"]}  # fmt: skip

    def f5v(ds, met, lv, lam, k):
        return f5[(ds, met, lv, lam)][k]

    return [
        ("fig1_design", "double column",
         "Study design. Base forecasts from "
         f"{n1['models_D1']} (D1 TimeTrack) and {n1['models_D2']} (D2 Alibaba 2018) models are "
         f"reconciled by {n1['methods']} methods. Margins come from validation residual quantiles "
         "under four policies (M-IND, M-BU, M-TD, PCR) and static profiles. Routes are scored in "
         f"{n1['scenarios']} cost scenarios and chosen by a decision-aware selector, which is "
         f"compared with {n1['comparators']} comparators and an oracle. Rolling-origin folds: "
         f"{n1['folds_D1']} (D1), {n1['folds_D2']} (D2)."),
        ("fig2_accuracy", "single column",
         "Reconciliation accuracy: median change in test MASE vs independent base forecasts, over "
         "base models and leads (symlog axis; negative is better). The largest gains are at the "
         f"incoherent D1 cpu cluster ({p(c1['d1cpu_cluster_median_rel_pct']['bu'])} for BU, "
         f"{p(c1['d1cpu_cluster_median_rel_pct']['mint_shrink'])} for MinT-shrink), with smaller ones "
         f"at the D1 and D2 mem clusters. Machine-level gains are absent. Methods that "
         f"change the bottom series lose at machines (OLS {r(c1['machine_median_rel_pct']['ols'])}). "
         "MinT-sample is not estimable on D2 mem."),
        ("fig3_policy_vs_recon", "single column",
         "Margin policy vs point reconciliation: median |Δ cost| per parent cell (dataset · metric · "
         "level · lead), primary scenario, coherent routes. The policy effect exceeds the "
         f"reconciliation effect in {c3['D2']['coherent_policy_larger']} of {c3['D2']['cells']} D2 "
         f"cells and in {c3['D1']['coherent_policy_larger']} of {c3['D1']['cells']} D1 cells."),
        ("fig4_nonadditivity", "single column",
         "(a) Residual quantiles are not additive. At each parent, the sum of the children's "
         "q = 0.95 margins is divided by the parent's own margin, per lead (ticks), with the IQR "
         f"range over leads. At D2 domains the ratio is {r(c4['nonadd_d2_domain_ratio_q95'], 2, unit='')} "
         "(exploratory). (b) Test violation rate at the same parents, target 5 %: summing child "
         f"margins (M-BU) over-covers D2 parents ({r(c4['d2_parent_viol_mbu_pct'])})."),
        ("fig5_pcr_frontier", "double column",
         "PCR frontier over λ (0 = M-TD, 1 = M-BU), test, primary scenario: median (line) and IQR "
         "(band) over model × method × lead routes. Raising λ lowers the violation rate and raises "
         "cost. For the D2 cpu domain, violation goes from "
         f"{s(f5v('alibaba2018', 'cpu', 'domain', 0.0, 'viol_med'))} to "
         f"{s(f5v('alibaba2018', 'cpu', 'domain', 1.0, 'viol_med'))} and normalised cost from "
         f"{f5v('alibaba2018', 'cpu', 'domain', 0.0, 'cost_med'):.2f} to "
         f"{f5v('alibaba2018', 'cpu', 'domain', 1.0, 'cost_med'):.2f}. D1 cpu is nearly flat. "
         f"Under the SLA rule at r ≤ 10, the validation-chosen λ* is 0 in "
         f"{r(c5['lambda0_share_sla_r_le10'], 0, 100)} of selections. Recomputed from the stored "
         "PCR λ-grid outputs."),
        ("fig6_selector", "single column",
         "Decision-aware selector vs comparators: relative test cost, median over leads (marker) and "
         "range (line); negative means the selector is cheaper. The selector beats the accuracy-aware "
         f"c1 in all five cells ({r(c6['h3']['primary_pct'])}, primary). Against c2 it is not "
         "consistently better on D2. Against the best static profile (c4) it is cheaper by "
         f"{r([-c8['h5']['primary_pct'][1], -c8['h5']['primary_pct'][0]], 0)}."),
        ("fig7_pareto", "double column",
         "Violation rate vs over-provisioning per route (mean over leads), test, primary scenario, "
         "log axes, with the static profiles (p95 / p99, coherent / independent). On D2 and on D1 cpu "
         "and mem, static profiles reach low violation only with much larger over-provisioning than "
         "the dynamic routes. On D1 disk they are worse on both axes."),
    ]  # fmt: skip


def write() -> str:
    N = numbers()
    o = ["# Figures", "",
         "Generated by `da paper figures` (one script per figure in `src/decision_aware/paper/`). "
         "Each figure exists as a vector PDF, a PNG preview and a JSON sidecar holding the plotted "
         "table and the SHA-256 of its inputs. **Do not edit by hand.**", "",
         "Datasets are labelled D1 TimeTrack and D2 Alibaba 2018. Leads are in wall-clock minutes "
         "(D1 step 42.29 s, D2 step 60 s). Colours are Okabe–Ito, fixed per policy and per method, "
         "and every policy also has its own marker.", ""]  # fmt: skip
    for k, (name, width, cap) in enumerate(captions(N), 1):
        side = _side(name)
        o += [f"## Figure {k} — `{name}` ({width})", "",
              f"![{name}](figures/{name}.png)", "",
              f"**Fig. {k}.** {cap}", "",
              f"- Files: `figures/{name}.pdf`, `figures/{name}.png`, `figures/{name}.json`",
              f"- PDF sha256: `{side['pdf_sha256'][:16]}…`; inputs: "
              + ", ".join(f"`{x}`" for x in sorted(side["inputs"])[:6])
              + (f" (+{len(side['inputs']) - 6} more)" if len(side["inputs"]) > 6 else ""), ""]  # fmt: skip
    OUT.write_text("\n".join(o) + "\n")
    return str(OUT)
