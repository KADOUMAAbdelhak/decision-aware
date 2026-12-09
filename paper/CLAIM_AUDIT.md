# Claim audit (Phase 7, D5; updated in Phase 7 revisions 1 and 2)

Each finding sentence in the Abstract, Introduction, Results and Conclusion is mapped to its
ledger entry in `docs/paper/CLAIMS.md`.
- **Scope** = the sentence keeps the ledger's dataset / level / scenario scope.
- **Status** = the sentence keeps the ledger's label and does not strengthen it.
- Every number is a macro from `paper/numbers.tex`, regenerated and compared by `da paper check`.
- **Revision:** rows marked **R** are new or changed in revision 1, rows marked **R2** in
  revision 2.
- **Synthesis** rows combine several ledger entries into one statement. They are checked against
  each entry.
- **Interpretation** rows are conditional statements, phrased as conditions, not findings.

| # | section | finding sentence (shortened) | ledger | scope matches | status matches |
|---|---|---|---|---|---|
| 1 **R** | Abstract | In reservation cost, coherence rarely pays by itself | synthesis of C3, C4, C6, C12 | yes: "on two traces" in the same abstract | yes: no test claimed |
| 2 | Abstract | On D2, margin policy changes cost more than point reconciliation in 16 of 16 parent cells … | C3 (confirmatory, D2 only) | yes | yes |
| 3 **R** | Abstract | summed child margins over-cover parents; coherent top-down margins cost about as much as independent ones but move violations to machines | C4; C12 (descriptive) | yes: D2 clause | yes |
| 4 **R** | Abstract | On D1, reconciliation improves accuracy where independent forecasts are most incoherent, but not cost | C1 (accuracy, D1 cpu cluster); C12 (F-DEC3, D1 cpu cluster) | yes | yes |
| 5 | Abstract | blend cheaper than bottom-up margins in 5 of 5 cells …, not consistently better calibrated than either | C5 (H2 vs M-BU; H1 not supported) | yes | yes |
| 6 **R2** | Abstract | validation-cost selector beats the accuracy-first pipeline (c1) in 5 of 5 cells …, but on D2 not the same accuracy-selected model with independent forecasts and margins | C6 (H3 vs c1, confirmatory; vs c2, descriptive) | yes: comparators named, D2 scope for c2 | yes |
| 7 **R2** | Abstract | "This suggests enforcing coherence mainly where reservations must partition a quota, a constraint our cost does not price" | **interpretation, not a ledger claim** | n/a | phrased as an implication ("suggests"); no "so" |
| 8 | Abstract | All results are simulated on two traces | scope statement | yes | yes |
| 9 **R2** | Intro | close work (Hu & Kang; Wen & Pinson; Omri et al.); "None of these compares margin policies by reservation cost, and we are not aware of a study that does" | literature (REFS_CHECK R4 bullets for [8]–[10]) | hedged; difference supported by the recorded bullets | n/a |
| 10 **R** | Intro | margin policy > reconciliation on the three-level hierarchy, mechanism exploratory, reversed on the two-level one; price of coherence set against the price of incoherence | C3, C4, C12 | yes | yes |
| 11 | Intro | PCR traces the trade-off; hypotheses mostly unsupported | C5 | yes | yes |
| 12 **R2** | Intro | selector cheaper than an accuracy-aware two-stage choice and, on TimeTrack only, than the same model with independent forecasts and margins; gain split | C6 (vs c1 confirmatory; vs c2 descriptive, D1 only) | yes | yes |
| 13 **R2** | Intro | answer: coherence rarely pays by itself; M-BU costly; M-TD ≈ M-IND but violations move to machines; reconciliation improves accuracy but not cost where most incoherent; "This suggests enforcing coherence mainly where reservations must partition a quota" | synthesis of C1, C4, C12 + **interpretation** (last sentence) | yes | yes: the last sentence is an implication |
| 14 | V-A | reconciliation helps accuracy modestly, mostly at the top (confirmatory) | C1 | yes | yes |
| 15 | V-A | D1 CPU cluster incoherence; MASE gains; better > 5 % in 7, 7, 6, 7 of 40 | C1 | yes | yes |
| 16 | V-A | smaller changes at D1 / D2 memory clusters; machine level in no cell | C1 | yes | yes |
| 17 | V-A | BU share of the MinT-shrink gain | C1 | yes | yes |
| 18 | V-A | ERM worse in 451 of 492 | C1 / L6 | yes | yes |
| 19 | V-A | base model matters more than method (descriptive) | C2 | yes | yes |
| 20 | V-B | D2: policy > reconciliation, 16 of 16 (confirmatory, D2 parent levels only) | C3 | yes | yes |
| 21 | V-B | D1: reconciliation larger in 10 of 12 | C3 | yes | yes |
| 22 | V-B | best-MASE route not cheapest in 75–100 % of lead cells (descriptive) | C7 | yes | yes |
| 23 | V-B | D1 cluster Kendall τ-b | C6 ledger text (descriptive) | yes | yes |
| 24 | V-C | summing child margins over-reserves (confirmatory; mechanism exploratory) | C4 | yes | yes |
| 25 | V-C | M-BU violation 1.5–3.3 %; costs 2.2–24.6 % more; rule 7 of 7 | C4 | yes | yes |
| 26 | V-C | F-DEC1 M-BU: worse 51.9 % of 6,867, better 1.9 % | C4 | yes | yes |
| 27 | V-C | mechanism: ratio, coverage, correlation; condition untested | C4 (exploratory) | yes | yes |
| 28 **R** | V-C | price of coherence: M-IND conflict 0.2–10.6 % (D2 cpu domain 6.3 %, D1 cpu cluster 10.6 %); reconciliation barely changes it (6.3–6.4 %, 8.9–9.4 %) | C12 (descriptive) | yes: parents, SLA τ = 5 % | yes: labelled "descriptive, C12" |
| 29 **R** | V-C | M-TD ≈ M-IND at parents (median −1.2 to 0.0 %; Holm worse 3.1 %, better 17.2 % of 4,022) and −3.4 to 0.8 % at machines; D2 machine violation 11.0 / 14.7 % vs 5.7 / 6.2 % | C12 | yes | yes: "statistically significantly" only for F-DEC1 (Holm) |
| 30 **R** | V-C | D1 cpu cluster: BU / MinT-shrink with M-IND change cost by +1.4 / +0.6 % and are worse in 24 / 23 of 40, although more accurate | C12 (F-DEC3, Holm), C1 | yes | yes |
| 31 | V-D | frontier endpoints (D2 cpu domain) | Fig. 5 sidecar (descriptive) | yes | yes |
| 32 | V-D | PCR traces the trade-off, not a remedy | C5 | yes | yes |
| 33 | V-D | H1 not supported (0 of 5; opposite in 3; vs M-TD 4 of 5 primary, rule 0) | C5 | yes | yes |
| 34 | V-D | H2 holds against M-BU only | C5 | yes | yes |
| 35 | V-D | H4 not supported | C5 | yes | yes |
| 36 | V-D | λ* = 0 in 65–98 %; D1 λ* = 1 in 14–17 % | C5 | yes | yes |
| 37 | V-D | PCR keeps bottom-level under-coverage (10.2 vs 11.0 %, 13.4 vs 14.7 %) | C5 | yes | yes |
| 38 | V-E | selector cheaper than c1 in 5 of 5 (H3) | C6 | yes | yes |
| 39 | V-E | decomposition: D2 from avoiding c1's MinT-shrink + M-BU; D1 from selection | C6 (descriptive; D-050) | yes | yes |
| 40 **R** | V-E | on D2 the selector mostly picks coherent M-TD (16 of 24; M-IND in 6) | C12 (descriptive) | yes: D2, primary | yes |
| 41 | V-E | selector does not beat c2 on D2; beats it on D1 by 3.0–12.3 % | C6 | yes | yes |
| 42 | V-F | H5 4 of 5; fails on D1 CPU | C8 | yes | yes |
| 43 | V-F | F-DEC2 95.8 % / 93.8 % | C8 | yes | yes |
| 44 | V-F | M-IND margins hold target; D1 fold five shift | C9 | yes | yes |
| 45 **R** | Conclusion | coherence rarely paid by itself on either trace: on D2, summed margins costly, M-TD ≈ M-IND but violations move to machines; on D1, reconciliation improved accuracy but not cost | synthesis of C3, C4, C1, C12 | yes: per dataset, past tense | yes |
| 46 | Conclusion | PCR traces the trade-off but does not remove it | C5 | yes | yes |
| 47 **R2** | Conclusion | selection cheaper than the accuracy-first pipeline on both datasets, and than the same accuracy-selected model with independent forecasts and margins only on TimeTrack; "This suggests enforcing coherence mainly where …" | C6 (c1 confirmatory; c2 descriptive) + **interpretation, not a ledger claim** | yes | yes: "so" removed |

**Discussion.** These sentences are not part of D5 but were also checked:
- opening: synthesis of C1, C4, C12, with the quota condition as interpretation;
- operator diagnostic: C4 ratio and correlation, labelled exploratory;
- policy families: C10, descriptive;
- C11: exploratory, now phrased as a relative association;
- limitations: L1–L11, plus the new sentence that coherent probabilistic reconciliation is not
  evaluated.

**Result:** 47 of 47 rows match ledger scope and status.
- Row 9 is a hedged literature statement.
- Rows 7, 13 (last clause) and 47 (last clause) are interpretations, phrased as conditions.

**Two statements from the revision request were changed to fit the ledger** (D-051):
1. "On D2 the cheapest routes are incoherent (selector ≈ c2)": the stored selections show that the
   D2 selector mostly picks *coherent* M-TD (16 of 24). The text says that M-TD and M-IND cost
   about the same, and that the selector, mostly picking M-TD, does not beat c2.
2. "Point reconciliation pays where independent forecasts are strongly incoherent (D1 CPU
   cluster)": in cost it does not. F-DEC3 has BU and MinT-shrink with M-IND worse in 24 and 23 of
   40 cells. The text says that reconciliation improves accuracy there (C1) but not cost (C12).

## Revision 2 (2026-12-09)

Changed sentences: rows 6, 7, 9, 12, 13 and 47 (marked **R2**).

- **Related work (Section II), not finding sentences:**
  - the decision-based evaluations [9], [10] "assess point reconciliation …, not margin policies"
    (REFS_CHECK R4);
  - the [8] sentence: "theoretical, with one illustration on tourism data"; "we measure this
    tension empirically …" (REFS_CHECK R4).
- **Discussion:** the quota sentence now uses the same "This suggests" form; it is interpretation,
  not a ledger claim.
- **Abstract:** shortened without changing any claim. The H2 percentage macro was dropped from the
  abstract; the count "5 of 5" stays.
- No ledger number was added or changed.

## Revision 3 (2026-12-09)

- **No finding sentence changed.**
- **Section II, related work, not a ledger claim:** one sentence added next to [8], citing
  Kolassa 2023 and Ho-Nguyen et al. 2026 (working paper). Both are verified in REFS_CHECK R5.
- **Camera-ready acknowledgement:** replaced with the author's text (D-054). It contains no
  findings.
