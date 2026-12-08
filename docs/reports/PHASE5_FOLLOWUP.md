# Phase 5 follow-up: reporting fixes and diagnostics

**Scope**
- Housekeeping only. There is no new method, no frozen definition changed and no primary number changed.
- New tables are FU1–FU5 in `PHASE5_TABLES.md` (added before appendix A1; no earlier table changed). There is one new figure, `figures/phase5_nonadditivity.png`.
- The outputs come from `da decision pcr-followup`, run at commit 7436505 on a clean tree. Its margin pass recomputes the stored-definition margins for all 751 PCR partitions in 20 min on 4 workers.

Conventions:
- Costs are normalised to the reactive reference (persistence + independent + M-IND).
- Primary scenario: SLA τ = 5 %, r = 10; test split; primary base-forecast set.

## 1. Part 0 step 3: C4.1 on coherent routes

PHASE4_CHECK2 §3 already computed this (`da decision check2`, commit d61dca8), so it is cited here, not recomputed.

**The comparison.** C4.1 compares, per parent level × lead cell, the margin-policy contrast with the point-reconciliation contrast:
- the margin-policy contrast is F-DEC1, M-BU and M-TD vs M-IND on the same route, median |rel|;
- the point-reconciliation contrast is F-DEC3.

Restricting F-DEC1 to coherent routes (dropping `independent`) removes the change of parent point forecast that the `independent` route adds to the policy contrast.

| | All routes (Phase 4 T4) | Coherent routes only |
|---|---|---|
| Parent cells where the policy contrast is larger | **22 / 28** | **18 / 28** |
| D2: cpu and mem; cluster and domain; leads 1, 5, 10, 30 | 16 / 16 | 16 / 16 |
| D1: cpu, disk, mem; cluster; leads 1, 7, 14, 43 | 6 / 12 | 2 / 12 |

On coherent routes the policy contrast is larger in only two D1 cells, both at lead 43: disk and mem. The per-cell table is in PHASE4_CHECK2 §3.

**Does the Phase 4 headline hold on coherent routes?**
- **On D2, yes:** in every cell, margin policy moves parent-level cost more than point reconciliation.
- **On D1, no:** both effects are small (≤ 4.4 %), and point reconciliation is the larger in 10 of 12 cells.

The headline "margin policy dominates point reconciliation at parent levels" should therefore be stated for D2 only.

## 2. Comparator 2 as a co-headline comparator (descriptive)

**Comparator 2 (c2):** the accuracy-selected base model with its independent forecasts and M-IND margins. Comparator 1 (c1) uses the same model with MinT-shrink + M-BU. No new Holm family is used; the F-SEL counts below are the c2 rows of the registered F-SEL family.

### 2a. Selector vs c2 (FU1)

Median over leads of selector / c2 − 1, primary scenario. The ≥ 75 % scenario rule uses the D-043 zero convention.

| dataset · metric | selector vs c2 | scenarios with the same direction | ≥ 75 % rule | F-SEL over 4 leads: selector better / practically better / worse |
|---|---|---|---|---|
| D2 cpu | −1.7 % | 50 % | **fails** | 2 / 0 / 0 |
| D2 mem | **+1.8 %** (c2 cheaper) | 50 % | **fails** | 1 / 0 / 2 |
| D1 cpu | −12.3 % | 100 % | holds | 4 / 4 / 0 |
| D1 disk | −3.0 % | 83 % | holds | 3 / 1 / 0 |
| D1 mem | −11.7 % | 100 % | holds | 3 / 3 / 0 |

On D2, the selector does not beat the simple accuracy-aware pipeline with independent forecasts and M-IND margins:
- **D2 cpu:** the selector is cheaper at leads 1 and 5 (−2.3 %, −2.9 %; significant, not practical), and tied at leads 10 and 30.
- **D2 mem:** c2 is significantly cheaper at leads 10 and 30 (+2.2 % and +4.0 % for the selector; not practical).

On D1 the selector beats c2 clearly, except at D1 mem lead 43 (+3.6 %, not significant).

### 2b. Where the gain over c1 comes from (FU2)

Primary scenario, test cost, in % of reactive cost. The total gain splits into two parts:
- **MinT-shrink + M-BU vs independent + M-IND** = c1 − c2. Same accuracy-selected model; only the reconciliation and margin policy change.
- **Decision-aware selection** = c2 − selector. Choosing model, method and policy on validation cost.

| dataset · metric | lead | total (c1 − selector) | c1 − c2 | c2 − selector |
|---|---|---|---|---|
| D2 cpu | 1 / 5 / 10 / 30 | 18.2 / 11.4 / 8.8 / 10.7 | 16.1 / 9.0 / 9.0 / 9.6 | 2.1 / 2.5 / −0.2 / 1.1 |
| D2 mem | 1 / 5 / 10 / 30 | 15.8 / 8.8 / 9.1 / 10.6 | 14.8 / 9.7 / 11.5 / 13.5 | 1.0 / −1.0 / −2.3 / −2.9 |
| D1 cpu | 1 / 7 / 14 / 43 | 5.7 / 16.2 / 14.7 / 5.4 | −3.7 / −0.3 / 0.3 / −0.5 | 9.4 / 16.6 / 14.4 / 5.9 |
| D1 disk | 1 / 7 / 14 / 43 | 0.4 / 8.3 / 12.7 / 8.7 | −0.1 / 5.4 / 4.6 / 5.4 | 0.5 / 2.9 / 8.0 / 3.4 |
| D1 mem | 1 / 7 / 14 / 43 | 17.6 / 10.8 / 14.9 / −0.2 | 0.3 / 1.5 / 2.7 / 3.3 | 17.3 / 9.3 / 12.2 / −3.4 |

- **D2:** the selector's 9–18 point advantage over c1 comes almost entirely from dropping MinT-shrink + M-BU. Selection itself adds −2.9 to +2.5 points.
- **D1:** the opposite. Selection supplies most of the gain (up to 17 points) on cpu and mem, and a third to two thirds of it on disk.

**Consequence for H3.** H3 compares the selector with the registered comparator c1, and it holds. But on D2, H3 mostly measures "M-BU over-covers parents", which Phase 4 already established, rather than the value of decision-aware selection.

## 3. Allocation-rule conditioning (D-044, log only)

**What was counted.** For both margin bases:
- Phase 4 M-TD margins, computed on the route's own forecast;
- PCR margins, computed on S·ŷ_bottom.

Every partition × lead × route × parent node was counted, for any margin level and any of the test, V1 or V2 margin sets. With tol = 1e-9 · max(1, |m_parent|):

| margin basis | literal condition (brief) | of which Σ max(m_c, 0) = 0 (fallback) | ill-conditioned | partitions with ill-conditioned cases | outside the two D-042 partitions |
|---|---|---|---|---|---|
| Phase 4 M-TD | 45,033 | 43,935 | 1,377 | 68 | 66 |
| PCR | 48,206 | 47,049 | 1,479 | 68 | 66 |

- **Literal condition (from the brief):** Σ max(m_c, 0) < tol, or every child margin within tol of 0.
- **Ill-conditioned:** 0 < Σ max(m_c, 0) < tol (shares decided by rounding-size positive parts), or every child margin within tol of 0.

**The literal count is dominated by a well-defined case.** In almost all of it, every child margin is ≤ 0, often clearly negative. The rule then uses the fallback shares by design, and rounding cannot move it off them.

**The ill-conditioned cases are rounding noise, not small-but-real margins.**
- Median Σ max(m_c, 0) is 2.4e-13; the maximum is 2.3e-8.
- **All of them are at margin level q = 0.5**, which only scenario cm_r1 uses. There, median residuals are exactly 0 or rounding noise.
- The primary scenario (q = 0.95) and all SLA scenarios have **no** ill-conditioned case.
- About 92 % of cases are ill-conditioned on both margin bases.

**Are any outside the two known partitions? Yes: 66 partitions** (full list in FU3), all at q = 0.5:

| dataset · metric | models (partitions) |
|---|---|
| D2 cpu | dlinear (12), itransformer (16), patchtst (12), snaive (2), persistence (3) |
| D2 mem | persistence (3), dlinear (7), patchtst (6); one each for arima, chronos_bolt_small, lgbm_local, ridge |
| D1 cpu | persistence (3) |

- "Every child margin ≈ 0" occurs only in D2 mem persistence v1.0, folds 1–3.
- Only the two D-042 partitions showed endpoint differences. In the other 66, both margin bases land on the same side of the switch.

**Treatment.** Nothing changed. The cm_r1 M-TD and PCR results of these partitions depend on rounding noise; this is now stated. No primary-scenario or SLA number is affected.

## 4. Quantile non-additivity at parents (exploratory)

This section is exploratory and descriptive. It was not pre-registered and makes no claim.

**Data.** Validation residuals of the coherent point S·ŷ_bottom (the residuals PCR uses), test margins, every route × fold × seed. The table gives medians; FU4 has the IQRs and every lead.

| dataset · metric · parent level | children | child-residual correlation (median) | Σ child margins / parent margin, q = 0.95 | q = 0.99 | test coverage of Σ children's reservations, q = 0.95 | parent's own reservation, q = 0.95 |
|---|---|---|---|---|---|---|
| D2 cpu · cluster | domains | 0.85–0.92 | 1.03–1.06 | 1.02–1.05 | 0.94–0.95 | 0.93–0.94 |
| D2 cpu · domain | machines | 0.46–0.63 | 1.26–1.40 | 1.19–1.41 | 0.97–0.98 | 0.94 |
| D2 mem · cluster | domains | 0.81–0.86 | 1.06–1.08 | 1.02–1.07 | 0.94–0.95 | 0.93 |
| D2 mem · domain | machines | 0.36–0.46 | 1.36–1.46 | 1.30–1.43 | 0.97–0.98 | 0.93 |
| D1 cpu · cluster | machines | 0.02–0.03 | 1.05–1.24 | 1.31–1.43 | 0.95–0.96 | 0.95 |
| D1 disk · cluster | machines | 0.00–0.02 | 1.05–1.26 | 1.39–1.82 | 0.95–0.96 | 0.94–0.95 |
| D1 mem · cluster | machines | 0.03–0.07 | 1.24–1.38 | 1.36–1.42 | 0.95–0.96 | 0.94–0.95 |

**Figure** (`figures/phase5_nonadditivity.png`): the ratio against the median child-residual correlation, coloured by dataset. On D2 the ratio falls steadily from about 1.6 to 1.0 as correlation rises from 0.3 to 1.0. D1 sits at correlation ≈ 0 with a wide spread of ratios (0.7–10).

**Reading.**
- **D2 domains:** child margins sum to 1.2–1.5 times the parent's own margin. Summing the children's reservations over-covers the parent: 97–98 % coverage at q = 0.95. This is the M-BU parent over-coverage measured in Phase 4.
- **D2 clusters:** the children (domains) are highly correlated, so quantiles nearly add (ratio ≈ 1.05) and coverage stays near target.
- **D1:** child residuals are almost uncorrelated. The ratio exceeds 1, but summing the children's reservations raises parent coverage only slightly (0.95–0.96 vs 0.94–0.95).

This fits D1's small M-BU / M-TD gap in Phase 4. It suggests the D1 parent is dominated by a few machines, but that was not tested.

## 5. Rule-table stability (FU5)

Primary scenario; 20 dataset × metric × lead cells; 120 per-fold selections (D2: 3 folds, D1: 8). The modal route is the most frequent per-fold route, with ties broken lexically.

| stability level | share of folds equal to the modal choice: mean (range over cells) |
|---|---|
| Route (model, method, policy) | 0.31 (0.25–0.50) |
| (method, policy) | 0.35 (0.25–0.67) |
| Margin-policy family (M-IND, M-BU, M-TD, PCR, static) | 0.62 (0.33–1.00) |

**Non-modal selections** (83 of 120), compared with the modal route on the same fold:

| | result |
|---|---|
| Test cost | within 1 % in 35 %, within 5 % in 70 %; median −0.6 % (the fold's own choice is slightly cheaper) |
| Validation cost of that fold | within 2 % in 33 %, within 5 % in 64 %; the fold's choice is better by construction |
| MCS (10 %) | inside at some level of the lead: 74 %; at every level: 33 % |

**Is the instability choice among near-ties?**
- **On test, largely yes.** Routes chosen by different folds cost about the same (70 % within 5 %), and three quarters are in the MCS at some level.
- **On validation, no.** The validation ranking changes between folds by real margins: two thirds of non-modal choices beat the modal route on their fold's validation by more than 2 %.

So the selector is choosing among routes with near-equivalent test cost, guided by a validation ranking that is not stable across folds. Stability is about twice as high at the margin-policy family level (0.62) as at the route level (0.31). A rule table stated as "use margin policy X" is more transferable than one naming a route.

**Exceptions.** D1 cpu lead 43 and D1 mem leads 7 and 43:
- D1 cpu lead 43: the fold's choice differs from the modal route by −13 % on test.
- D1 mem lead 7: by −25 % on test.
- D1 mem lead 43: no selection is in the MCS at any level.

## 6. CI on the report commit

The macOS job on 7373f9a first failed because no hosted runner was acquired (GitHub capacity), so no tests ran. After a re-run it **passed** (1 min 39 s). The Ubuntu job passed (39 s). Run: https://github.com/KADOUMAAbdelhak/decision-aware/actions/runs/48083154963

## 7. Decisions, tests, commits

- **D-044 (log only):** the allocation-rule conditioning census of §3. No other decision was needed: item 1 is cited, and items 2, 4 and 5 are descriptive.
- **Tests:** 175 pass (`pytest`), including 3 new unit tests that cover the conditioning categories, the c2 scenario rule and the modal tie-break. `ruff check` and `ruff format --check` are clean.
- **Code commits:**
  - 7436505: follow-up module and `da decision pcr-followup`;
  - 5ad7f26: FU table generator and tests;
  - this report, D-044 and the FU3 trim: in the commit that adds this file.
