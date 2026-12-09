# Claim audit: CLOSER regular paper (Phase 8)

Every finding sentence in `paper-closer/` is mapped to its ledger entry in `docs/paper/CLAIMS.md`.

**Columns**
- **Scope** = the sentence keeps the ledger's dataset, level and scenario scope.
- **Status** = the sentence keeps the ledger's label (confirmatory, descriptive or exploratory) and
  does not strengthen it.

**Conventions**
- Every number is a macro from `paper-closer/numbers.tex`, which is the same file as
  `paper/numbers.tex`. `da paper check` regenerates it and compares; there are 0 digit hits outside
  it, the generated tables and the figures.
- "Statistically significant" appears only for Holm-adjusted results (F-REC, F-DEC1 to F-DEC3).
- **IEEE** = the sentence is unchanged from the IEEE version, which `paper/CLAIM_AUDIT.md` (47 rows)
  already audits. **New** = written for this paper.
- **Interpretation** rows are conditional readings, not ledger claims.

## Abstract and Introduction

| # | § | Finding sentence (shortened) | Ledger | Scope | Status |
|---|---|---|---|---|---|
| 1 | Abstract | In reservation cost, coherence rarely pays by itself | Synthesis of C3, C4, C6, C12 | Yes ("on two traces") | Yes |
| 2 | Abstract | On D2, policy > reconciliation in 16 of 16 parent cells (1.5–15.7 % vs 0.2–1.3 %) | C3 (confirmatory, D2 only) | Yes | Yes |
| 3 | Abstract | Summed child margins over-cover parents; M-TD ≈ M-IND but moves violations to machines | C4; C12 (descriptive) | Yes | Yes |
| 4 | Abstract | On D1, reconciliation improves accuracy at the most incoherent node, but not cost | C1; C12 (F-DEC3) | Yes | Yes |
| 5 | Abstract | Blend cheaper than M-BU in 5 of 5 cells, not consistently better calibrated | C5 (H2 vs M-BU; H1 not supported) | Yes | Yes |
| 6 | Abstract | Selector beats c1 in 5 of 5 (−13.7 to −7.9 %), but on D2 not the same accuracy-selected model with independent forecasts and margins | C6 (H3 confirmatory; c2 descriptive) | Yes | Yes |
| 7 | Abstract | "This suggests enforcing coherence mainly where reservations must partition a quota …" | **Interpretation** | n/a | Phrased as an implication |
| 8 | Abstract | All results are simulated on two traces | Scope (L1, L2) | Yes | Yes |
| 9 | Intro | Related work and the "not aware" sentence | REFS_CHECK R4 (Phase 7) and R6 (Phase 8) | Hedged | n/a |
| 10 | Intro | Contribution 2: policy > reconciliation on the three-level hierarchy; mechanism exploratory; reversed on the two-level one | C3, C4, C12 (IEEE) | Yes | Yes |
| 11 | Intro | Contribution 3: PCR traces the trade-off; hypotheses mostly unsupported | C5 (IEEE) | Yes | Yes |
| 12 | Intro | Contribution 4: cheaper than c1, and on TimeTrack only than c2 | C6 (IEEE, revision 2) | Yes | Yes |
| 13 | Intro | Answer to the title, ending with "This suggests …" | Synthesis of C1, C4, C12 + **interpretation** (IEEE) | Yes | Yes |
| 14 | Intro (new) | "Manuscript text was drafted with AI assistance … verified by the authors" | Declaration (Part C3) | n/a | n/a; **author to confirm placement** |

## Related Work and Methods (new text)

| # | § | Sentence (shortened) | Support | Note |
|---|---|---|---|---|
| 15 | 2.1 | Descriptions of BU, TD, OLS, MinT, WLS, shrinkage, ERM, probabilistic and end-to-end reconciliation | Cited works (Phase 7 REFS_CHECK R3) | Literature, not a finding |
| 16 | 2.2 | [Omri et al.] compares BU, TD and MinT by inventory performance; [Wen & Pinson] reconciles by decision value; neither compares margin policies | REFS_CHECK R4 bullets | Supported by the recorded abstracts |
| 17 | 2.2 | Kolassa; Ho-Nguyen et al. (working paper); Hu & Kang: theory plus one tourism illustration | REFS_CHECK R4, R5 | As in IEEE revision 3 |
| 18 | 2.2 (new) | Probabilistic reconciliation: coherent paths, but reported marginal quantiles still need not add up | Hu & Kang (REFS_CHECK R4: the quantile aggregation gap) | Literature |
| 19 | 2.3 (new) | Autopilot sets resource limits automatically from historical usage; Predictscale applies proactive autoscaling from workload forecasts to edge microservices | REFS_CHECK R6 | Literature, worded at the level of each title |
| 20 | 2.3 (new) | These systems provision each resource separately and do not address coherence across levels | Reading of the cited works | Hedged; literature |
| 21 | 2.5 (new) | "What this paper adds" | Study design (Sections 3–4) | Describes the design, not a result |
| 22 | 3 (new) | Equations: summing matrix, margins, M-IND, M-BU, M-TD (positive part; fallback to outer-train mean levels), PCR, cost, MASE, decomposition | Code (`decision/core.py` `td_allocate`, `reservations`); PREREGISTRATION; D-036 | Definitions |
| 23 | 3 | Honesty note on PCR | C5 honesty note; L9 | Same wording as the ledger |
| 24 | 3 | c1 justification; c2 "added as a descriptive co-headline in a follow-up"; c3 defined as "same model with BU and M-BU", shown in Fig. 6 only | C6 limits; fig6 sidecar (`style.COMPARATOR`) | Definition |
| 25 | 4 | Table 1 values | Structural macros (hierarchy specs, `splits.json` grid, `leads.yaml`, fig1 sidecar) | Structure, not findings |
| 26 | 4 | "Hyperparameters are tuned on validation data only"; PatchTST reduced and under-trained on D1; cells at grid edge | PREREGISTRATION C3 grid-boundary rule (re-selected on validation); PHASE3_REPORT §2; L3, L4 | Yes |

## Results

| # | § | Finding sentence (shortened) | Ledger | Scope | Status |
|---|---|---|---|---|---|
| 27 | 5.1 | Reconciliation helps accuracy modestly, mostly at the top (confirmatory) | C1 (IEEE) | Yes | Yes |
| 28 | 5.1 | D1 CPU cluster incoherence; MASE gains 1.5–2.1 %; 7, 7, 6, 7 of 40 better by > 5 % | C1 (IEEE) | Yes | Yes |
| 29 | 5.1 (new) | D1 and D2 memory clusters: changes, and 5–6 and 3–4 of 40 better by > 5 % | C1 (`other_cluster_gains`) | Yes | Yes |
| 30 | 5.1 | Machine level: none better | C1 (IEEE) | Yes | Yes |
| 31 | 5.1 | BU share 1.03 and 1.07; D2 parents 0.47–0.80 | C1 (IEEE) | Yes | Yes |
| 32 | 5.1 (new) | Methods that change bottom series lose at machines: OLS, WLS-struct, TD-hist (descriptive) | C1 (`machine_median_rel_pct`) | Yes | Descriptive in the text; the ledger states it in C1 without a test |
| 33 | 5.1 (new) | MinT-sample worse by 1.9–2.0 % at D2 CPU parents | C1 | Yes | Yes |
| 34 | 5.1 | ERM worse in 451 of 492, better in 12 | C1; L6 | Yes | Yes |
| 35 | 5.1 (new) | Base model matters more: 42 of 48 cells; shares 45 vs 72 % (D2) and 20 vs 29 % (D1) | C2 (descriptive) | Yes | Yes |
| 36 | 5.2 | Policy > reconciliation on D2 (16 of 16); not on D1 (10 of 12) | C3 (IEEE) | Yes | Yes |
| 37 | 5.2 (new) | Pooled 18 of 28 (coherent), 22 of 28 (all routes); claim stated for D2 only | C3 | Yes | Yes |
| 38 | 5.2 | Best MASE route not the cheapest in 75–100 % (primary); 73–100 % over all scenarios | C7 (descriptive) | Yes | Yes |
| 39 | 5.2 | Kendall τ-b at the D1 cluster | C6 | Yes | Yes |
| 40 | 5.3 | M-BU over-reserves; 1.5–3.3 % violation; +2.2–24.6 % cost; rule 7 of 7 | C4 (IEEE) | Yes | Yes |
| 41 | 5.3 (new) | Same sign in at least 92 % of scenarios | C4 (`rule_share_same_min`) | Yes | Yes |
| 42 | 5.3 | F-DEC1 M-BU worse 51.9 %, better 1.9 % of 6,867 | C4 | Yes | Yes |
| 43 | 5.3 | Non-additivity 1.25–1.46×; coverage 97–98 % vs 93–94 %; correlation 0.36–0.63; not tested | C4 (exploratory) | Yes | Yes |
| 44 | 5.3 | Price of coherence: conflict 0.2–10.6 %; reconciliation barely changes it; M-TD ≈ M-IND at parents; machine violations; D1 CPU cluster F-DEC3 | C12 (descriptive; IEEE) | Yes | Yes |
| 45 | 5.3 (new) | M-TD at machines: worse in 16.4 %, better in 34.8 % of 2,845 cells | C12 (`fdec1_mtd_machines`) | Yes | Yes |
| 46 | 5.3 (new) | D1 machine violations 5.9–7.5 % (M-TD) vs 5.2–5.5 % (M-IND): "the shift is smaller" | C12 (`machine_viol_pct`) | Yes | Yes |
| 47 | 5.3 (new) | F-DEC3 better in 6 and 8 of 40 | C12 | Yes | Yes |
| 48 | 5.4 | PCR frontier at D2 CPU domains | Fig. 5 compact sidecar (as in IEEE) | Yes | Yes |
| 49 | 5.4 (new) | D1 CPU cluster frontier flat in cost (1.00 to 1.00), narrow in violation (5.2 to 4.8 %) | Fig. 5 compact sidecar (`FrontDOneCpuClu*` macros) | Yes | Descriptive |
| 50 | 5.4 | H1 not supported; H2 vs M-BU only; H4 not supported; λ* shares; machine violations PCR vs M-TD | C5 (IEEE) | Yes | Yes |
| 51 | 5.5 | Selector cheaper than c1 in 5 of 5 (H3) | C6 (IEEE) | Yes | Yes |
| 52 | 5.5 (new) | Decomposition including D1 disk (8.5, 5.0, 3.1 %) | C6 | Yes | Yes |
| 53 | 5.5 (new) | D2 selections: M-TD 16, M-IND 6, PCR 1, static 1 of 24 | C12 (`d2_selector_policy`) | Yes | Yes |
| 54 | 5.5 | Not better than c2 on D2; better by 3.0–12.3 % on D1; descriptive | C6 (c2 descriptive) | Yes | Yes |
| 55 | 5.5 (new) | Against c5 the comparison is H4: adding PCR does not lower test cost | C5 (H4 not supported, 0 of 5) | Yes | Yes |
| 56 | 5.6 | H5 4 of 5, fails on D1 CPU; F-DEC2 95.8 % (−58 %), M-BU 93.8 % (−54 %) | C8 (IEEE + `FDecTwoBUMedian`) | Yes | Yes |
| 57 | 5.6 (new) | Calibration: 4.9–7.3 % at 5 % (90th percentile 14.7 %), 1.0–2.1 % at 1 %, 48–50 % at the median margin; D1 fold 5 at 6.6–11.7 % vs 1.9–8.0 % | C9 (descriptive) | Yes | Yes |

## Discussion, Threats to Validity, Conclusion

| # | § | Sentence (shortened) | Ledger | Scope | Status |
|---|---|---|---|---|---|
| 58 | 6.1 | Coherence rarely pays by itself; conflict up to 10.6 %, not charged by the cost | C1, C4, C12 | Yes | Yes |
| 59 | 6.1 | "This suggests enforcing coherence mainly where reservations must partition a quota …"; "an interpretation, not a tested claim" | **Interpretation** | n/a | Labelled |
| 60 | 6.2 | Operator diagnostic (exploratory): ratio and correlation; "both quantities are available before any test data are seen"; depth not separable with two datasets | C4 (exploratory) | Yes | Exploratory, labelled |
| 61 | 6.3 (new) | Implications for operators: three readings | **Interpretation**, labelled; uses C6 (c2), C9 (fold 5), C12, C5 (H1) | Yes | Labelled |
| 62 | 6.4 | Policy-family reading: 62 %, 35 %, 31 %; 83 non-modal of 120; 70 % within 5 %; 73 % in MCS | C10 (descriptive) | Yes | Yes |
| 63 | 6.5 | C11 association (exploratory) | C11 | Yes | Yes |
| 64 | 7 | Internal: cross-fitting; PCR post hoc (L9); positive-part amendment (D-036, L10); D-040 sensitivity "changed no cell by 5 % or more" | L9, L10; D-040 (median change −0.8 to +1.7 %, no cell ≥ 5 %) | Yes | Yes |
| 65 | 7 | Construct: cost ignores capacity, unclipped (L7); constructed aggregates (L1); residual quantiles; ill-conditioned at q = 0.5 in one scenario (L8) | L1, L7, L8 | Yes | Yes |
| 66 | 7 | External: two traces; D2 short (L2); few D2 blocks for the c2 contrast; PatchTST (L3, L4); one laptop (L11); simulation | L2, L3, L4, L11 | Yes | Yes |
| 67 | 7 | Conclusion validity: Holm within family; scenario rule; MinT-sample not estimable in 581 of 3,004 (L5); ERM (L6) | L5, L6 | Yes | Yes |
| 68 | 8 | Conclusion summary (as IEEE revision 2) plus limits and future work | C3–C6, C12 + **interpretation** | Yes | Yes |

**Result:** 68 of 68 rows match. The three interpretation rows (7, 59, 61) are labelled in the
text as interpretation or implication.
