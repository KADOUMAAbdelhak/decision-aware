# Phase 4 — gate report (C5)

Phase 4 adds the decision layer: reservations R = ŷ + m built from every Phase 3 route under three margin policies (M-IND, M-BU, M-TD) and four static profiles. Each route is scored by over-provisioning and violation cost over 12 cost scenarios. The phase has three parts:

- **A:** answers to the Phase 3 questions and pre-registration amendment v1.2.
- **B:** the decision layer and its verification.
- **C:** the full run, statistics, robustness and analyses.

The selector (Phase 5) is out of scope and was not started.

All tables cited as **T*n*** are in [`PHASE4_TABLES.md`](PHASE4_TABLES.md), which `da decision tables` generates from the evaluation outputs.

**Conventions**
- D1 = TimeTrack, D2 = Alibaba 2018.
- **Primary scenario:** SLA τ = 5 % (margin at the 95 % residual quantile), under-provisioning penalty r = 10.
- **Normalised cost:** a route's cost (over + r·under) divided by the reactive reference (persistence + independent forecasts + M-IND) for the same scenario, lead, split and node. It is averaged over the valid nodes of a level, so below 1 means cheaper than reactive.
- *rel* is a route's relative change in normalised cost against its comparator. It is negative when the route is cheaper.
- "Practically relevant" means significant after Holm correction **and** |rel| > 5 % (D-013).
- Test split unless stated.

---

## 1. Amendment v1.2 — changelog, tag and commit

- Tag `prereg-v1.2` → commit `f6a18a4` (2026-12-06), pushed before any decision-layer quantity was computed (D-034).
- The changelog E1–E14 is in [`PREREGISTRATION.md`](../design/PREREGISTRATION.md).

**Phase 3 answers**

| | Question | Answer |
|---|---|---|
| E1 | ERM | Kept as pre-registered. |
| E2 | D1 CPU cluster gain | Tested as an **exploratory** correlation between incoherence and gain. Not framed as a property of a constructed hierarchy. |
| E3 | Routes | All Phase 3 routes kept. |
| E4 | Reduced PatchTST | Recorded as a limitation with a conservative bias. |

**Decision layer, frozen before computation (E5–E14)**
- **Margin rules:**
  - SLA rule (primary): margin = residual quantile at 1 − τ.
  - Cost-matched newsvendor rule (secondary): margin = residual quantile at r/(1 + r).
- **Policies:**
  - M-IND: R = ŷ + m at every node.
  - M-BU and M-TD: built from the bottoms, R = S·R_bottom. This was an author decision.
  - M-TD allocates a parent's margin to its children.
- **Calibration:**
  - Test margins use validation cross-fitted residuals.
  - Each validation half uses the other half's residuals.
- **Static baselines:** p95 and p99 profiles from the outer-train period, each in an independent and a coherent variant.
- **Scenarios:** 12 (SLA τ ∈ {1 %, 5 %} × r ∈ {1, 5, 10, 20}, plus 4 cost-matched), with the ≥ 75 % direction rule.
- **Statistics:**
  - Holm families F-DEC1 (policy), F-DEC2 (dynamic vs static) and F-DEC3 (point reconciliation).
  - MCS at 10 %.
  - Accuracy–decision agreement.

**Deviation after tagging: D-036, M-TD allocation (§7)**
- The registered E6 rule was replaced by a positive-part rule (author decision 2026-12-06), and the whole decision layer was rerun.
- The registered-rule results are kept and reported as a sensitivity analysis (T20).

## 2. Verification and runtime

### Tests (B2)
- `tests/unit/test_decision.py` has 24 tests. They cover:
  - coherence of M-BU and M-TD;
  - M-IND exactness;
  - the M-TD top margin, sums, positive-part allocation and fallback, including a hand-computed 3-level case;
  - the registered rule's unboundedness on a mixed-sign example;
  - violation rates within binomial 99 % bounds at all 6 margin levels;
  - leakage checks for test, validation halves and static profiles;
  - hand-computed cost and normalisation, including zero-scale exclusion;
  - reference = 1;
  - the scenario grid and pooling;
  - store consistency against `load_reconciled`.
- Route forecasts are rebuilt from the Phase 3 store and checked equal to `load_reconciled`. In-half forecasts of the non-negative methods are refitted on each half and checked to reproduce the stored projection.

### Completeness and coherence (C1, T19)

| | Result |
|---|---|
| Partitions | **781 / 781** present (751 base-model partitions + 30 static) |
| Code version | All from commit `b0f4609` (`DECISION_VERSION` 1.1) |
| Dirty runs | 0 |
| Max coherent-reservation incoherence (M-BU, M-TD, coherent static) | **1.07e-12**, relative to max(1, \|R_parent\|) |

### Runtime and storage: projected vs actual

| Step | Projected (B3) | Actual |
|---|---|---|
| Decision layer, full run (C1) | 5.01 h, 16.2 GB | **1 h 29 min** wall (1.31 h summed over partitions), **15 GB** |
| First full run under the registered M-TD rule (superseded, kept) | — | 1 h 38 min, 15 GB |
| Evaluation (`da decision eval`: level tables, DM-HLN, MCS, agreement CIs, analyses) | — | 1 h 38 min |

- The B3 projection was conservative by about 3.4×.
- The benchmark measured each dataset × model on a single fold and applied D2 CPU rates to D2 memory.

## 3. Results, primary scenario

### Figures
- [`phase4_cost_{dataset}_{metric}.png`](figures/) (5 figures): normalised test cost against lead for the reactive route, the best dynamic route per policy (chosen on validation) and the static profiles.
- [`phase4_pareto.png`](figures/phase4_pareto.png): over-provisioning (% of level) against violation rate for every route, with the static profiles shown in black.
- [`phase4_incoherence_gain.png`](figures/phase4_incoherence_gain.png): the exploratory E2 scatter.
- The figures were redrawn at the report commit from the stored route table, after a tick-label fix to the Pareto plot. The data are unchanged, and the five cost figures are byte-identical to the evaluation run's.

### 3.1 Margin policy vs point reconciliation (C4.1; T2, T3, T4)

**At parent levels, the margin policy moves cost far more than reconciling the point forecast does.**
- The median |rel| of the policy contrast exceeds that of the reconciliation contrast in **22 of 28** parent-level × lead cells (T4).
- Typical sizes:

  | Dataset | Policy contrast | Reconciliation contrast |
  |---|---|---|
  | D2 | 2.6–16 % | 0.3–1.3 % |
  | D1 | 0.05–4.4 % | 0.3–4.2 % |

- All six exceptions are D1 cluster cells where the policy effect is ≤ 1 %:
  - D1 CPU, leads 7, 14 and 43;
  - D1 disk, lead 1;
  - D1 memory, leads 1 and 7.

**Point reconciliation barely moves decision cost (F-DEC3, margins held at M-IND).**
- Across 984 comparisons: 18.3 % significantly better, 21.4 % significantly worse, 1.9 % practically better; median rel 0.0 %.

### 3.2 Reservation conflict (C4.2; T5)

- Under M-IND, the reservations of incoherent routes leave parents and children disagreeing. Median |R_parent − Σ R_children| / |R_parent|:

  | Where | Conflict |
  |---|---|
  | D2 CPU, domain level | ≈ 6.3 % |
  | D1 CPU, cluster level | ≈ 9–12 % |
  | Elsewhere | < 2 % |

- The conflict is not caused by incoherent point forecasts. Reconciled point forecasts (BU, MinT-shrink, WLS, OLS) carry almost the same conflict as independent ones. The source is that each node gets its own margin.
- `td_hist` and ERM add the most conflict.

### 3.3 Risk pooling: M-BU vs M-TD (C4.3; T6, T2, T13)

**M-BU over-provisions parents.** It adds the children's quantile margins, which ignores pooling.
- At D2 parents, M-BU violates 1.5–3.3 % of the time against the 5 % target.
- F-DEC1 against M-IND:
  - significantly worse in **51.9 %** of 6,867 cells and significantly better in 1.9 %;
  - median rel +2.8 % over all levels;
  - **+12 % to +26 %** at D2 cluster and domain (T2, T12).

**M-TD is cheaper than M-BU at parents but under-provisions machines.**
- M-TD costs 10–22 % less than M-BU at D2 parents and 0.1–16 % less at D1 cluster (T6).
- Its violation rates run above target:

  | Level | M-TD violation rate (target 5 %) |
  |---|---|
  | D2 parents | 5.5–8 % |
  | D2 machines | **10–16 %** |
  | D1 machines | 5.5–8.3 % |

- At the top node M-TD keeps the node's own margin, so for **coherent** routes it equals M-IND there by construction. *(Corrected 2026-12-07, PHASE4_CHECK2 / D-040: for the incoherent `independent` route the M-TD top reservation is Σ ŷ_bottom + m_top while M-IND's is ŷ_top + m_top, so the two differ at the top. Its margin m_top is calibrated on residuals of ŷ_top, not of Σ ŷ_bottom; see [`PHASE4_CHECK2.md`](PHASE4_CHECK2.md).)*

**Against M-IND, M-TD is mixed.** F-DEC1:

| Result | Share of cells |
|---|---|
| Significantly better | 24.5 % |
| Practically better | 4.4 % |
| Significantly worse | 8.6 % |

- Median rel 0.0 %.
- The gains sit at D2 domains and at D2 CPU, D1 CPU and D1 memory machines. In those places M-TD is cheaper in 65–94 % of fold cells (T13).
- At D1 disk and D2 memory machines M-TD is slightly costlier (median +0.8 % and +0.7 %).

**Pooling gap.** The M-BU − M-TD reservation gap at parents is 8–10 % of level for D2 CPU, −4 % to +17 % across leads for D1 CPU, and ≤ 2 % for D2 memory, D1 disk and D1 memory (T6).

### 3.4 Dynamic vs static (C4.4; T1, T1b, T7, T7b, F-DEC2)

**Static profiles are far costlier than any dynamic policy.**
- Normalised cost of the static profiles (T1):

  | Data | Normalised cost |
  |---|---|
  | D2, D1 CPU and D1 memory | 1.3–4.7 |
  | D1 disk cluster | 11–26 |
  | D1 disk machines | 95–124 |

- Disk usage drifts, so a train-period percentile under-provisions badly: about 21–23 % violations at every lead (T7).

**F-DEC2: each base model's best-validation-MASE route with M-TD or M-BU against the four static profiles (1,968 comparisons per policy).**

| Policy | Significantly better | Practically better | Significantly worse | Median rel |
|---|---|---|---|---|
| M-TD | 96.2 % | 95.8 % | 0.2 % | −58 % |
| M-BU | 93.8 % | 93.8 % | 0.9 % | −54 % |

- The few significantly worse cells are all D2 (21 cells: 6 CPU machine, 15 memory cluster/domain), almost all against `static_p95_ind`. The D2 memory cluster level is the one place where a static profile enters the MCS (§4).

**Best dynamic route by policy (chosen on validation, T1b):**

| Data | Normalised cost |
|---|---|
| D2 | 0.88–0.94 |
| D1 CPU and memory | 0.79–0.88 |
| D1 disk | 0.89–1.0 |

- These ranges are for M-IND and M-TD.

- M-IND and M-TD are within ≈ 1–2 % of each other.
- M-BU is costlier at parents.

### 3.5 Calibration under shift (C4.5; T8, T8b)

- Validation-calibrated margins mostly hit their targets on test. With M-IND, the median violation rate is:
  - 4.9–7.3 % against 5 % (most cells 5–6.6 %);
  - 1.0–2.1 % against 1 %;
  - 48–50 % against 50 %.
- Tails are wide: the 90th percentile over routes reaches 14.8 % against the 5 % target and 8.9 % against the 1 % target. At D1 memory machines it is 11–12 % against 5 %.
- D1 fold 5 is a shift day, at 6.6–11.7 % against 5 % (T8b).
- Shift degrades calibration, not just accuracy, and in this data the error points towards under-provisioning.

### 3.6 Incoherence vs reconciliation gain — EXPLORATORY (C4.6, E2; T9)

This analysis is in no Holm family.

- Spearman ρ between the validation incoherence of the independent forecasts and the Phase 3 test rel at parent levels:

  | Scope | Method | ρ | p |
  |---|---|---|---|
  | All 288 cells | BU | −0.26 | 6e-6 |
  | All 288 cells | MinT-shrink | −0.27 | 4e-6 |
  | D1 only | BU | −0.40 | — |
  | D1 only | MinT-shrink | −0.49 | — |
  | D2 only | both | not significant | — |

- ρ < 0 means more validation incoherence goes with a larger test gain from reconciliation.
- This is consistent with the E2 candidate explanation for the D1 CPU cluster gain. It is a correlation across base models and leads, not a test of mechanism.

### 3.7 Accuracy–decision agreement (C4.7; T10, T10b)

**Where rankings agree.** Kendall τ-b between the MASE ranking and the decision-cost ranking of model × method routes:
- **0.6–0.8** on D2 and at D1 machines;
- the bootstrap 95 % CIs exclude 0 in 75–100 % of lead × policy cells.

**Where they don't.** At D1 cluster level agreement is about zero:

| Metric | τ |
|---|---|
| CPU | −0.03 |
| Disk | 0.17 |
| Memory | 0.02 |

- The CIs cover 0 in half or more of the cells.

**Best route.** The best-MASE route is **not** the best-cost route in 75–100 % of lead cells (primary scenario) and 73–100 % over all scenarios. Choosing a route by accuracy is not the same as choosing it by decision cost.

### 3.8 MCS membership (T11, T11b)

- The 10 % MCS over all routes and the static profiles keeps 1–225 of about 420–470 routes per level × lead.
- Static profiles enter in **2 of 48** cells (D2 memory cluster, leads 10 and 30).
- M-BU never enters at D2 parent levels.
- M-TD and M-IND make up the rest. At D2 domain and machine levels M-TD has the larger share (T11b).
- On D1 CPU and memory only 1–2 base models enter, mostly local LightGBM. D1 disk admits up to 10.

### 3.9 Unclipped reservations (T17)

- Reservations are not clipped, as pre-registered. Negative reservations are ≤ 2.8 % of reservations at any level (static profiles: 0).
- Share of reservations above physical capacity (where capacity is documented):
  - median ≈ 0–0.2 %;
  - the maximum over routes reaches 100 % at D2 memory cluster (routes whose memory reservation exceeds the 100-unit-per-machine normalisation) and 39 % at D2 CPU machines.
- D1 memory and disk have no documented capacity and are not reported.

### 3.10 Ridge vs persistence (C4.8)

This item comes from the Phase 3 programme (v1.1 C1) and is reported in `PHASE3_REPORT.md` §5.8. It has no decision-layer counterpart. Ridge routes are among the D2 CPU MCS members (T11).

## 4. DM-HLN per Holm family and MCS (primary scenario)

| Family | Comparator | Comparisons | Sig. better | Practically better | Sig. worse | Median rel |
|---|---|---|---|---|---|---|
| F-DEC1 | M-BU vs M-IND | 6,867 | 1.9 % | 0.1 % | 51.9 % | +2.8 % |
| F-DEC1 | M-TD vs M-IND | 6,867 | 24.5 % | 4.4 % | 8.6 % | 0.0 % |
| F-DEC2 | M-TD vs static (4 profiles) | 1,968 | 96.2 % | 95.8 % | 0.2 % | −58.3 % |
| F-DEC2 | M-BU vs static (4 profiles) | 1,968 | 93.8 % | 93.8 % | 0.9 % | −53.8 % |
| F-DEC3 | BU / MinT-shrink vs independent (M-IND) | 984 | 18.3 % | 1.9 % | 21.4 % | 0.0 % |

- Holm correction runs within base model. Block-bootstrap CIs use moving blocks, floored at the maximum lead (T18).
- Per-level breakdowns are in T2, T3 and T7b; MCS membership is in T11 and T11b.
- MCS is run on distinct cost series only (D-035): twins share inclusion and p-value.

## 5. Robustness (C3)

### ≥ 75 % rule over the 12 scenarios (T12)

Each headline contrast is the median over routes × leads per dataset × metric × level.

| Claim | Holds (≥ 75 % same direction) |
|---|---|
| M-BU costlier than M-IND at parents | **7/7** parent cells |
| M-TD cheaper than M-BU at parents | **7/7** |
| Best dynamic (M-TD/M-BU) cheaper than static p99 (coh, ind) | **24/24** level cells |
| Best dynamic cheaper than static p95 (coh, ind) | **18/24**. Fails at D1 CPU (cluster and machine) and the D1 memory cluster: the same direction in only 8 of 12 scenarios (0.67). |
| M-TD vs M-IND (non-top levels; equal at the top by construction for coherent routes only, see D-040) | **1/7.** Holds only at D1 CPU machines (0.75). Elsewhere the sign flips across scenarios. |
| BU vs independent (M-IND) | **12/12** (tiny effects, median ≤ 1.4 %). *Corrected 2026-12-08 (D-047): 5 of these are machine cells where BU equals the independent forecast by construction (contrast exactly 0, no direction); with the D-043 zero rule the claim holds in **7 of 7** cells with a direction.* |
| MinT-shrink vs independent (M-IND) | **6/12** (sign unstable; effects ≤ 0.6 %). *Corrected 2026-12-08 (D-047): 3 cells have a primary contrast ≤ 6e-15 (no direction); with the D-043 zero rule the claim holds in **5 of 9** cells with a direction.* |

**Robust:**
- M-BU over-provisions parents.
- M-TD is cheaper than M-BU at parents.
- Dynamic policies beat p99 static profiles, and p95 static profiles except at D1 CPU and the D1 memory cluster.

**Not robust:**
- Any M-TD advantage over M-IND.
- The sign of MinT-shrink's (negligible) effect on decision cost.

### Folds, seeds, hour 181, v1.0

| Check | Result |
|---|---|
| Folds (T13) | M-TD is cheaper than M-IND in 63–94 % of fold cells at D2 domain/CPU machine and D1 machine levels, and 20–47 % at cluster levels. M-BU is cheaper in ≤ 3 % at D2 and ≤ 33 % at D1 clusters. |
| Neural seeds (T14) | Median seed std / mean of normalised cost: 0.1–0.2 % (DLinear), 0.7–1.7 % (iTransformer), 0.3–1.4 % (PatchTST). Well below the 5 % threshold. |
| Hour 181 (T15) | Removing D2 hour-181 origins changes route costs by a median of ≤ 0.07 % (max 2.9 %). As in Phase 3, near-vacuous (D-022). |
| v1.0 base forecasts (T16) | F-DEC directions agree with the primary set in 99.1 % (F-DEC1), 100 % (F-DEC2) and 99.0 % (F-DEC3) of comparisons. Significance agrees in 99.2 %, 99.9 % and 96.8 %. |

### D-036 sensitivity: registered vs amended M-TD rule (T20)

**Primary scenario.** The median ratio of registered to amended M-TD normalised cost is 1.000 at every level (max 1.10 at D1 disk machines, 1.57 at D1 memory machines). Violation rates are essentially unchanged (D1 disk machines 11.7 % vs 11.4 %).

**Other scenarios.** The rules differ materially only in the q = 0.5 scenario (cm_r1):
- 22 % of routes change by more than 5 %;
- the maximum ratio is 5e10 (the registered-rule blow-up).

In the other 11 scenarios 1.0–2.8 % of routes change by more than 5 %. **No headline conclusion depends on the rule.**

## 6. SSD usage

| Path (under `DA_DATA_ROOT/artifacts`) | Size |
|---|---|
| `decision/` (primary store, `DECISION_VERSION` 1.1) | 15 GB |
| `decision_td_registered/` (registered-rule store, D-036 sensitivity) | 15 GB |
| `eval/` (all evaluation outputs, Phases 2–4) | 0.63 GB |
| Volume after Phase 4 | 450 GB used, 481 GB free of 931 GB (49 %) |

## 7. Deviations and open questions

### D-036 — M-TD allocation (deviation from E6; author decision 2026-12-06)

**How it was found.** The C1 check on the first full run gave a coherent-reservation incoherence of 1.6e-4, above 1e-8. The cases were confined to M-TD on D2 CPU persistence.

**Cause.** The registered rule splits a parent's margin in proportion to the children's own margins, m_c / Σ m_c, with the fallback only when Σ m_c ≤ 0.
- With mixed-sign child margins and a small positive sum, the shares are unbounded.
- At q = 0.5, M-TD node costs reached ≈ 1e13× those of M-BU and M-IND.

**Fix.** Allocate by max(m_c, 0), with the fallback when every child margin is ≤ 0. Shares are in [0, 1], so no child gets more than its parent's margin.
- `DECISION_VERSION` 1.0 → 1.1 and a full rerun.
- The registered store is kept for T20.

**Correction made during this phase.** When asking for the decision, I attributed a primary-scenario M-TD inflation to the defect: 194 partitions, machine-level cost inflated by a median 4×. **That attribution was wrong.**
- The rerun shows the same inflation, almost entirely from the `td_hist` route on D1 disk.
- Top-down historical proportions over-forecast machines whose disk share has shifted. M-IND and M-BU correct this with negative own margins; M-TD cannot, because children receive non-negative shares.
- This is a property of M-TD on a biased route, present under both rules. The amended rule makes it slightly larger: 2,184 vs about 1,410 flagged node × lead cells.
- The defect itself explains only the coherence failure and the q = 0.5 blow-ups.

**Open question for the author.** Keep the amended rule, or revert to the registered one? T20 shows headline conclusions are the same either way.

### Implementation details recorded in D-034 and D-035 (not design changes)

- **MCS on distinct series (D-035).** Routes with identical per-origin cost series make the MCS statistic non-finite. Identical series arise where M-BU = M-IND and BU = independent at the bottom level. The MCS runs on one representative per group.
- **Calibration origins.** Calibration excludes the C8 embargo for every route, including routes that need no cross-fitting.
- **Agreement definitions.**
  - "Best differs" compares the single best-MASE route with the single best-cost route per lead (and scenario).
  - Kendall τ-b is computed per margin policy over model × method routes.
  - Bootstrap CIs for agreement are computed in the primary scenario only.
- **v1.0 set.** It was computed for all 12 scenarios (a superset of what robustness needs). Only the primary scenario enters T16.

### Other open questions

1. **Static p95 on D1 CPU and the D1 memory cluster.** The dynamic advantage fails the ≥ 75 % rule there (holds in 8 of 12 scenarios). Phase 5 may need to keep static profiles in the candidate set for D1.
2. **D2 memory capacity.** Up to 100 % of cluster reservations of some routes exceed the 100-unit normalisation (T17). The normalisation may understate real capacity. This is reported, not clipped.
3. **M-TD on `td_hist` routes.** As described under D-036, consider whether Phase 5 should exclude the M-TD × `td_hist` combination or simply let validation cost rule it out.

## 8. Tests, CI and commit

- **Tests:** 140 passed (`pytest`), including 24 in `tests/unit/test_decision.py`.
- **Lint:** `ruff check` and `ruff format --check` are clean.
- **Commits** (this phase):

  | Commit | Content |
  |---|---|
  | `f6a18a4` | v1.2 amendment, tag `prereg-v1.2` |
  | `30dbe55` | Part B |
  | `eb5a29c` | Bench, CLI, eval, D-035 |
  | `a5ddc3d` | Tables |
  | `b0f4609` | D-036 fix, the commit of every decision partition |
  | `d9bec33` | Sensitivity analysis, the evaluation commit |
  | `e7bf2de` | D-036 correction and figures |
  | This report | — |

- **CI:** GitHub Actions run 47719171324 on report commit `53451cc`: **success**.

Phase 4 stops here. Phase 5 (selector) has not been started.
