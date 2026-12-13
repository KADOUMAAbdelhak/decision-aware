# Outline: AINA 2027 paper (Phase 9)

**Paper:** "When Does Coherence Pay? Decision-Aware Evaluation of Hierarchical Forecasts for Cloud
Capacity Reservation".
- **Venue:** AINA 2027, main conference (EDAS track T07 Cloud and Services Computing).
- **Template:** Springer LNCS, `llncs.cls` v2.25 (2026/09/03) and `splncs04.bst`, single column,
  12.2 cm × 19.3 cm text block.
- **Hard limit:** 12 pages including figures, tables and references, in both modes. No paid extra
  pages.
- **Source text:** the final CLOSER text (`paper-closer/`), condensed. No new results and no new
  ledger entries.

**Process note.** The budget below was planned in this session at the start of the
condensation, before the cuts, and written to this file afterwards. The first full build was 16
pages; the cuts followed the brief's cut order (see `docs/reports/PHASE9_REPORT.md`, section 5).

## Page budget: planned against actual

Actual spans are measured on the named PDF from heading to heading, so a span includes any float
that LaTeX placed inside it. Floats are counted in the Results budget, but Table 1 and Fig. 3 land
on the Discussion page, and Fig. 4 on the Threats page.

| § | Content | Ledger IDs | Planned (pages) | Actual (pages) |
|---|---|---|---|---|
| Title, authors, abstract, keywords | Abstract 150–250 words with the answer, D2 policy, D1 accuracy-not-cost, PCR trade-off, selector vs c1 and c2, quota implication | C1, C3–C6, C12 | 0.7 | 0.65 (abstract 199 words) |
| 1 Introduction | Motivation, gap, four contributions (inline list), answer to the title | C1, C3–C6, C12 | 1.0 | 0.84 |
| 2 Related work | Reconciliation; decision-based evaluation and quantiles (Hu & Kang, Wen & Pinson, Omri et al., VaR and elliptical condition); cloud workload prediction (two surveys, Autopilot, Predictscale); what this paper adds | — | 0.9 | 0.75 |
| 3 Problem and methods | Routes; margins; M-IND, M-BU, M-TD (Eq. 1, positive part); PCR (Eq. 2) with honesty note; MASE; cost (Eq. 3) and normalisation; selector, comparators; decomposition (Eq. 4) | C5 honesty, D-036 | 1.5 | 1.16 |
| 4 Protocol | Data (Table 1 of CLOSER folded into text); models and methods; splits, cross-fitting, scenarios; statistics and statuses; pre-registration, reproducibility, AI-assistance sentence | L1–L4 | 1.0 | 0.94 |
| 5 Results 5.1–5.6 | All confirmatory outcomes with statuses; floats Figs. 1–4 and Table 1 | C1, C3–C9, C12 | 4.5 (2.2 text + 2.3 floats) | 3.43 + floats placed in §§ 6–7 |
| 6 Discussion | When does coherence pay (interpretation, labelled); operator diagnostic (exploratory); reading the selector | C4, C10, C12 | 0.6 | 0.94 (includes Fig. 3 and Table 1) |
| 7 Threats to validity | Internal and conclusion; construct; external; every CLOSER limitation | L1–L11, D-040 | 0.5 | 0.71 (includes Fig. 4) |
| 8 Conclusion | Answer, scope, future work | C3–C6, C12 | 0.2 | 0.14 |
| Declarations | `credits`: Acknowledgments with the full AI declaration (named) or the AI declaration only (anonymous); Disclosure of Interests; Data and code availability | — | 0.35 | 0.60 |
| References | Every cited entry of `refs.bib`, splncs04 | — | 1.6 | 1.85 |
| **Total** | | | **12.85 (over: cut plan needed)** | **12.00** |

## Floats

| Float in AINA | CLOSER float | Source (stored outputs only) | Width |
|---|---|---|---|
| Fig. 1 | Fig. 3 (policy vs reconciliation) | `fig3_policy_vs_recon_lncs.pdf` | `\textwidth`, 12.2 cm |
| Fig. 2 | Fig. 4 (non-additivity) | `fig4_nonadditivity_lncs.pdf` | `\textwidth` |
| Fig. 3 | Fig. 5 (PCR frontier) | `fig5_pcr_frontier_compact_lncs.pdf` (two cells) | `\textwidth` |
| Fig. 4 | Fig. 6 (selector) | `fig6_selector_compact_lncs.pdf` (c1, c2, c4, oracle) | `\textwidth` |
| Table 1 | Table 2 (outcomes and decomposition) | `t_paper_a_lncs.tex` (`da paper tables`) | `\textwidth` |
| dropped | Fig. 1 (design) | replaced by one sentence in the Introduction | — |
| dropped | Fig. 2 (accuracy) | its key numbers stay in § 5.1 | — |
| dropped | Table 1 (datasets) | folded into § 4 "Data" | — |

All figures are rendered at the LNCS text width with fonts of 7 pt or more at print size, the same
palette, a height factor of 0.8 (`style.LNCS_HSCALE`), and JSON sidecars; `da paper check` renders
and compares them.
