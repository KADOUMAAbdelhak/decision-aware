# Pre-registration — Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry

| | |
|---|---|
| Version | **0.9 (draft)** — not frozen. Frozen as v1.0 (git tag `prereg-v1.0`) only after the author's review. |
| Author | Abdelhak Kadouma, University of Vaasa |
| Drafted | 2026-12-03, before any data-derived quantity was computed |
| Status markers | `TBD-P1` = value fixed during Phase 1 from data inspection, with justification (§15 log). |

Thesis alignment: RQ1/WP1 (forecasting runtime resource parameters), WP2 (consistency of
predictive profile fields across levels), RQ3/WP5 (operational value of dynamic versus static
profiles, *in simulation*). Thesis RQ2 (incremental retraining) is out of scope.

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
  independent route (base-model comparison).
* A2. For each base model: each reconciliation route versus independent, per level and lead
  (paired loss differentials, DM-HLN, Holm within the family *routes vs independent* per
  dataset × metric × lead).
* A3. Coherence residual of independent forecasts per level and lead (descriptive; reconciled
  routes are coherent by construction, checked numerically).
* A4. MCS (10%) over all model × route combinations per dataset × metric × level × lead.

**RQ-B (decision value).** Do accuracy rankings agree with decision rankings? How do incoherent
vs coherent forecasts (and a static-profile baseline) change over-provisioning cost,
under-provisioning / SLA-violation rate and inter-level reservation conflicts?

* B1. Kendall τ between the accuracy ranking (MASE) and the decision-cost ranking of routes,
  per dataset × metric × level × lead × cost ratio; summarised with bootstrap CIs.
* B2. Decision cost, SLA-violation rate and reservation conflict for: independent margins on
  independent forecasts; coherent margins on reconciled forecasts; static p95/p99 baseline.
  Paired comparisons (DM-HLN on per-origin cost differentials), Holm within family.
* B3. Dynamic (best forecast-driven) vs static baseline — the thesis RQ3 comparison.

**RQ-C (decision-aware selection).** Can a validation-only selector choose the route per
dataset × metric × level × lead and match or beat the best fixed policy out of sample, on two
datasets?

* C1. Out-of-sample decision cost of the selector vs always-independent, always-BU,
  always-MinT(shrink), static baseline, and ex-post oracle (upper bound, not a competitor).
* C2. Regret relative to the oracle; share of cells where the selector picks the ex-post best.
* C3. Primary claim: selector cost ≤ best fixed policy cost (non-inferiority margin = the
  practical-relevance threshold of §11) on **both** datasets.

## 3. Datasets, inclusion rules and hierarchies

* **D1 TimeTrack** — public OpenAirInterface CI/CD cluster telemetry (Kaggle
  `abdelghanimeliani/open-air-interface-cicd-timeseries-dataset`; Meliani et al., IEEE ICC 2025).
  7 physical machines + independently measured cluster series.
* **D2 Alibaba Cluster Trace v2018** — `machine_usage` + `machine_meta` only.

Hierarchies (details and verification in `docs/reports/PHASE1_REPORT.md`):

* D1: `TBD-P1` — candidate 2-level (machine → cluster) hierarchies for memory used (bytes),
  disk used (bytes), CPU as core-weighted busy cores (bottom = `c_i·u_i`). Network included
  only if an aggregation identity is exact to tolerance. Core counts `c_i` derived from data.
* D2: `TBD-P1` — machine → failure domain → cluster. CPU bottom = `cores·util%`; memory bottom
  = `mem_size·util%`. Inclusion rule (fixed now): machine status stable over the selected
  period; ≥ 99% timestamp coverage on the common grid; no gap > 3× median interval inside the
  selected period; whole failure domains selected with a fixed seed until 200–500 machines.
  Selection never uses forecastability.
* **Limitation (fixed now):** D2 aggregates are constructed from the bottoms; there is no
  independently measured cluster series, so D2 cannot test measurement-level incoherence.

Gap policy (fixed now): no interpolation across gaps > 3× the median sampling interval;
segments separated by such gaps are independent. Short gaps (≤ 3× median) may be filled by
forward-fill of at most 2 steps **for model inputs only**; scored targets are never filled.
An origin is scored only if its full context window and every lead's target are observed in
one segment.

## 4. Leads

Wall-clock targets {1 native step, ≈5 min, ≈10 min, ≈30 min}, converted to steps per dataset
by rounding to the nearest step count: `TBD-P1`. All leads are scored on **common origin
sets** — an origin is kept only if every lead's target exists.

## 5. Evaluation design

* Rolling-origin, expanding-window outer folds. Within each outer-train span, the last block is
  inner validation (hyperparameters, reconciliation covariance, margin calibration, selector).
* Embargo gap ≥ context length + max lead between train/validation and validation/test.
* Windows never cross outages, gaps (> 3× median) or fold boundaries.
* Number of folds, block lengths, context length: `TBD-P1`. Rule: ≥ 4 outer folds per dataset
  where the data allow; each test block ≥ 1 day.

## 6. Model families (Phase 2; listed, not implemented)

Persistence; seasonal naive (only if daily seasonality is confirmed in Phase 1); EWMA / AutoETS;
AutoARIMA; Ridge and LightGBM per series on differenced targets with lag features; a global
LightGBM across all series of a dataset; DLinear; PatchTST; iTransformer; one zero-shot
foundation model (primary Chronos-Bolt; TimesFM if Chronos is infeasible on the M3).
Hyperparameters from small pre-declared grids, chosen on inner validation only.

## 7. Forecasting routes / reconciliation (Phase 3)

Independent; bottom-up; top-down (historical proportions; forecast proportions); middle-out
(3-level hierarchies only); OLS; WLS (structural; variance scaling); MinT-shrink; MinT-sample
where the residual covariance is estimable (n_val > n_series and well conditioned); non-negative
variants; one robust reconciliation method chosen in Phase 3 from recent literature (choice
logged before any test-set result is computed). The same set is applied to every metric.
Reconciliation matrices use validation residuals only.

## 8. Decision layer (Phase 4)

* Reservation `R = ŷ + m`, with margin `m` the validation-residual quantile that achieves a
  target under-provisioning rate ∈ {1%, 5%}.
* Cost `c_over·max(R−y,0) + c_under·max(y−R,0)` with `c_under/c_over ∈ {1, 5, 10, 20}`.
* SLA-violation rate = share of origins with `y > R`.
* Reservation conflict per internal node: `|R_parent − Σ R_children|`.
* Margin policies: (i) per-series independent margins; (ii) coherent margins — bottom margins
  aggregated by `S`, or reservations reconciled.
* Static-profile baseline: fixed reservation per series = outer-train p95 (also p99).

## 9. Selector (Phase 5)

For each dataset × metric × level × lead, choose the route with the lowest validation decision
cost. Evaluate out of sample against always-independent, always-BU, always-MinT(shrink), static
baseline, and ex-post oracle. The selector is a readable rule table; no learned meta-model in
the primary analysis.

## 10. Metrics

MAE, RMSE; MASE and RMSSE scaled by the outer-train in-sample naive forecast at the same lead;
coherence residual `‖ŷ_agg − S_agg ŷ_bottom‖`; peak/high-load metrics on targets above
outer-train q90/q95 thresholds; decision metrics of §8.

## 11. Statistics

Diebold–Mariano with Harvey–Leybourne–Newbold correction on loss differentials per lead (HAC
lag = lead − 1); Model Confidence Set at 10%; Holm correction within pre-declared families
(§2); moving-block bootstrap CIs for relative effects (block length `TBD-P1`, from the ACF
of loss differentials). No custom classification labels. **Practical relevance:** a relative
effect is "practically relevant" only if it exceeds `TBD-P1` (set from the naive error scale
in Phase 1 diagnostics).

## 12. Seeds and robustness

Three seeds for stochastic models (neural, LightGBM with bagging, foundation sampling);
deterministic models reported once and declared deterministic.

## 13. Deviations policy

Any change after v1.0 is logged in `docs/design/DECISIONS.md` (date, what, why, effect) and
reported in the paper.

## 14. Non-overlap statement

This study does not reuse code, data processing, results or framing from (a) the DynAPM
drift-aware profile-maintenance work, which concerns *when and how to maintain* application
profiles under drift, nor from (b) the "validation-gated consolidation" multi-metric
forecasting manuscript, which concerns consolidating forecasts across metrics. The present
study concerns *coherence across hierarchy levels* and the *decision value* of forecasting
routes; incremental retraining (thesis RQ2) is not addressed. An earlier manuscript on
hierarchical cloud telemetry forecasting exists, but none of its code or results are used;
its reported core counts are treated only as a hypothesis to be tested on the data.

## 15. TBD-P1 resolution log

Filled during Phase 1 (each with a one-line justification); see `docs/reports/PHASE1_REPORT.md`.

| Item | Section | Value | Justification |
|---|---|---|---|
| D1 hierarchies | §3 | TBD-P1 | |
| D2 hierarchy | §3 | TBD-P1 | |
| Lead steps | §4 | TBD-P1 | |
| Folds / blocks / context | §5 | TBD-P1 | |
| Seasonal naive included | §6 | TBD-P1 | |
| Bootstrap block length | §11 | TBD-P1 | |
| Practical-relevance threshold | §11 | TBD-P1 | |
