# Claim audit (Phase 7, D5)

Each finding sentence in the Abstract, Introduction, Results and Conclusion is mapped to its
ledger entry in `docs/paper/CLAIMS.md`. **Scope** = the sentence keeps the ledger's dataset /
level / scenario scope. **Status** = the sentence keeps the ledger's label and does not
strengthen it. Every number in these sentences is a macro from `paper/numbers.tex`, and
`da paper check` regenerates and compares those macros.

| # | section | finding sentence (shortened) | ledger | scope matches | status matches |
|---|---|---|---|---|---|
| 1 | Abstract | On D2, margin policy changes cost more than point reconciliation in 16 of 16 parent cells …; on D1 it does not | C3 (confirmatory, D2 only) | yes: D2 parent cells, D1 negative stated | yes |
| 2 | Abstract | PCR … cheaper than bottom-up margins in 5 of 5 cells … not consistently better calibrated than either endpoint; calibration hypothesis not supported | C5 (H1 not supported; H2 vs M-BU only) | yes: H2 stated vs bottom-up only | yes: "not supported" |
| 3 | Abstract | selector cheaper than accuracy-aware two-stage choice in 5 of 5 cells …, but on D2 not cheaper than independent + independent margins | C6 (H3; c2 descriptive) | yes | yes: c2 failure stated |
| 4 | Abstract | Dynamic reservation beats best static profile in 4 of 5 cells …, but not on D1 CPU | C8 (H5) | yes: D1 CPU exception | yes |
| 5 | Abstract | All results are simulated on two traces | scope statement (C-all) | yes | yes |
| 6 | Intro | on the larger three-level hierarchy the margin policy changes cost more …; exploratory mechanism …; on the two-level hierarchy the ordering reverses | C3, C4 | yes: D2 only, D1 reversed | yes: mechanism "exploratory" |
| 7 | Intro | PCR … traces the coherence–calibration trade-off; pre-registered hypotheses reported as they came out, mostly unsupported | C5 | yes | yes: "mostly not supported" |
| 8 | Intro | validation-only selector cheaper than accuracy-aware two-stage choice, gain split into policy and selection parts | C6 | yes | yes: decomposition not called confirmatory |
| 9 | Intro | We are not aware of a study that measures what coherence is worth in reservation cost | literature statement, not a ledger claim | n/a (hedged) | n/a |
| 10 | V-A | reconciliation helps accuracy only modestly, mostly at the top level … (confirmatory, all levels) | C1 (F-REC) | yes | yes |
| 11 | V-A | D1 CPU cluster incoherence …; BU, MinT-shrink, WLS-var, NN-MinT-shrink lower MASE by …; significantly better > 5 % in 7, 7, 6, 7 of 40 | C1 | yes | yes: Holm "statistically significantly" |
| 12 | V-A | smaller changes at D1 / D2 memory clusters; at machine level better in no cell | C1 | yes | yes |
| 13 | V-A | BU already delivers MinT-shrink gain (BU share …); D2 parents … | C1 | yes | yes |
| 14 | V-A | ERM statistically significantly worse than independent in 451 of 492 cells | C1 / L6 | yes | yes |
| 15 | V-A | base model matters more than method: 42 of 48 cells (descriptive) | C2 | yes | yes: "descriptive" |
| 16 | V-B | On D2, policy changes cost more … 16 of 16 parent cells (confirmatory, D2 parent levels only) | C3 | yes | yes |
| 17 | V-B | does not hold on D1: reconciliation larger in 10 of 12 cells | C3 | yes | yes |
| 18 | V-B | best-MASE route is not the cheapest in 75–100 % of lead cells (descriptive) | C7 | yes: primary scenario | yes |
| 19 | V-B | D1 cluster Kendall τ-b between MASE and cost rankings … | C6 (ledger text, descriptive) | yes: D1 cluster | yes: no test claimed |
| 20 | V-C | Summing child margins over-reserves at parents (confirmatory for cost and rule; mechanism exploratory) | C4 | yes | yes |
| 21 | V-C | M-BU violates 1.5–3.3 % vs 5 % target; costs 2.2–24.6 % more; rule 7 of 7 | C4 | yes: D2 parents, primary + rule | yes |
| 22 | V-C | F-DEC1: worse in 51.9 % of 6,867 cells, better in 1.9 % | C4 | yes: all levels | yes |
| 23 | V-C | mechanism: ratio 1.25–1.46×, coverage 97–98 % vs 93–94 %, correlation 0.36–0.63; distributional condition not tested | C4 (exploratory) | yes: D2 domains, q = 0.95 | yes: "exploratory", condition untested |
| 24 | V-D | frontier endpoints at D2 CPU domains (violation 6.8 → 2.9 %, cost 0.97 → 1.10) | Fig. 5 sidecar (descriptive; ledger C5 figure) | yes | yes: no test claimed |
| 25 | V-D | PCR is a family that traces this trade-off, not a remedy for it | C5 (brief wording) | yes | yes |
| 26 | V-D | H1 not supported: 0 of 5 vs M-BU, opposite in 3; vs M-TD 4 of 5 primary, rule 0 | C5 | yes | yes |
| 27 | V-D | H2 holds against M-BU only: 5 of 5 (−10.0 to −2.4 %); rule 0 vs M-TD, 0 vs M-IND | C5 | yes | yes |
| 28 | V-D | H4 not supported: 0 of 5 (3 exactly zero) | C5 | yes | yes |
| 29 | V-D | λ* = 0 in 65–98 % (SLA, r ≤ 10); D1 λ* = 1 in 14–17 % | C5 | yes | yes |
| 30 | V-D | PCR does not remove bottom-level under-coverage: machine violation 10.2 % vs 11.0 % (D2 CPU), 13.4 % vs 14.7 % (D2 mem) | C5 | yes: D2, machine level, target 5 % | yes |
| 31 | V-E | selector cheaper than c1 in 5 of 5 (−13.7 to −7.9 %; H3, confirmatory) | C6 | yes | yes |
| 32 | V-E | decomposition: D2 gain from policy part (avoiding c1's MinT-shrink + M-BU); D1 selection supplies most | C6 (descriptive; D-050 wording) | yes | yes: "descriptive" |
| 33 | V-E | selector does not beat c2 on D2 (−1.7 %, +1.8 %; rule fails); D1 cheaper by 3.0–12.3 %, rule holds | C6 (c2 descriptive) | yes | yes |
| 34 | V-F | H5 holds in 4 of 5 (−97 to −24 %); fails on D1 CPU (67 % of scenarios; static in 72–91 % of τ = 1 % selections) | C8 | yes | yes |
| 35 | V-F | F-DEC2: M-TD significantly cheaper by > 5 % in 95.8 % of 1,968 cells (median −58 %); M-BU 93.8 % | C8 | yes | yes |
| 36 | V-F | M-IND margins mostly hold target: 4.9–7.3 % at 5 %; D1 fold five 6.6–11.7 % (descriptive) | C9 | yes | yes |
| 37 | Conclusion | On Alibaba, coherence paid through margin policy rather than point reconciliation; on TimeTrack through reconciliation and route selection | C3, C6 | yes: per dataset, past tense | yes |
| 38 | Conclusion | PCR traces the trade-off but does not remove it | C5 | yes | yes |
| 39 | Conclusion | decision-aware selection cheaper than accuracy-aware on both datasets, but on D2 not cheaper than independent + independent margins | C6 | yes | yes |

Sentences in the Discussion (not required by D5) are also ledger-backed: C10 (family-level
stability, descriptive), C11 (exploratory, D1-driven, D2 not significant) and L1–L11.

**Result:** 39 of 39 rows match ledger scope and status (one literature statement, row 9, is not
a ledger claim and is hedged).

**Honesty note (PCR):** Section III states, in one sentence, that PCR was specified in amendment
v1.3 after the M-BU / M-TD results had been seen, and before any PCR number was computed (L9).

**"Statistically significant"** is used only for Holm-adjusted results: rows 11, 12, 14, 22 and 35.
