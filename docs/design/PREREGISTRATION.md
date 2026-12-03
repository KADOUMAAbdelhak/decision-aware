# Pre-registration — Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry

| | |
|---|---|
| Version | **1.0 (frozen)** — git tag `prereg-v1.0`. Every later change is a logged deviation (§13). |
| Author | Abdelhak Kadouma, University of Vaasa |
| Drafted | 2026-12-03 (v0.9 before any data-derived quantity; v1.0 after the Phase 1 review, **before any forecasting model was fitted**) |
| History | v0.9: draft with Phase 1 proposals (TBD-P1). v1.0: Phase 1 review decisions D-013…D-019, split amendment D-021/D-022, full protocol for Phases 2–5. |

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
* B3. Dynamic (best forecast-driven route) vs static profiles — the thesis RQ3 comparison.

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
| Ridge (local) | Target Δ_h = y_{t+h} − y_t; features: lags 1…L of y_t-relative values (y_{t−j} − y_t), y_t, rolling mean/std/min/max over ≈ 5/15/60 min, and for D2 CPU the lag-1-day value y_{t+h−1440} − y_t; standardised on train; α ∈ {1e-2, 1e-1, 1, 10, 100, 1000}. Training rows lacking the lag-1-day value are dropped. |
| LightGBM (local) | Same target and features; num_leaves ∈ {15, 31}, learning_rate 0.05, min_data_in_leaf 50, feature_fraction 0.9, n_estimators by early stopping on validation (max 2000, patience 100); `deterministic=True`, bagging off → declared deterministic (1 run). |
| LightGBM (global) | One model per dataset × metric × fold × lead over all nodes of all levels; targets and level-type features divided by each series' outer-train mean absolute level; categorical **level** feature; no series id. Same grid as local. |
| DLinear, PatchTST, iTransformer | neuralforecast 3.4 model modules (library-default architecture sizes and learning rates), global across nodes, trained with the study's own window sampler: input_size ∈ {60 min, 4 h} of steps (D1 85/340, D2 60/240); horizon = max lead; per-window instance normalisation (standardise each input window by its own mean and std; outputs de-normalised), plus each model's own RevIN/use_norm; MAE loss on the normalised scale; Adam, batch 1024 windows (iTransformer: 32 multivariate windows); max_steps 2000, validation MAE checked every 100 steps, early stopping with patience 10 checks, best checkpoint kept; seeds {0, 1, 2}. iTransformer is multivariate: one model per dataset × metric with all nodes as channels. Any forced size reduction is logged. |
| Chronos-Bolt | Zero-shot `amazon/chronos-bolt-small` (primary); `chronos-bolt-base` only if the runtime gate allows; context 512 steps; median (q = 0.5) as point forecast; deterministic (1 run). |

Gaps: inputs forward-filled ≤ 2 steps; ETS/ARIMA filters restart (level = first value, trend 0,
ARMA residuals 0) at the start of every gap segment; neural training windows never cross a
gap (each segment is a separate training series).

## 7. Reconciliation (Phase 3)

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

All matrices use validation residuals of the same model, fold and lead.

## 8. Decision layer (Phase 4)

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

## 9. Selector (Phase 5)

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
(per series, fold); coherence residual |ŷ_parent − Σ ŷ_children| (absolute and relative to the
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

## 12. Seeds, robustness and sensitivity analyses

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

This study does not reuse code, data processing, results or framing from (a) the DynAPM
drift-aware profile-maintenance work, which concerns *when and how to maintain* application
profiles under drift, nor from (b) the "validation-gated consolidation" multi-metric
forecasting manuscript, which concerns consolidating forecasts across metrics. The present
study concerns *coherence across hierarchy levels* and the *decision value* of forecasting
routes; incremental retraining (thesis RQ2) is not addressed. An earlier manuscript on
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
