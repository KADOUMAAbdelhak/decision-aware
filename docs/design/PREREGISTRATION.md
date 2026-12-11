# Pre-registration — Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry

| | |
|---|---|
| Version | **1.3 (amendment, frozen)** — git tag `prereg-v1.3`. v1.2 is git tag `prereg-v1.2`, v1.1 is git tag `prereg-v1.1`, v1.0 is git tag `prereg-v1.0`. Every change after v1.0 is a logged deviation (§13) and listed in the changelogs below. |
| Author | Withheld for double-blind review |
| Drafted | 2026-12-03 (v0.9 before any data-derived quantity; v1.0 after the Phase 1 review, **before any forecasting model was fitted**) |
| History | v0.9: draft with Phase 1 proposals (TBD-P1). v1.0: Phase 1 review decisions D-013…D-019, split amendment D-021/D-022, full protocol for Phases 2–5. v1.1 (2026-12-05): Phase 2 review decisions, validation-only re-run rules, Phase 3 protocol details (D-029…D-031). v1.2 (2026-12-06): Phase 3 review decisions and the complete Phase 4 decision-layer protocol, before any decision quantity was computed (D-034…). v1.3 (2026-12-07): PCR (proposed after the Phase 4 results, F0) and the complete Phase 5 selector protocol, before any PCR or selector quantity was computed (D-041). |

Project alignment: RQ1/WP1 (forecasting runtime resource parameters), WP2 (consistency of
predictive profile fields across levels), RQ3/WP5 (operational value of dynamic versus static
profiles, *in simulation*). Project RQ2 (incremental retraining) is out of scope.

---

## Amendment v1.3 — changelog (2026-12-07)

**Status.** Written after the Phase 4 review, the Phase 4 follow-up (D-037–D-039) and
PHASE4_CHECK2 (D-040), and **before any PCR or selector quantity was computed**: no PCR
margin, λ, reservation or cost and no selector choice has been evaluated on any split. Items
F0–F11 add one proposed decision policy (PCR) and complete §9 (selector) for Phase 5. Logged as
D-041. Every Phase 4 object is unchanged; "M-TD" below always means the Phase 4 primary M-TD
(E6 with the amended positive-part allocation, D-036/D-037; margins on the route's own
residuals, D-040).

### F0. Honesty statement
PCR (pooling-calibrated coherent reservation) was proposed **after** the Phase 4 test results
showed a coherence dilemma: M-BU over-provisions parents because it ignores risk pooling (D2
parents violate 1.5–3.3 % against a 5 % target and cost 12–26 % more than M-IND), while M-TD
under-provisions children (D2 machines 10–16 % violations against 5 %). PCR is specified
completely in F2–F3 **before any of its numbers are computed** and is evaluated **once**, under
the unchanged frozen protocol: the same splits, cross-fitting, scenarios, normalisation (E9),
≥ 75 % scenario rule (E8) and 5 % practical-relevance threshold (§11). The paper will state
that the method was motivated by the Phase 4 findings.

### F1. Part 0 outcome (PHASE4_CHECK2, D-040)
Only the `independent` route is incoherent (all others ≤ 1.7e-10). Phase 4 calibrates every
margin on residuals of the route's own forecast; for `independent`, M-TD's parent margins
therefore come from ŷ_parent residuals while its point part is S·ŷ_bottom. A residual-
consistent variant changes M-TD cost by a median −0.8 % to +1.7 % per cell (no cell ≥ 5 %);
primary Phase 4 results are unchanged. **PCR always calibrates every margin on residuals of the
coherent point it uses, S·ŷ_bottom (F2–F3)**, whatever the route.

### F2. PCR definition
For a route (base model, reconciliation method), lead h and margin level q (from the scenario's
rule, E5):
1. **Coherent point:** ŷᶜ = S·ŷ_bottom, from the route's bottom forecasts. For coherent routes
   ŷᶜ = ŷ (to the stored tolerance); for `independent` the parents become bottom-up sums.
2. **Residuals:** e_i = y_i − ŷᶜ_i at every node, on the calibration data of F3.
3. **Own margins:** m_i = type-7 quantile of e_i at level q, every node.
4. **Pooled top-down allocation** a: the top node keeps m_top; each parent's allocated margin
   goes to its children in proportion to max(m_c, 0) / Σ_siblings max(m_c′, 0), with the
   outer-train mean-level fallback when every child margin is ≤ 0 (D-036/D-037), recursively
   level by level (D2: cluster → fd1 domains → machines). Bottom allocated margins a_b.
5. **Blend:** m_b(λ) = λ·m_b + (1 − λ)·a_b, λ ∈ Λ = {0, 0.1, …, 1.0} (11 values).
6. **Reservation:** R(λ) = S·(ŷ_bottom + m_b(λ)), coherent by construction.
   λ = 1 reproduces Phase 4 M-BU exactly for every route (bottom margins are residuals of
   ŷ_bottom in both). λ = 0 reproduces Phase 4 M-TD exactly for coherent routes, and the D-040
   residual-consistent M-TD variant for `independent`.
7. **One λ per hierarchy:** per dataset × metric × route × fold × seed × lead × scenario, the same
   λ at every node and level. No level-specific λ in any primary analysis.
8. Not-estimable reconciliation cells (MinT-sample, C9) are skipped as in Phase 4.

### F3. Calibration and λ selection (no test information; honest validation scores)
Validation halves V1, V2 and the embargo follow C8/E7. ŷᶜ_cross: V2 rows from the V1-fitted
reconciler and V1 rows from the V2-fitted one; ŷᶜ_in: each half from its own fit (methods
without fitted parameters: the same forecasts). Both are made coherent by step F2.1.
Cost of a candidate λ on a row set = the E9 normalised cost on those rows: per node, the sum of
route cost over the rows divided by the sum of the reactive reference's cost over the same rows
(reference as in Phase 4 for that split: on validation each half with the other half's
margins), averaged over the valid nodes of each level, then with equal weight across levels.
* **Test evaluation.** Margins (own and allocated) are quantiles of y − ŷᶜ_cross on V1 ∪ V2 (as
  E7). λ*_test = argmin_λ of the Phase 4-style cross-fitted validation cost on V1 ∪ V2: V2 rows
  use ŷᶜ_cross with margins from V1 residuals of ŷᶜ_in, V1 rows likewise with V1 and V2 swapped
  (exactly the E7 validation evaluation, with PCR(λ)). The test reservation uses λ*_test.
* **Validation score (selector input).** To score V2: margins are quantiles of the V1
  in-half residuals (y − ŷᶜ_in on V1); λ_V1 = argmin_λ of the cost on V1 rows with ŷᶜ_in and
  those margins (in-sample); then V2 is scored with ŷᶜ_cross, the V1 margins and λ_V1. Swap
  for V1. PCR's validation cost = the node sums over the union of the two scored halves.
  Declared limitation: λ selection on in-half margins is slightly optimistic; the scored half
  is never used for any PCR quantity.
* **Ties:** among λ whose cost is within 1e-9 relative of the minimum, the **largest λ**
  (BU side, more conservative). Deterministic.
* **PCR-0.5 (ablation, not a selector candidate):** λ fixed at 0.5, same margins.
* Neural seeds: λ is chosen per seed; metrics are the mean over seeds of per-seed metrics (E5).

### F4. Selector (RQ-C; completes §9)
* **Candidates:** every (base model, method, policy) of the primary base-forecast set with
  policy ∈ {M-IND, M-BU, M-TD, PCR(λ*)}, plus the four static profiles (D-039).
* **Objective:** validation normalised cost (E9, level-equal) on V1 ∪ V2 as scored in E7 (PCR:
  F3); neural routes scored as the mean over seeds.
* **Per-fold selection (primary).** For each dataset × metric × lead × scenario and each outer
  fold, the candidate with the lowest validation cost of that fold is selected and applied to
  that fold's test block. Ties (within 1e-12 relative) broken by the lexical order of
  (model, method, policy). The selector's test cost = the mean over folds of the selected
  candidate's test normalised cost (seed-averaged).
* **Rule table (readable output).** Per dataset × metric × lead × scenario, the candidate with
  the lowest validation cost averaged over folds. Reported in full (appendix) and summarised by
  policy, method and model family.
* **Stability and simplicity:** number of distinct routes in the rule table (per dataset ×
  metric, primary scenario over leads, and over all scenarios); fold-wise stability = share of
  folds whose per-fold selected (method, policy) equals the modal per-fold (method, policy);
  distribution of λ* per dataset × metric × lead.
* **Comparators** (per fold, evaluated on test):
  1. **Accuracy-aware two-stage:** the base model with the lowest validation MASE of its
     independent base forecasts (level-equal mean of the level MASE, mean over seeds; Phase 3
     per-fold table) per dataset × metric × lead × fold, then MinT-shrink + M-BU.
  2. The same model with independent + M-IND.
  3. The same model with BU + M-BU.
  4. Static profiles: the best of the four on validation (per fold); p95-coherent and
     p99-coherent also reported individually.
  5. The selector without PCR (candidate set minus PCR).
  6. The ex-post test oracle (per fold, lowest test cost), reference for regret only.
* **Regret** = selector test cost − oracle test cost (absolute and relative to the oracle).

### F5. Pre-declared Holm families (Phase 5)
DM-HLN on per-origin normalised cost differentials, test origins of all folds pooled in time
order, seeds averaged per origin; block length by the §11 rule on validation cost differentials
(floored at the maximum lead); moving-block bootstrap CIs; primary scenario.
* **F-PCR:** PCR(λ*) vs M-BU, vs M-TD and vs M-IND, same base model and method, per-origin
  level-mean normalised cost; one family per dataset × metric × level × lead (over base models
  × methods × 3 comparisons).
* **F-SEL:** selector vs each of comparators 1–5, per-origin level-equal normalised cost (mean
  over levels of the per-origin level costs; each fold's origins use that fold's selection); one
  family per dataset × metric × lead (5 comparisons).
* **MCS (10 %)** over all candidates including PCR(λ*), per dataset × metric × level × lead,
  primary scenario (as E11, D-035 deduplication).

### F6. Calibration error (new metric)
CE = mean over levels of |violation rate − target|, target = τ (SLA rule) or 1 − q
(cost-matched rule), per route and per selected policy, every scenario. PCR claim: CE(PCR) <
CE(M-BU) and CE(PCR) < CE(M-TD), while staying coherent (max relative incoherence ≤ 1e-8).

### F7. Headline claims and the scenario rule
Unchanged rule: a headline claim needs the same direction in ≥ 75 % of the 12 scenarios
(counting both rule families, E8); practical relevance = Holm-significant and |rel| > 5 %
(primary scenario). Pre-declared headline contrasts (per dataset × metric, median over routes
and leads where applicable): (H1) PCR CE below M-BU and below M-TD; (H2) PCR cost vs M-BU, vs
M-TD and vs M-IND; (H3) selector vs comparator 1 (decision- vs accuracy-aware); (H4) selector vs
comparator 5 (PCR's contribution); (H5) selector vs the best static profile. For the scenario
grid, selection, λ* and comparators are recomputed per scenario. Every failure of the rule is
stated plainly.

### F8. Secondary analyses
λ* distribution (interior 0 < λ* < 1 vs endpoints; by lead, dataset, cost ratio); PCR-0.5 vs
PCR(λ*); rule stability and simplicity (F4); dynamic vs static via the selector (share of
selections that are static, cost difference); contrast cases D1 disk and D2 memory reported
separately. **Transfer (secondary):** the (method, policy) of one dataset's rule table, applied
to the other dataset with that dataset's own accuracy-selected base model (comparator 1's
model) per fold; leads matched by rank (shortest ↔ shortest); test cost vs that dataset's own
selector, per metric pair (D1 cpu ↔ D2 cpu, D1 mem ↔ D2 mem; D1 disk to D2 cpu and mem).
Missing combinations (not-estimable method) are reported as missing.

### F9. Sensitivity
v1.0 base-forecast set (primary scenario only); fold-wise; seeds; D2 hour-181 exclusion; the
registered M-TD allocation (D-036: shares m_c / Σ m_c) inside PCR's allocation, primary scenario
only.

### F10. Runs, storage and runtime gate
PCR (λ grid, λ*, PCR-0.5) for every route, fold, seed, lead and scenario, both validation
protocols and test; primary set, plus the v1.0 set (primary scenario reported). Stored: per-λ
level aggregates (normalised cost, violation rate, over-provisioning per level) for every split
protocol; node sums and per-origin level-mean costs for λ* and PCR-0.5 (test, primary scenario;
validation primary scenario for block lengths). Completeness and coherence checks over every
stored PCR cell. Storage ≤ 60 GB additional; runtime gate 10 h on a benchmark of D2 CPU fold 1
(above either → stop and ask). Caching keyed on input content hashes and the PCR code version
(C11).

### F11. What is not changed
Splits, folds, leads, base forecasts, reconciliations, Phase 4 policies and results, the
scenario grid, normalisation, block-length rule, practical threshold, Holm structure of Phase 4.

## Amendment v1.2 — changelog (2026-12-06)

**Status.** Written after the Phase 3 review and **before any decision-layer quantity was
computed** (no margin, reservation or cost has been evaluated on any split). Items E1–E4 answer
the Phase 3 open questions; E5–E14 complete §8 (decision layer) and §11 for Phase 4. Logged as
D-034 onward. Sections of v1.1 that a change touches are marked "(v1.2: En)".

### E1. ERM — unchanged
The pre-registered unregularised closed form is kept; no regularised ERM is added (that would be
a new method chosen after test results). Its out-of-sample failure (overfitting with nearly
collinear regressors; worse than independent on cross-fitted validation and on test) is a
finding. ERM stays in the route set; the validation-only selector (Phase 5) may reject it.

### E2. D1 CPU cluster gain — exploratory incoherence analysis
Not framed as "reconciliation repairs a constructed hierarchy": the D2 hierarchy is also
constructed and shows no gain. Candidate explanation: the size of the base-forecast incoherence
on validation. Tested as an **exploratory** analysis (Phase 4 report C4.6), in no Holm family:
across all dataset × metric × level × base model × lead cells (parent levels), Spearman ρ
between the validation incoherence of the independent forecasts — mean |ŷ_parent − Σ ŷ_children|
over parents and origins of the level divided by the mean |y_parent| — and the Phase 3 test rel
(%) of BU and of MinT-shrink at that level; scatter coloured by dataset. Measured / constructed
stays a descriptive label.

### E3. BU ≈ MinT-shrink — all routes kept
Every pre-registered route is kept. That summation of bottom forecasts captures essentially all
of the projection gain where any gain exists is reported as a finding.

### E4. Reduced PatchTST on D1 — limitation
Kept and reported as a limitation; the bias is conservative (PatchTST still enters the D1 memory
MCS at leads 7–43).

### E5. Reservations and margin rules (completes §8)
Route = (base model, reconciliation method incl. independent, margin policy). Reservation at
node i, origin t, lead h: R = ŷ + m, ŷ the route's point forecast (reconciled or independent).
Residuals e = y − ŷ. Quantiles: linear interpolation (Hyndman–Fan type 7, `numpy` default).
* **SLA rule** (pre-registered; primary family): m = q_{1−τ}(e), τ ∈ {1 %, 5 %}, per node,
  route and lead.
* **Cost-matched rule** (new in v1.2; secondary family): m = q_{r/(1+r)}(e), the newsvendor
  service level for r = c_under/c_over: r = 1, 5, 10, 20 → 0.5, 0.8333, 0.9091, 0.9524.
* Neural seeds: margins, reservations and costs are computed per seed; a route's metric is the
  mean over seeds of the per-seed metric (as C9).

### E6. Margin policies (exact definitions)
* **M-IND:** R_i = ŷ_i + m_i at every node. Reservations may be incoherent even when ŷ is.
* **M-BU:** bottom R_b = ŷ_b + m_b; every parent R = Σ of its children's R (recursively on D2:
  machine → domain → cluster).
* **M-TD:** the top node keeps its own margin m_top; each parent's (allocated) margin a_p is
  allocated to its children in proportion to the children's own margins,
  a_c = a_p · m_c / Σ_siblings m; if Σ_siblings m ≤ 0, in proportion to the children's
  outer-train mean levels (the td_hist means); recursively from the top. Bottom R_b = ŷ_b + a_b.
* **Construction for M-BU and M-TD (author decision 2026-12-06, D-034):** reservations are built
  **from the bottom nodes**: R = S·R_bottom. For a coherent route this equals ŷ + a at every
  node exactly (M-TD: R_top = ŷ_top + m_top). For the independent route, the parent point part
  is therefore the bottom-up sum; M-BU and M-TD are coherent for every route, and F-DEC1 includes
  the independent route.
* **No clipping** of reservations at 0 or at capacity (clipping breaks coherence). Reported:
  count of negative reservations; share of reservations above physical capacity where capacity
  is known — D1 CPU: machine core counts (36, 48, 36, 36, 20, 36, 24; cluster 236); D2 CPU:
  96 cores per machine; D2 memory: 100 normalised units per machine; domain/cluster capacity =
  Σ of their machines. D1 memory and disk (bytes) have no documented capacity: not reported.

### E7. Margin calibration data (no in-sample optimism on the evaluated split)
Calibration origins exclude the C8 embargo [c, c + H) for every route.
* **Test evaluation:** margins from the route's validation residuals on V1 ∪ V2 — cross-fitted
  for reconciled routes (Phase 3 V1/V2 outputs), raw base residuals for the independent route.
* **Validation evaluation** (selector input, Phase 5): to evaluate on V2, the reconciler is
  fitted on V1, the margins are quantiles of V1 residuals of that same V1-fitted reconciler,
  and both are applied to V2; to evaluate on V1, swap V1 and V2. Methods without fitted
  parameters (independent, BU, TD, MO, OLS, WLS-struct) use their own residuals on the
  calibration half. Stated limitation: reusing V1 for both reconciliation and margins is
  slightly optimistic about the margins; the evaluated half is never used for either.
* **Static-profile baselines** (project RQ3): fixed R per node, constant over origins and leads,
  = outer-train p95 or p99 of y (joint-observed train points). Independent variant: every node
  its own quantile. Coherent variant: bottom nodes their own quantile, parents = Σ children.
  Evaluated on the same origin and target sets as the dynamic routes at every lead and split.

### E8. Cost scenarios and primary scenario
c_over = 1, c_under = r ∈ {1, 5, 10, 20}; per-origin cost = max(R − y, 0) + r·max(y − R, 0).
Scenario = (margin rule and level, r): SLA τ ∈ {1 %, 5 %} × r ∈ {1, 5, 10, 20} (8) and
cost-matched at each r (4): **12 scenarios**. **Primary scenario: SLA rule, τ = 5 %, r = 10.**
All others are robustness checks. A headline claim must hold in the same direction in ≥ 75 %
of the 12 scenarios (≥ 9); the report states it whenever it does not.

### E9. Normalisation (completes §8)
Reactive reference = persistence + independent + M-IND under the same margin rule and level, in
the same scenario, lead, split, fold and evaluated origin set. Per node: normalised cost = route
cost / reactive cost (each the mean over the evaluated origins); per-origin normalised cost =
cost_{i,o} / mean_o(reactive cost_i). Average within each level over nodes, then equal weight
across levels. Zero-scale nodes (D-027) and nodes with zero reactive cost are excluded from
normalised averages but stay in every sum (M-BU / M-TD parents, absolute costs).

### E10. Decision metrics
Per dataset × metric × level × lead × route × scenario, on validation and test: normalised and
absolute cost; violation rate P(y > R) against the target (τ, or 1 − r/(1+r)); mean
over-provisioning max(R − y, 0), absolute and relative to the mean level of the node; reservation
conflict |R_parent − Σ R_children| per parent, absolute and relative to |R_parent|; pooling gap
at each parent = (R^{M-BU} − R^{M-TD}) / mean level of the parent.

### E11. Pre-declared Holm families for Phase 4 (completes §2 B2/B3 and §11)
DM-HLN on per-origin normalised cost differentials (mean over the nodes of a level), per lead
and level, test origins of all folds pooled in time order, seeds averaged per origin; block
length by the §11 rule on validation cost differentials.
* **F-DEC1:** M-BU vs M-IND and M-TD vs M-IND, same base model and method; one family per base
  model × dataset × metric × level × lead (over methods × 2 policies).
* **F-DEC2 (project RQ3):** for each base model, its best-validation-MASE route — the method
  (independent included) with the lowest validation MASE (cross-fitted, equal level weights) per
  dataset × metric × lead — with M-TD and with M-BU, vs static p95 and p99, each in its coherent
  and independent variant (8 comparisons per base model); one family per dataset × metric ×
  level × lead (over base models × comparisons).
* **F-DEC3:** reconciled route (MinT-shrink, BU) vs independent, same base model, margin policy
  M-IND; one family per dataset × metric × level × lead (over base models × 2 methods).
* **MCS (10 %)** over all routes (base model × method × policy) and the static baselines, on
  normalised cost, per dataset × metric × level × lead, in the primary scenario.
* Relative effects: moving-block bootstrap CIs; 5 % practical-relevance threshold (§11).

### E12. Accuracy–decision agreement (RQ-B, descriptive)
Per dataset × metric × level × lead × scenario and per margin policy: Kendall τ-b between the
ranking of the (base model × method) routes by test MASE and by test normalised cost, with a
moving-block bootstrap CI over test origins. Also: how often the best-MASE (model, method) route
differs from the best-cost route (model, method, policy).

### E13. Runs, sensitivity and storage
Primary base-forecast set (C5): all scenarios, validation halves and test. v1.0 sensitivity set:
primary scenario only. Robustness: full scenario grid, fold-wise, seeds, D2 hour-181 exclusion,
v1.0 set. Stored: aggregates for every cell; per-origin level-mean cost series only where needed
(F-DEC1–3 and the MCS on test; validation, all routes, primary and each cost-matched scenario
for the Phase 5 selector). Storage budget ≤ 100 GB; runtime gate 10 h (B3), above either →
stop and ask.

### E14. Phase 4 caching
Decision outputs are keyed on the content hashes of every input (base partition, reconciliation
partition outputs) and the decision-code version (C11).

## Amendment v1.1 — changelog (2026-12-05)

**Status.** Written after Phase 2 test results had been seen. Every change below is therefore
(i) a general rule applied to all families alike, (ii) triggered only by **validation-side**
diagnostics (validation selections and training logs), (iii) logged as a deviation in
`DECISIONS.md` (D-029…D-031), and (iv) accompanied by the frozen-v1.0 version as a
pre-registered **sensitivity analysis**. Nothing here uses test-period data or test results.
Sections of v1.0 that a change touches are marked "(v1.1: Cn)".

### C1. Ridge at the upper α boundary → general grid-boundary rule (C3)

*What.* No Ridge-specific change; the general rule C3 applies. Reporting adds a closeness
diagnostic: for a Δ-target Ridge, α → ∞ shrinks every coefficient to 0, so the forecast tends
to y_t + (mean training Δ_h), i.e. persistence plus the mean change. Per dataset × metric ×
level × lead (validation and test) we report the correlation of Ridge and persistence
forecasts and mean |ŷ_Ridge − ŷ_persist| divided by the persistence MAE.
*Why.* α = 1000 (grid edge) was selected in 23 of 30 v1.0 runs; the diagnostic tells whether
"Ridge is best on D2" means "lightly adjusted persistence is best on D2". This is a finding,
not a defect.

### C2. Global LightGBM scaling — unchanged

*What.* The v1.0 mean-level scaling (§6) is kept. The failure mode on near-constant series
(e.g. D1 memory `machine06`) is reported as a finding about global models across
heterogeneous hierarchy levels. Global LightGBM stays in the route set; the Phase 5 selector
(validation only) will reject it where it is bad on validation.
*Why.* Changing the scaling after test results were seen would be test-informed tuning.

### C3. Grid-boundary rule (all tuned families)

*What.* For each family × dataset × metric: if the validation-selected value of a tuned
hyperparameter equals an endpoint of its pre-declared grid in ≥ 50 % of runs, the grid is
extended **once** by three further values beyond that endpoint at the same spacing, and the
value is re-selected on validation (same rule as §6). If the selection is still at the new
boundary it is kept and reported. A *run* is one partition (fold; × seed for neural models):
hyperparameters are chosen once per partition on validation MAE averaged over leads and nodes
(§6), so there is no separate per-lead choice. **Two-point grids are exempt** (LightGBM
num_leaves {15, 31}; neural input size {60 min, 4 h}): every selection on a two-point grid is
an endpoint, so the rule carries no information; their choice frequencies are reported.
(Upward extension of the input size would also exceed the 512-step common context of §5.)
*Outcome (v1.0 manifests, `PHASE3_RERUN_PLAN.md`).* Ridge triggers at the upper edge on
D2 cpu (3/3 folds), D2 mem (3/3), D1 mem (8/8) and D1 disk (6/8); D1 cpu does not (3/8).
The Ridge grid for those cells becomes {1e-2, …, 1e3, **1e4, 1e5, 1e6**}.
*Why.* An edge selection means the grid, not the data, limited the choice. The exemption of
two-point grids is an author decision (2026-12-05, D-029).

### C4. Training-budget rule (all neural families)

*What.* For each neural family × dataset × metric: if early stopping did not trigger before
the 2,000-step cap (selected input size ran all 2,000 steps) in ≥ 50 % of runs (folds × seeds),
that family is re-run on that dataset × metric **once** with the cap raised to **6,000 steps**,
same patience (10 checks of 100 steps), same seeds {0, 1, 2}, same input-size grid (both sizes
re-trained, re-selected on validation).
*Outcome.* DLinear and PatchTST trigger on all 5 dataset × metric cells, iTransformer on 4
(not D1 mem, 46 %). Projected rerun time 15.5–32.3 h (central 18.9 h; iTransformer 10.1–21.5 h),
above the A3 gate at the high bound; the author decided to run the literal rule (D-029).
*Why.* An undertrained modern baseline invites a fairness objection; the rule is the same for
every neural family and uses only training logs.

### C5. Primary and sensitivity variants of base forecasts

*What.* Re-runs under C3/C4 are stored as variant `prereg_v1.1` and become the **primary**
base forecasts of the affected cells; the original runs stay in the store as variant
`prereg_v1.0` and are reported as a **sensitivity analysis** (route accuracy in Phase 3, and
decision results in Phases 4–5, under both versions). Unaffected cells have one run, valid
under both versions.

### C6. Contrast cases

*What.* D1 disk is labelled a **contrast case** in reporting, together with D2 memory. Both
keep identical treatment in every analysis (methods, decision layer, selector); no
metric-specific handling.

### C7. Zero-scale nodes (D-027 made explicit)

*What.* A node whose outer-train naive scale is 0 (only D2 memory `m_3603`, constant at 4.0)
stays in the hierarchy (S matrix, sums, reconciliation, absolute-scale metrics, coherence,
peak metrics). It is excluded only from scaled metrics (MASE/RMSSE and the per-origin scaled
losses used by DM-HLN and MCS) and, in Phase 4, from per-node cost normalisation.

### C8. Cross-fitted reconciliation on validation (Phase 3–5)

*What.* Reconciliation fitted on validation residuals and applied to the same validation
forecasts is in-sample and optimistic (ERM most of all). Therefore:
* **Test forecasts:** each reconciliation is fitted on the full validation block of the fold.
* **Validation forecasts:** the validation origins (time-ordered) are split at the median
  origin index c into V1 = {o < c} and V2 = {o ≥ c + H}, H = max lead in steps (D1 43, D2 30),
  so that no V1 target time is at or after a V2 target time. Fit on V1 → apply to V2; fit on
  V2 → apply to V1; the union is the out-of-sample reconciled validation set. Origins in
  [c, c + H) are embargoed: not scored on validation for any route (independent included),
  so all validation comparisons use one common origin set. Counts per fold: D1 38–43 of
  1,839–1,888; D2 30 of 1,395–1,410 (`PHASE3_REPORT.md`).
* Methods without fitted parameters (independent, bottom-up, top-down and middle-out with
  forecast proportions, OLS, WLS-struct) are unaffected; top-down historical proportions use
  outer-train means only, so they are unaffected as well.

### C9. Reconciliation details (Phase 3; completes §7)

* Fitted per dataset × metric × base model × variant × fold × seed × lead; residuals
  e = y − ŷ at a lead come from validation forecasts at that lead; float64 throughout.
* **OLS** W = I; **WLS-struct** W = diag(S·1); **WLS-var** W = diag of the uncentred mean
  squared residual; **MinT-sample** W = centred sample covariance (ddof 1), used only where it
  is full rank with condition number < 1e10, otherwise the cell is recorded "not estimable"
  (no fallback); **MinT-shrink** Schäfer–Strimmer: centred sample covariance (ddof 1) shrunk
  towards its diagonal with λ = Σ_{i≠j} Var̂(r_ij) / Σ_{i≠j} r_ij², clipped to [0, 1]; series
  with zero residual variance get zero correlations; no ridge term. **Robust MinT** = MinT-shrink
  on residuals winsorised per series at their 1st/99th percentiles (of the fitting set).
  Projections use G = (S′W⁻¹S)⁻¹S′W⁻¹ evaluated in the equivalent form
  P = S·G = I − W·U(U′WU)⁻¹U′ (U′ = [I, −S_agg]), which does not invert W.
* **Non-negative** OLS, WLS-var, MinT-shrink: argmin_b (ŷ − Sb)′W⁻¹(ŷ − Sb) s.t. b ≥ 0, solved
  per origin; base forecasts are **not** clipped beforehand. Where the unconstrained solution
  is already non-negative it is the constrained solution and is used unchanged. Series with
  zero residual variance (a perfectly forecast constant series) enter as the limit W_ii → 0,
  i.e. the equality ỹ_i = ŷ_i — the same limit the projection form above gives.
* **Top-down, historical proportions:** p_j = mean(y_j) / mean(y_top) over the outer-train
  block (joint-observed points); bottom = p_j·ŷ_top. **Top-down, forecast proportions:** from
  the top down, each child's reconciled value = parent reconciled value × child base /
  Σ siblings' base (Athanasopoulos et al. 2009). **Middle-out** (D2, middle = fd1): fd1 base
  forecasts; below fd1 top-down forecast proportions; above fd1 bottom-up.
* **ERM** (Ben Taieb & Koo 2019): hierarchicalforecast `ERM(method="closed")` (the
  unregularised closed form) fitted on the full fitting set. The lasso variants (`reg`,
  `reg_bu`) build a dense design of size (n·T) × (m·n) (D2 ≈ 308,000 × 45,100, ≈ 110 GB) and
  are infeasible here.
* Neural seeds: each seed is reconciled separately; a route's metric is the mean over seeds of
  the per-seed metric, with the seed std reported; no seed ensembling in the primary analysis.

### C10. Pre-declared Holm families for Phase 3 (completes §2 A2 and §11)

Per-origin scaled losses (mean over the nodes of a level), test origins of all folds pooled in
time order, DM-HLN per lead, as in Phase 2.
* **F-REC:** every reconciliation method vs independent, same base model; one family per base
  model × dataset × metric × level × lead.
* **F-BU:** MinT-shrink vs bottom-up, same base model; one family per dataset × metric ×
  level × lead (over base models). The key test of whether optimal combination adds anything
  beyond summation.
* **F-TD:** bottom-up vs top-down (historical proportions), same base model; one family per
  dataset × metric × level × lead (over base models).
* MCS (10 %) over all routes (base model × reconciliation method) per dataset × metric ×
  level × lead; relative effects with moving-block bootstrap CIs (block rule of §11) and the
  5 % practical-relevance threshold.

### C11. Evaluation caching

*What.* Evaluation caches are keyed on the content hash (SHA-256) of the input forecast
partition (and, for reconciled forecasts, of every input artefact), not only on the
configuration; every evaluation output records its own content hash in a manifest.
*Why.* Phase 2 found a stale-cache defect (cache keyed on configuration only).

---

## 1. Motivation and claims scope

Cloud operators forecast telemetry at several levels at once. Machine-level forecasts drive
per-host placement and vertical sizing; **aggregate** series are forecast and consumed directly:
cluster-level autoscalers and admission controllers act on cluster utilisation, group/rack/
failure-domain capacity and power planning act on group totals, and operator dashboards and
capacity reports display aggregate forecasts. Forecasting aggregates directly is therefore
standard operational practice, not a strawman: an aggregate series is smoother and often
easier to forecast than its parts, and the team that owns the cluster autoscaler is rarely the
team that owns per-host models.

When each level is forecast independently, the forecasts are generally **incoherent** — the
cluster forecast is not the sum of the machine forecasts — and reservations derived from them
conflict across levels. Reconciliation methods restore coherence, but the operational question
is not "does reconciliation fix an inconsistency we created". It is: **for a given level, metric
and lead, which forecasting route (independent, bottom-up, top-down, middle-out or a
projection-based reconciliation) gives the best provisioning decisions, and does accuracy rank
the routes the same way decisions do?**

Claims scope. All decision results come from a **provisioning simulation** on historical traces.
They are evidence about relative decision value under stated cost models, not deployment
claims. Results are conditional on two datasets (one small physical CI/CD cluster, one large
production trace with constructed aggregates) and are not claimed to generalise beyond them.

## 2. Research questions and the comparisons that answer them

**RQ-A (accuracy across leads).** How do independent and reconciled forecasts compare in
accuracy and coherence across leads (≈42 s to ≈30 min) at every hierarchy level, against
classical, tree-based, modern neural and zero-shot foundation baselines?

* A1. For each dataset × metric × level × lead: MASE/RMSSE of every base model under the
  independent route (base-model comparison; Phase 2).
* A2. For each base model: each reconciliation method versus independent, per level and lead
  (paired loss differentials, DM-HLN, Holm within the family *methods vs independent* per
  dataset × metric × lead).
* A3. Coherence residual of independent forecasts per level and lead (descriptive; reconciled
  forecasts are coherent by construction, checked numerically).
* A4. MCS (10 %) per dataset × metric × level × lead: over base models (Phase 2) and over all
  model × method combinations (Phase 3).

**RQ-B (decision value).** Do accuracy rankings agree with decision rankings? How do incoherent
vs coherent forecasts and margins (and static-profile baselines) change over-provisioning
cost, under-provisioning / SLA-violation rate and inter-level reservation conflicts?

* B1. Kendall τ between the accuracy ranking (MASE) and the decision-cost ranking of routes,
  per dataset × metric × level × lead × τ × cost ratio; summarised with bootstrap CIs.
* B2. Decision cost, SLA-violation rate and reservation conflict for every route (base model ×
  reconciliation method × margin policy) and the static baselines (§8). Paired comparisons
  (DM-HLN on per-origin cost differentials), Holm within family.
* B3. Dynamic (best forecast-driven route) vs static profiles — the project RQ3 comparison.

**RQ-C (decision-aware selection).** Can a validation-only selector choose one route per
dataset × metric × lead (applied to the whole hierarchy, §9) and match or beat the comparators
out of sample on both datasets?

* C1. Out-of-sample decision cost of the selector vs the comparators of §9 (accuracy-aware
  two-stage, always-independent + M-IND, always-BU, static p95/p99) and the ex-post oracle
  (reference only, not a competitor).
* C2. Regret relative to the oracle; share of cells where the selector picks the ex-post best.
* C3. Primary claim: selector cost ≤ cost of the accuracy-aware two-stage comparator, with
  non-inferiority margin = the practical-relevance threshold (5 %, §11), on **both** datasets.

## 3. Datasets, inclusion rules and hierarchies

* **D1 TimeTrack** — public OpenAirInterface CI/CD cluster telemetry (Kaggle
  `abdelghanimeliani/open-air-interface-cicd-timeseries-dataset`, version 1, Apache 2.0;
  Meliani et al., IEEE ICC 2025). 7 physical machines. Timestamps carry no zone; kept naive and
  labelled UTC; no time-of-day features are used for D1 (D-018).
* **D2 Alibaba Cluster Trace v2018** — `machine_meta` + `machine_usage` only.

Hierarchies (verification in `docs/reports/PHASE1_REPORT.md`):

* **D1**: three 2-level (machine → cluster, 7 + 1 nodes) hierarchies —
  **memory used** (bytes; cluster = *measured* `cluster UM`, identity exact),
  **disk used** (bytes; cluster = *measured* `cluster UD`, exact),
  **CPU busy cores** (bottom = `c_i·CU_i/100`, c = (36, 48, 36, 36, 20, 36, 24) from per-core
  column counts; cluster **constructed** = Σ c_i·CU_i/100, the quantity a cluster autoscaler
  computes; the dataset has no measured cluster CPU series). The paper labels measured and
  constructed aggregates explicitly (D-014). Network excluded.
* **D2**: machine → `failure_domain_1` → cluster: 205 machines, 14 domains, 1 cluster
  (220 nodes). **CPU** (busy cores, `cpu_num·cpu_util_percent/100`) is the **primary** D2
  metric; **memory** (`mem_size·mem_util_percent/100`, normalised units) is **secondary**, the
  contrast case of a flat, persistence-dominated metric (D-015). Period = post-outage window
  [161,440 s, 691,190 s] (6.13 d), 60-s grid (mean over interval); inclusion as in D-008.
  Aggregate value = NaN iff one of its own children is NaN (D-020).
* **Limitation:** D2 aggregates are constructed from the bottoms; D2 cannot test
  measurement-level incoherence.

Gap policy: no interpolation across gaps > 3× the median sampling interval (on the grid: a run
of ≥ 3 jointly unobserved grid points); segments separated by such gaps are independent.
Inputs may be forward-filled by at most 2 steps per series; scored targets are never filled.

## 4. Leads

Leads (steps): **D1 {1, 7, 14, 43}** (dt = 42.29 s: 42 s, 4.9 min, 9.9 min, 30.3 min);
**D2 {1, 5, 10, 30}** (dt = 60 s). Only these leads are scored, all on one common origin set.

## 5. Evaluation design

* Rolling-origin, expanding-window outer folds; blocks train | embargo | validation | embargo |
  test; test blocks consecutive, 1 day each, ending at the data end; validation 1 day.
  **D1: 8 folds** (D-016; fold-1 train span 15.99 d). **D2: 3 folds** (D-009; fold-1 train
  span 2.01 d). Embargo = 90 min (D1 128 steps, D2 90 steps) ≥ max lead.
* **Origin rule (D-021).** Origin and every target inside the origin's block; the context may
  extend into earlier data (earlier blocks, embargo periods: observed before the origin, so
  legitimately available at forecast time) but never past the origin; context and targets in
  one gap segment. **Common origin set:** one per dataset, shared by all metrics, models,
  seeds and leads; an origin is kept only if a **512-step** context fits (the longest context
  of any family) and every lead's target is observed for every series of every metric.
  Resulting val/test origins per block: D1 1,822–1,896; D2 1,395–1,410, except D2 fold-3 test
  = 770 (hour-181 joint gap, D-022).
* **Training/forecast protocol (all families).** Each model is fitted on the **outer-train block
  only**. The same fitted model forecasts **both** validation and test origins; no refit on
  train + validation. Validation forecasts are reused, by design, for (a) hyperparameter
  selection, (b) early stopping, (c) reconciliation covariances (Phase 3), (d) margin
  calibration (Phase 4) and (e) the selector (Phase 5). This reuse is a deliberate design
  choice: one validation day per fold serves every validation-based step; the test block is
  never used for any choice.
* **Training samples** of window-based models are all train-block origins whose feature
  window lies in one gap segment and whose target is observed for that series and inside the
  train block (they need not belong to the common origin set, which governs scoring only).
* **Nodes.** Every model forecasts **every node at every level** independently (bottom,
  middle, top): these are the base forecasts.

## 6. Base forecasters (Phase 2)

Multi-step strategy: Ridge and LightGBM **direct** (one model per lead); ETS and ARIMA
closed-form h-step from the filtered state; neural models multi-output with horizon = max lead;
Chronos-Bolt horizon = max lead. Only declared leads are scored.

Hyperparameter grids are tuned on **validation MAE averaged over leads and nodes**, separately
per dataset × metric × fold; the chosen configuration's validation and test forecasts are
retained. Lag-model features use `L` = 60 min of steps (D1 85, D2 60).

| Family | Specification |
|---|---|
| Persistence | ŷ_{t+h} = y_t |
| Seasonal naive | D2 CPU only (Phase 1 rule), period 1 day = 1440 steps: ŷ_{t+h} = y_{t+h−1440} |
| ETS | statsforecast `AutoETS`, additive error, no seasonality, trend ∈ {none, additive damped}: both fitted per node on train, choice by AICc (AutoETS rule). Parameters then **held fixed**; the state is filtered through validation and test and h-step forecasts are made at every origin; no refit per origin. |
| AutoARIMA | **Conditional on the runtime gate.** statsforecast `AutoARIMA` (non-seasonal, stepwise) per node on train; coefficients held fixed; h-step forecasts at every origin from the filtered (conditional-sum-of-squares) residuals. If infeasible: dropped, reason logged as a deviation (direct Ridge-AR covers linear AR). |
| Ridge (local) (v1.1: C3) | Target Δ_h = y_{t+h} − y_t; features: lags 1…L of y_t-relative values (y_{t−j} − y_t), y_t, rolling mean/std/min/max over ≈ 5/15/60 min, and for D2 CPU the lag-1-day value y_{t+h−1440} − y_t; standardised on train; α ∈ {1e-2, 1e-1, 1, 10, 100, 1000}. Training rows lacking the lag-1-day value are dropped. |
| LightGBM (local) | Same target and features; num_leaves ∈ {15, 31}, learning_rate 0.05, min_data_in_leaf 50, feature_fraction 0.9, n_estimators by early stopping on validation (max 2000, patience 100); `deterministic=True`, bagging off → declared deterministic (1 run). |
| LightGBM (global) | One model per dataset × metric × fold × lead over all nodes of all levels; targets and level-type features divided by each series' outer-train mean absolute level; categorical **level** feature; no series id. Same grid as local. |
| DLinear, PatchTST, iTransformer (v1.1: C4) | neuralforecast 3.4 model modules (library-default architecture sizes and learning rates), global across nodes, trained with the study's own window sampler: input_size ∈ {60 min, 4 h} of steps (D1 85/340, D2 60/240); horizon = max lead; per-window instance normalisation (standardise each input window by its own mean and std; outputs de-normalised), plus each model's own RevIN/use_norm; MAE loss on the normalised scale; Adam, batch 1024 windows (iTransformer: 32 multivariate windows); max_steps 2000, validation MAE checked every 100 steps, early stopping with patience 10 checks, best checkpoint kept; seeds {0, 1, 2}. iTransformer is multivariate: one model per dataset × metric with all nodes as channels. Any forced size reduction is logged. |
| Chronos-Bolt | Zero-shot `amazon/chronos-bolt-small` (primary); `chronos-bolt-base` only if the runtime gate allows; context 512 steps; median (q = 0.5) as point forecast; deterministic (1 run). |

Gaps: inputs forward-filled ≤ 2 steps; ETS/ARIMA filters restart (level = first value, trend 0,
ARMA residuals 0) at the start of every gap segment; neural training windows never cross a
gap (each segment is a separate training series).

## 7. Reconciliation (Phase 3) (v1.1: C8, C9)

Methods, applied to every metric and dataset and to every base model:

* independent; bottom-up;
* top-down with historical proportions (train-mean shares) and with forecast proportions;
* middle-out (D2 only, middle = fd1);
* OLS; WLS-struct; WLS-var; MinT-shrink (Schäfer–Strimmer); MinT-sample where the residual
  covariance is full rank;
* non-negative variants of OLS, WLS and MinT-shrink;
* **robust reconciliation** = MinT-shrink with the covariance estimated from validation residuals
  winsorised per series at the 1st/99th percentiles;
* **ERM reconciliation** (Ben Taieb & Koo 2019) as implemented in Nixtla hierarchicalforecast,
  fitted on validation.

All matrices use validation residuals of the same model, fold and lead (v1.1: cross-fitted on validation, C8).

## 8. Decision layer (Phase 4) (v1.2: E5–E14)

* Reservation R = point forecast + margin; margin = validation-residual quantile at the target
  under-provisioning rate τ ∈ {1 %, 5 %}, per node, route and lead.
* Cost c_over·max(R−y, 0) + c_under·max(y−R, 0), c_under/c_over ∈ {1, 5, 10, 20}. Also reported:
  SLA-violation rate (y > R) and reservation conflict |R_parent − Σ R_children| per parent.
* Margin policies: **M-IND** (each node its own margin; reservations may be incoherent even when
  point forecasts are coherent); **M-BU** (bottom reservations with own margins, every parent =
  Σ children reservations; coherent, conservative); **M-TD** (parent margin from its own
  residuals, allocated to children in proportion to their own margins; coherent).
* Static-profile baselines: fixed R per node = outer-train p95 and p99; coherent variants
  (children's static R, parent = Σ) and independent variants.
* Normalisation: cost per node divided by the cost of persistence + M-IND at the same τ and
  ratio, so that levels are comparable.

## 9. Selector (Phase 5) (v1.3: F2–F10)

* Granularity: **one route per dataset × metric × lead**, applied to the whole hierarchy
  (corrects v0.9, where selection per level would break coherence).
* Route = (base model, reconciliation method, margin policy); independent and M-IND are
  included, so the selector may choose an incoherent route.
* Objective: validation decision cost, normalised per node, averaged within each level, then
  averaged with equal weight across levels.
* Comparators: (i) **accuracy-aware two-stage** — base model with the lowest validation MASE,
  then MinT-shrink + M-BU; (ii) always-independent + M-IND with the accuracy-selected model;
  (iii) always-BU; (iv) static p95/p99 profiles; (v) ex-post test oracle (reference only).
* Output: a readable rule table. No learned meta-model in the primary analysis.

## 10. Metrics

MAE, RMSE; MASE and RMSSE scaled by the outer-train in-sample naive forecast at the same lead
(per series, fold; zero-scale nodes excluded, v1.1: C7); coherence residual |ŷ_parent − Σ ŷ_children| (absolute and relative to the
parent level); peak metrics at outer-train q90/q95 thresholds (high-load MAE, precision,
recall, F1, false alarms per day, signed bias); decision metrics of §8.

## 11. Statistics

Diebold–Mariano with Harvey–Leybourne–Newbold correction on per-origin loss differentials,
per lead (HAC lag = lead − 1); Model Confidence Set at 10 %; Holm correction within
pre-declared families (§2); moving-block bootstrap CIs for relative effects. **Block length:**
Politis–White automatic selection on validation loss differentials, floored at the maximum lead
in steps. **Practical relevance:** a relative effect is practically relevant only if it exceeds
**5 %** — common to both datasets and to accuracy and decision-cost comparisons (D-013); noise
is handled by the tests, the threshold expresses operational relevance only. Per-origin losses
are averaged over the nodes of a level before testing; test origins of all folds are pooled in
time order.

## 12. Seeds, robustness and sensitivity analyses (v1.1: C5)

Three seeds {0, 1, 2} for neural models; LightGBM (deterministic, no bagging), ETS, ARIMA,
Ridge, Chronos-Bolt (median, deterministic) are run once and declared deterministic.
Secondary (pre-registered) sensitivity analyses: (i) D2 hour-181 exclusion — origins whose
context or target window overlaps 180.6–181.8 h since trace start (D-017; near-vacuous,
23 fold-3 test origins, D-022); (ii) fold-wise results; (iii) seed-wise results.
Primary results include every origin of the common set.

## 13. Deviations policy

Any change after v1.0 is logged in `docs/design/DECISIONS.md` (date, what, why, effect) and
reported in the paper.

## 14. Non-overlap statement

This study does not reuse code, data processing, results or framing from (a) earlier
drift-aware profile-maintenance work by the authors, which concerns *when and how to maintain* application
profiles under drift, nor from (b) the "validation-gated consolidation" multi-metric
forecasting manuscript, which concerns consolidating forecasts across metrics. The present
study concerns *coherence across hierarchy levels* and the *decision value* of forecasting
routes; incremental retraining (project RQ2) is not addressed. An earlier manuscript on
hierarchical cloud telemetry forecasting exists, but none of its code or results are used;
its reported core counts are treated only as a hypothesis to be tested on the data.

## 15. TBD-P1 resolution log (all resolved in v1.0)

| Item | Section | Value | Justification |
|---|---|---|---|
| D1 hierarchies | §3 | mem, disk (measured cluster, exact); CPU (constructed); no network | identities verified to 0 B; no cluster CPU / network series; D-014 |
| D2 hierarchy | §3 | 205 machines / 14 fd1 domains / 1 cluster; 60 s grid; post-outage window; CPU primary, mem secondary | D-008, D-015 |
| Lead steps | §4 | D1 {1,7,14,43}; D2 {1,5,10,30} | round(target / dt) |
| Folds / blocks / context | §5 | D1 8 folds; D2 3 folds; 1-d test/val; 90-min embargo; 512-step origin context | D-009, D-016, D-021, D-022 |
| Seasonal naive included | §6 | D2 CPU only | ACF(1 d) ≥ 0.3 and snaive ≤ persistence at 30 min only there |
| Bootstrap block length | §11 | Politis–White on validation loss differentials, ≥ max lead | rule fixed now; value computed from fitted models |
| Practical-relevance threshold | §11 | 5 % relative, both datasets, accuracy and decision cost | D-013 |
| Time zone D1 | §3 | naive, labelled UTC; irrelevant (no time-of-day features) | D-018 |
