# Pre-registration — Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry

| | |
|---|---|
| Version | **0.9 (draft)** — not frozen. Frozen as v1.0 (git tag `prereg-v1.0`) only after the author's review. |
| Author | Abdelhak Kadouma, University of Vaasa |
| Drafted | 2026-12-03, before any data-derived quantity was computed |
| Status markers | `TBD-P1` = value fixed during Phase 1 from data inspection, with justification (§15 log). All TBD-P1 items now carry **proposed** values (Phase 1, 2026-12-03) pending the author's review. |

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

* D1 (proposed, P1): three 2-level (machine → cluster, 7 + 1 nodes) hierarchies —
  **memory used** (bytes; cluster = measured `cluster UM`, identity exact: 0 B error on all
  41,362 timestamps), **disk used** (bytes; cluster = measured `cluster UD`, exact),
  **CPU busy cores** (bottom = `c_i·CU_i/100`, c = (36, 48, 36, 36, 20, 36, 24) from per-core
  column counts; cluster **constructed**, because the dataset has no cluster CPU series).
  Network excluded (bond0 ≠ Σ member interfaces within 1e-6; no cluster network series).
* D2 (proposed, P1): machine → `failure_domain_1` → cluster: 205 machines, 14 domains,
  1 cluster. CPU bottom = `cpu_num·cpu_util_percent/100` (busy cores; cpu_num = 96 for every
  machine); memory bottom = `mem_size·mem_util_percent/100` (normalised units; mem_size = 100
  for every machine). Inclusion rule (pre-declared, amended by D-008 after the audit showed
  every machine has gaps > 30 s at the native 10 s grid): period = post-outage window
  [161,440 s, 691,190 s] (6.13 d); grid 60 s (mean over interval); status stable `USING`;
  stable domain; ≥ 99% coverage of 60-s bins; no run of ≥ 3 empty bins; whole fd1 domains
  with ≥ 5 eligible machines added in seeded random order (seed 20261203) until ≥ 200
  machines. Selection never uses forecastability.
* **Limitation (fixed now):** D2 aggregates are constructed from the bottoms; there is no
  independently measured cluster series, so D2 cannot test measurement-level incoherence.

Gap policy (fixed now): no interpolation across gaps > 3× the median sampling interval;
segments separated by such gaps are independent. Short gaps (≤ 3× median) may be filled by
forward-fill of at most 2 steps **for model inputs only**; scored targets are never filled.
An origin is scored only if its full context window and every lead's target are observed in
one segment.

## 4. Leads

Wall-clock targets {1 native step, ≈5 min, ≈10 min, ≈30 min}, converted to steps per dataset
by rounding to the nearest step count (proposed, P1): **D1** dt = 42.29 s → {1, 7, 14, 43}
steps (42 s, 4.9 min, 9.9 min, 30.3 min); **D2** dt = 60 s (grid, D-008) → {1, 5, 10, 30} steps
(1, 5, 10, 30 min). All leads are scored on **common origin
sets** — an origin is kept only if every lead's target exists.

## 5. Evaluation design

* Rolling-origin, expanding-window outer folds. Within each outer-train span, the last block is
  inner validation (hyperparameters, reconciliation covariance, margin calibration, selector).
* Embargo gap ≥ context length + max lead between train/validation and validation/test.
* Windows never cross outages, gaps (> 3× median) or fold boundaries.
* Proposed (P1): context 60 min (D1 85 steps, D2 60 steps); embargo = context + max lead
  (D1 128 steps ≈ 90 min, D2 90 steps = 90 min); test block 1 day; validation block 1 day.
  **D1: 4 folds** (fold-1 train 20.0 d, test origins 1,738–1,799 per fold). **D2: 3 folds**
  (data allow only 3 with ≥ 2 d of fold-1 training; D-009), test origins 1,163–1,351 per fold.
  Origins require the full window inside one block and one gap segment and every lead's
  target observed for all series of all metrics of the dataset (D-004).

## 6. Model families (Phase 2; listed, not implemented)

Persistence; seasonal naive (only if daily seasonality is confirmed in Phase 1 — proposed
rule: median ACF at the 1-day lag ≥ 0.3 **and** daily seasonal naive ≤ persistence MAE at the
≈30-min lead for the median series, per dataset × metric; result: **D2 CPU only**); EWMA / AutoETS;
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
(§2); moving-block bootstrap CIs for relative effects (block length: Politis–White automatic
selection on validation loss differentials, floored at the maximum lead in steps — value fixed
in Phase 3 before any test-set result, because loss differentials need fitted models). No custom classification labels. **Practical relevance:** a relative
effect is "practically relevant" only if it exceeds **5 %** relative change in the metric
(proposed, P1). Context: between-day CV of daily persistence MAE is 3–7 % on D2 (2 days only)
and 20–44 % on D1; because paired method differences share day-level difficulty, the paired
noise is smaller than these level CVs, so a common 5 % threshold is proposed for both
datasets (open question for the author).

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
| D1 hierarchies | §3 | mem, disk (measured cluster, exact); CPU (constructed); no network | identities verified to 0 B; no cluster CPU / network series |
| D2 hierarchy | §3 | 205 machines / 14 fd1 domains / 1 cluster; 60 s grid; post-outage window | D-008: native-grid rule selected 0 machines |
| Lead steps | §4 | D1 {1,7,14,43}; D2 {1,5,10,30} | round(target / dt) |
| Folds / blocks / context | §5 | D1 4 folds; D2 3 folds; 1-d test/val; 60-min context; 90-min embargo | D-009: D2 has 6.13 usable days |
| Seasonal naive included | §6 | D2 CPU only | ACF(1 d) ≥ 0.3 and snaive ≤ persistence at 30 min only there |
| Bootstrap block length | §11 | Politis–White on validation loss differentials, ≥ max lead | needs fitted models (Phase 3) |
| Practical-relevance threshold | §11 | 5 % relative | naive error scale; open question |
