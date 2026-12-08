# Phase 5 report: PCR and the decision-aware selector

All numbers come from `PHASE5_TABLES.md`, written by `da decision pcr-tables`, and its figures in `docs/reports/figures/phase5_*.png`. Tables are cited as T1–T16.

Conventions, unless stated otherwise:
- Normalised cost = route cost / reactive cost. The reactive reference is persistence + independent + M-IND, at the same scenario, lead and split.
- Primary scenario: SLA τ = 5 %, r = 10.
- Test split; primary base-forecast set.
- "Level-equal" = mean over the levels of the hierarchy.

## 1. Changelog, honesty statement, tag, Part 0

**Pre-registration.** Amendment v1.3 (F0–F11, D-041) is tagged `prereg-v1.3` at commit 9166b5e. It was written and pushed before any PCR or selector quantity was computed.

**Honesty statement (repeated from F0).** PCR was added after seeing the Phase 4 dilemma:
- M-BU is coherent and over-covers parents;
- M-TD is calibrated at the top and under-covers the bottom.

The PCR results are therefore an exploratory follow-up, registered before they were computed. They are not a confirmatory test of a hypothesis we held before Phase 4.

**Part 0 (PHASE4_CHECK2, D-040).**
- The parent-margin mismatch is confirmed for the `independent` route only. Every other route is coherent to ≤ 1.7e-10.
- The residual-consistent M-TD variant was run as a sensitivity analysis. No primary Phase 4 number changed.
- Two report phrases were corrected to say "for coherent routes".

**Phase 5 decisions.**
- **D-042 (PCR endpoint tolerance).** The decision was "document, no rerun" (user decision, 2026-12-08). Details in §2.
- **D-043 (zero contrasts in the ≥ 75 % rule).** A contrast of exactly 0 has no direction. Found in the first evaluation run and fixed before this report was written. Details in §5.

## 2. Verification and runtime

### Verification (T1)

| check | result |
|---|---|
| Partitions | 751 / 751 (D2 159, D1 592), all at commit 1d88d47, none from a dirty tree |
| Coherence | max reservation incoherence 5.5e-13, over every λ, margin level, lead and route (bound 1e-8) |
| λ = 1 vs stored M-BU | identical (0.0), violation counts included |
| λ = 0 vs D-040 variant (`independent`) | identical (0.0) in 483 partitions |
| λ = 0 vs stored M-TD, reconciled routes | ≤ 4.1e-9 relative; 17 route × partition cases exceed 1e-10 (D-042 tolerance) |
| λ = 0 vs stored M-TD, 2 D2 persistence v1.0 partitions | up to 51 cost units in 11 route cases (D-042 allocation discontinuity) |
| Normalised level costs, PCR λ = 1 / λ = 0 vs Phase 4 M-BU / M-TD | ≤ 1e-12, test and validation (B2) |

**Why λ = 0 cannot equal the stored M-TD exactly (D-042).** Phase 4 calibrates M-TD margins on each route's own forecast. PCR calibrates them on S·ŷ_bottom, as registered in F2. For coherent routes the two differ only by the stored reconciliation incoherence, which explains the ≤ 4.1e-9 differences.

**The two persistence partitions.** These are D2 cpu fold 3 and D2 mem fold 2, both seed 0. The difference comes from the positive-part allocation rule (D-036):
- The rule gives each child a share of its parent's margin in proportion to max(m_c, 0). It switches to fallback shares when every child margin is ≤ 0.
- For persistence, child margins are exactly 0, or rounding noise around 0. Which branch the rule takes, and which child gets the parent margin, is then decided by that noise.
- Worst case: the parent margin is −69, and the children's positive-part sum is 2.8e-14 on one side and 0 on the other.
- Both stores apply the registered rule correctly; the rule has no stable answer on inputs this degenerate.
- The reference route (persistence + independent + M-IND) has no allocation, so the normalisation is unaffected.

**How the check now works.** `da decision pcr-check` fails on any other endpoint above 1e-10. Every exception is printed with its value in `artifacts/logs/pcr_check.txt`. Violation-count differences come from exact y = R ties and are reported but not gated: max relative 1.75 for M-TD, 0 for M-BU and D-040.

### Runtime and storage, projected vs actual

| item | projected (B3) | actual |
|---|---|---|
| PCR compute, sum over partitions | 4.24 h | 7.08 h (+67 %) |
| PCR wall-clock, 4 workers | ≈ 1.06 h | ≈ 1 h 45 min |
| PCR store | 5.9 GB | 5.2 GB |
| Evaluation (`pcr-eval --rebuild`) | — | ≈ 4.3 h active, single process (a 1 h 52 min pause excluded) |

The PCR overrun is still well inside the 10 h gate. It comes from contention between the 4 workers (shared memory bandwidth and the external SSD), not from the fold mix:
- per-partition times were similar across folds (D2 124–141 s, D1 7.1–7.4 s);
- each was 1.4–2.4 times the single-process benchmark rate (D2 about 60–100 s, D1 about 3 s).

So the summed seconds overstate sequential compute, and the effective speed-up from 4 workers was about 2.4 rather than 4.

## 3. Headline results

### Violation rate vs target (T2, `phase5_viol_*.png`)

M-BU over-covers parents on D2: cluster and domain violation rates of 1.8–2.9 % against a 5 % target. PCR mostly sits at the M-TD end, and so inherits M-TD's under-coverage at the bottom level:
- D2 machines: 10.2 % (cpu) and 13.5 % (mem), against M-TD's 11.0 % and 14.7 %;
- D1 machines: 5.8–7.2 %.

**PCR does not remove the M-BU / M-TD dilemma. It picks a side.**

### Calibration error, H1 (T3, T5)

The registered claim was that PCR's calibration error (CE) is below both M-BU and M-TD. It is not supported.

| | D2 cpu | D2 mem | D1 cpu | D1 disk | D1 mem |
|---|---|---|---|---|---|
| CE(PCR) − CE(M-BU), pp | +0.75 | +2.08 | +0.28 | +0.65 | +0.38 |
| CE(PCR) − CE(M-TD), pp | −0.44 | −0.68 | −0.06 | +0.04 | −0.22 |

- Against M-BU, PCR is worse calibrated in the primary scenario everywhere. On D1 this holds in ≥ 83 % of scenarios, so the *opposite* of H1 is consistent there.
- Against M-TD, PCR is slightly better in 4 of 5 primary cells, but the direction is not consistent across scenarios (≤ 58 % of scenarios).

### λ* (T6, `phase5_lambda_hist.png`)

**Under the SLA rule:**
- λ* is mostly 0, i.e. M-TD-like: 55–98 % at r ≤ 10.
- D1 is bimodal, with 14–26 % at λ* = 1.
- *Note (2026-12-08, D-048): the stored T6 gives 65–98 % at r ≤ 10 (55 % is D1 at r = 20); D1's λ* = 1 share is 14–17 % at r ≤ 10 and 26 % at r = 20.*

**Under the cost-matched rule:**
- λ* is mostly interior or 1, with medians 0.3–1.0.
- Interior λ* is common only on D2: 64–77 % at leads 5–30 on cpu.

λ* rises with lead on D2 (median 0 → 0.3).

**Ablation (T7).** PCR(λ*) is cheaper than PCR-0.5 in 50–99 % of routes. The median gain is 0–5.6 %.

### PCR cost, H2 (T4, T5, `phase5_pareto.png`)

Primary scenario, median relative cost over routes and leads; negative means PCR is cheaper.

| | D2 cpu | D2 mem | D1 cpu | D1 disk | D1 mem |
|---|---|---|---|---|---|
| vs M-BU | −8.1 % | −10.0 % | −2.4 % | −4.7 % | −2.4 % |
| vs M-TD | +1.1 % | 0.0 % | +0.3 % | −1.1 % | 0.0 % |
| vs M-IND | +0.1 % | +0.5 % | −1.1 % | −0.2 % | −0.3 % |

PCR is consistently cheaper than M-BU: the ≥ 75 % rule holds in all five dataset × metric cells. It gives no gain over M-TD or M-IND.

### Selector, H3–H5 (T8, T9, T11, `phase5_selector.png`)

Selector test cost is 0.76–0.99 of the reactive reference. Regret vs the ex-post oracle is 0.001–0.12; the largest is D1 mem at lead 43.

Median contrasts over leads, primary scenario; negative means the selector is cheaper:

| contrast | D2 cpu | D2 mem | D1 cpu | D1 disk | D1 mem |
|---|---|---|---|---|---|
| H3: vs accuracy-aware c1 (MinT-shrink + M-BU) | −11.2 % | −10.0 % | −10.4 % | −7.9 % | −13.7 % |
| H4: vs selector without PCR (c5) | 0 | 0 | 0 | −0.2 % | +0.6 % |
| H5: vs best static (c4) | −41.5 % | −37.0 % | −24.0 % | −97.2 % | −57.1 % |

**c2 is the strongest comparator.** c2 is the accuracy-selected model with independent forecasts and M-IND. On D2 memory at leads 10 and 30, c2 is significantly *cheaper* than the selector (+2.2 % and +4.0 % for the selector; Holm-significant but below the 5 % practical threshold).

**The selector rarely picks PCR.**
- D2 primary rule tables contain no PCR route.
- D1 rule tables do contain PCR (3–4 of 4 leads). There, PCR replaces an M-BU or M-TD route of almost the same cost, so H4 is ≈ 0.

**Static profiles** are selected only under the strict SLA scenarios. Shares of per-fold selections: 72–91 % in D1 cpu sla1; up to 42 % in D2 mem.

## 4. DM-HLN per family and MCS

### F-PCR (T4)

Holm per dataset × metric × level × lead; 6,867 cells per comparison, primary set.

| PCR vs | significant, PCR better | of which > 5 % | significant, PCR worse | of which > 5 % |
|---|---|---|---|---|
| M-BU | 4,405 | 2,918 | 429 | 146 |
| M-TD | 970 | 188 | 1,913 | 546 |
| M-IND | 1,544 | 188 | 1,608 | 622 |

- The gains over M-BU are concentrated at D2 cluster and domain level (median −10 % to −17 %).
- At D2 cluster level, PCR is practically worse than M-TD and M-IND in about a fifth of cells.
- The v1.0 set gives the same picture (§5).

### F-SEL (T9)

Holm per dataset × metric × lead; 20 cells per comparator, primary set.

| selector vs | significant, selector better | practical (> 5 %) | significant, selector worse | practical |
|---|---|---|---|---|
| c1 accuracy-aware, MinT-shrink + M-BU | 18 | 18 | 0 | 0 |
| c2 accuracy model, independent + M-IND | 13 | 8 | 2 | 0 |
| c3 accuracy model, BU + M-BU | 19 | 18 | 0 | 0 |
| c4 best static | 20 | 20 | 0 | 0 |
| c5 selector without PCR | 3 | 0 | 4 | 0 |

For c5, 13 cells are identical (p undefined): the selector chose the same route with and without PCR.

### MCS at 10 % (T15)

48 dataset × metric × level × lead cells. Share of routes retained, by policy:

| policy | share retained |
|---|---|
| M-TD | 18.5 % |
| M-IND | 13.0 % |
| PCR | 12.7 % |
| M-BU | 3.4 % |
| static | 2.1 % |

At least one PCR route is in the MCS in 85 % of cells. PCR's share is highest at D1 disk (35 %) and D2 machines (9–25 %).

## 5. Robustness and the ≥ 75 % rule

### Every failure of the rule (T16)

The rule asks for the same direction in at least 9 of the 12 scenarios. Correction D-043: a primary contrast of exactly 0 has no direction, so it does not meet the rule.

**H1, CE(PCR) < CE(M-BU): fails in all five cells.**
- The primary direction is the opposite of the claim everywhere: PCR is worse calibrated.
- That opposite direction is itself consistent on D1 cpu, disk and mem (83–92 %).
- On D2 cpu and mem it is not consistent either way (58 %).

**H1, CE(PCR) < CE(M-TD): fails in all five cells** (33–58 %).

**H2, PCR cheaper than M-IND: fails in all five cells** (42–67 %).

**H2, PCR cheaper than M-TD: fails in all five cells.**
- D2 cpu and D1 cpu: PCR is costlier in the primary scenario, and the direction holds in only 17–33 % of scenarios.
- D2 mem: the primary contrast is 0 (no direction).
- D1 disk: cheaper, but in only 67 % of scenarios.
- D1 mem: costlier by 0.003 %, with the direction holding in 25 % of scenarios.

**H4, selector with PCR vs without: fails in all five cells.**
- D2 cpu, D2 mem and D1 cpu: the contrast is 0 in the primary scenario, so there is no direction.
- D1 disk: −0.2 %, holding in only 17 % of scenarios.
- D1 mem: +0.6 % (PCR makes the selector slightly costlier), holding in only 17 % of scenarios.
- PCR therefore adds no measurable value to the selector.

**H5, selector vs best static: fails on D1 cpu** (67 %). Under strict SLA scenarios the selector itself picks static profiles.

### Where the rule holds

- **H2 vs M-BU:** all five cells (83–100 %).
- **H3:** all five cells (83–100 %).
- **H5:** D2 cpu, D2 mem, D1 disk and D1 mem (92–100 %).

### Sensitivity (T14)

| check | result |
|---|---|
| v1.0 set | Selector test cost within 0.02 of the primary set. PCR contrasts within 0.2 pp. Comparators c1–c3 differ by up to 0.13 (D1 mem, lead 1) because the accuracy-selected model changes. F-PCR counts within 4 %; F-SEL counts within 2 cells |
| Fold-wise | Selector below c1 in 88–100 % of lead × fold cells, and below c4 in 88–100 % |
| Seeds | Coefficient of variation of PCR cost over seeds: median 0.2–3 %, max up to 56 % (itransformer, D1 disk) |
| D2 hour-181 exclusion | Median change ≤ 0.12 %, range −2.9 % to +0.6 % |
| Registered allocation rule (D-036) inside PCR | Median 0.00 %, max 4.6 % (D1 mem); no route above 5 % |

### Stability (T10)

The modal per-fold choice accounts for only 28–42 % of folds in the primary scenario. Rule tables use 3–4 distinct routes per dataset × metric in the primary scenario, and 15–20 over all scenarios.

### Contrast cases (T13)

- **D1 disk:** the selector is close to c1 and c2 at lead 1, and 3–11 % cheaper at longer leads. Static profiles cost 18–126 times the reference, matching Phase 4.
- **D2 mem:** c2 is cheaper than the selector at leads 5–30; the difference is significant at leads 10 and 30 (see §3).

### Transfer (secondary, T12)

Mixed results, from −3.1 % to +55 % relative to the target dataset's own selector.
- D1 → D2 transfers do well: −3.1 % to +4.1 %, except one at +10.8 %.
- D2 → D1 transfers do badly: +5.8 % to +55 %.
- Missing:
  - 2 lead pairs entirely, because `mo` is not estimable on D1;
  - 2 lead pairs partly, because `mint_sample` is missing for some D2 folds.

## 6. SSD usage

| item | size |
|---|---|
| PCR store (`artifacts/pcr`) | 5.2 GB |
| Phase 5 evaluation outputs | 157 MB |
| Data root total | 65 GB |
| External SSD | 456 GB used, 475 GB free |

The data root total includes the B3 benchmark outputs (`artifacts/bench`, 2.0 GB), which can be deleted.

The run, check and evaluation logs are in `artifacts/logs/` in the repository, git-ignored.

## 7. Deviations and open questions

### Deviations

1. **D-042: λ = 0 does not equal the stored M-TD to 1e-10.** The rounding tolerance was widened to 5e-9 for every reconciled route. The two D2 persistence partitions are listed as allocation-discontinuity exceptions. Nothing was rerun (user decision).
2. **D-043: zero contrasts in the ≥ 75 % rule.** Fixed before reporting. Only the direction tables were recomputed, with `pcr-eval --only directions`.
3. **Runtime.** PCR compute exceeded the B3 projection by 67 %, still inside the gate. The evaluation took about 4.3 h; no time was registered for it.

### Open questions (for the user)

1. **The allocation rule's discontinuity.** When every child margin is near 0, the positive-part rule (D-036) is ill-conditioned: the result is decided by rounding noise. Should a future amendment add a scale-relative threshold? That would change Phase 4 M-TD in the affected partitions.
2. **How to present PCR.** PCR mostly reduces to M-TD under SLA costs. Should the paper present it as a negative result ("one λ per hierarchy cannot fix bottom-level under-coverage"), and is a per-level λ worth registering as further work?
3. **c2 on D2 memory.** The accuracy-selected model with independent forecasts and M-IND matches or beats the selector there. Should this be stated as a limitation of the "decision-aware beats accuracy-aware" claim, which holds against the registered comparator c1?

## 8. Tests, CI, commits

- **Tests:** 172 pass (`pytest`). They include 17 PCR tests, 10 selector tests and 2 direction-rule tests. `ruff check` and `ruff format --check` are clean.
- **Code commits:**
  - PCR runs at 1d88d47;
  - evaluation at 20c35c3;
  - D-043 fix and direction tables at 08e34b2.
- **Tables:** regenerated after 08e34b2.
- **This report:** in the commit that adds it. CI result: see the GitHub Actions run for that push.
