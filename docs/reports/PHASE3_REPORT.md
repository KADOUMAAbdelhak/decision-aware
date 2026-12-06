# Phase 3 — gate report (C5)

Phase 3 covers three parts:
- **A:** amendment v1.1 and the reruns it triggered.
- **B:** the reconciliation layer and its verification.
- **C:** reconciling every base run, plus metrics, statistics and analyses.

Decision simulation and the selector are out of scope and were not started.

All tables cited as **T*n*** are in [`PHASE3_TABLES.md`](PHASE3_TABLES.md), which `da reconcile tables` generates from the evaluation outputs.

**Conventions**
- D1 = TimeTrack, D2 = Alibaba 2018.
- *rel* is the relative change in test MASE of a reconciled route against the same base model's independent forecasts. It is negative when reconciliation helps.
- "Practically relevant" means significant after Holm correction **and** |rel| > 5 %.

---

## 1. Amendment v1.1 — changelog, tag and commit

**Commit and status**
- Tag `prereg-v1.1` points to commit `d8a78ab` (2026-12-05).
- The amendment was written after Phase 2 test results had been seen.
- Every change satisfies all of the following:
  - it is a general rule applied to all families;
  - it is triggered only by validation-side diagnostics;
  - it is logged in `DECISIONS.md` (D-029 to D-031);
  - its v1.0 counterpart is kept as a pre-registered sensitivity set.

| Item | Change |
|---|---|
| C1 | Ridge at the upper α edge is handled by the general rule C3. Adds a Ridge-vs-persistence closeness diagnostic. |
| C2 | Global LightGBM scaling unchanged; its failure on near-constant series is reported as a finding. |
| C3 | **Grid-boundary rule:** a family × dataset × metric cell selecting a grid endpoint in ≥ 50 % of runs extends the grid once. Two-point grids are exempt. |
| C4 | **Training-budget rule:** neural cells that reach the 2,000-step cap without early stopping in ≥ 50 % of runs rerun with a 6,000-step cap, same patience and seeds. Allowed once. |
| C5 | Primary set = v1.1 where amended, else v1.0. The v1.0 set is the sensitivity set. |
| C6 | Contrast cases (D1 disk, D2 memory) are reported separately. |
| C7 | Zero-scale nodes are excluded (D-027 made explicit). |
| C8 | Cross-fitted reconciliation on validation:<br>• split at the median validation origin<br>• embargo = maximum lead |
| C9 | Reconciliation method details:<br>• WLS-var uncentred<br>• MinT-sample centred, with condition number < 1e10, otherwise "not estimable"<br>• non-negative QP only where needed<br>• ERM closed form |
| C10 | Holm families F-REC, F-BU and F-TD. |
| C11 | Evaluation caches keyed on the content hashes of their inputs. |

Store variant level and migration: D-030.

## 2. Boundary outcomes and rerun hours

**Triggered cells** (plan: [`PHASE3_RERUN_PLAN.md`](PHASE3_RERUN_PLAN.md))
- **Grid-boundary rule:** 4 Ridge cells:
  - D2 cpu and D2 mem;
  - D1 disk and D1 mem.
- **Training-budget rule:** 14 of 15 neural cells. Only iTransformer D1 mem stayed below the threshold (0.46).

**Outcomes** (from [`PHASE2_HYPERPARAMS.md`](PHASE2_HYPERPARAMS.md), v1.1 section)

| Cell | Result | Still at edge / cap (≥ 50 %) |
|---|---|---|
| Ridge D2 cpu | α = 1000 × 3 (interior of the new grid) | no |
| Ridge D2 mem | 1000 × 2, 1e4 × 1 | no |
| Ridge D1 disk | 1e5 × 2, **1e6 × 6** | **yes**: kept and reported, no second extension |
| Ridge D1 mem | 1e4 × 5, 1e5 × 2, 1e6 × 1 | no |
| DLinear (5 cells) | median 4,150–6,000 steps | **D2 mem** (0.67 without early stop) |
| iTransformer (4 cells) | median 2,000–2,900 steps; every run stopped early | no |
| PatchTST D2 (2 cells) | median 3,300–4,100 steps | no |
| PatchTST D1 (3 cells) | 96–100 % of runs reach 6,000 steps | **D1 cpu, disk, mem**: kept, no second increase |

**What this means**
- On D1 disk, Ridge still prefers maximal shrinkage, i.e. persistence plus the mean change (see §5.8).
- The reduced PatchTST on D1 is still under-trained at three times the budget. This is a stated limitation.

**Rerun hours** (`rerun_v11.log`, 2026-12-05 09:03 → 2026-12-06 07:58, sequential)

| Family | Projected: low / central / high (h) | Actual (h) |
|---|---|---|
| Ridge | seconds | 0.02 |
| DLinear | 0.56 / 1.02 / 1.13 | 1.35 |
| PatchTST | 4.78 / 6.88 / 9.68 | **10.94** |
| iTransformer | 10.11 / 11.03 / 21.48 | 10.61 |
| **Total** | 15.5 / 18.9 / 32.3 | **22.92** |

- PatchTST exceeded its high bound. On D1, almost every run went to the 6,000-step cap, and the per-step time was higher than in the v1.0 logs.
- DLinear also ran above its high bound, by 0.2 h.
- The total stayed below the high bound that the author accepted under D-029.
- Store after the reruns: **751 / 751 partitions** = 483 v1.0 + 268 v1.1 ([`PHASE2_STORE_CHECK.md`](PHASE2_STORE_CHECK.md)).

## 3. Re-evaluation confirmation (A4)

**Exact match.** All Phase 2 evaluation caches were deleted, and every Phase 2 output was recomputed from the store at commit `7a40fd3`, using the content-hash cache.
- All six outputs match the outputs behind `PHASE2_REPORT.md`: 0 differing values, with all keys matched.
- The largest output has 14.5 M origin-loss rows.
- The five Phase 2 figures regenerated byte-identical.
- The Phase 2 headline numbers stand.

Details: [`PHASE3_REEVAL.md`](PHASE3_REEVAL.md).

## 4. Verification and runtime

### Unit and property tests (`tests/unit/test_reconcile.py`, 40 tests)
- coherence of every method;
- BU exactness;
- S G S = S, and coherent inputs preserved;
- equality with textbook GLS;
- non-negativity and KKT conditions;
- leakage and cross-fitting boundaries;
- Phase 2 metric equality;
- a synthetic MinT gain over 200 simulations;
- an ERM coherence test under ill-conditioning, added in D-033.

### Reference cross-check (B3)
- Compared against hierarchicalforecast `MinTrace` (OLS, WLS-struct, WLS-var, MinT-shrink) on 50 random real cells per dataset.
- **400 of 400 comparisons agree**; worst relative difference 7.2e-10.
- Details: [`PHASE3_RECON_CROSSCHECK.md`](PHASE3_RECON_CROSSCHECK.md).

### Coherence of every stored reconciled forecast (T16b)
- The check covers all 751 partitions × leads × {validation halves, test}.
- Every method is ≤ 1.7e-10; the tolerance is 1e-8.
- MinT-sample is worst at 1.7e-10. BU, TD, MO and the non-negative variants are ≤ 6e-15.

### D-033: ERM coherence defect
- **Found by** the first pass of this check: ERM reached 2.6e-7 in 5 D2 mem DLinear cells.
- **Cause:**
  - near-coherent base forecasts make the unregularised ERM matrix G ill-conditioned, with huge coefficients that cancel;
  - computing every row of ŷPᵀ separately then loses parent = Σ children in floating point.
- **Fix:** ERM is now applied through its reconciled bottom level as S·(P_bottom ŷ). This is mathematically identical.
- **Test:** a unit test reproduces the defect (6e-7 before the fix, 4e-16 after).
- **Rerun:** `RECON_VERSION` went to 1.1, which forced a full recompute.
  - All 751 manifests now record commit `43fdbdd`, `git_dirty = false` and `recon_version 1.1`.
  - ERM's maximum incoherence is now **1.3e-12**.
- **Effect on the tables:** 4 cells moved, all through ERM:
  - one D2 mem cluster lead-10 MCS gained a route;
  - the MO share in the MCS rose from 28 to 30 %;
  - the max block length for D1 cpu cluster went from 132 to 135;
  - ERM's line in T16b.

### Completeness (C1)
- `da reconcile check` reports **751 / 751** reconciliation partitions present:
  - the primary set is 483 partitions;
  - the v1.0 sensitivity set is 483 partitions;
  - the 215 unamended v1.0 partitions belong to both sets.
- Each partition contains 15 routes (independent + 14 methods) × all leads × the two cross-fitted validation halves + test.
- **MinT-sample is not estimable** (condition number > 1e10) in **581 of 3,004** partition × lead cells (T18):
  - D2 mem: 312 cells, every one;
  - D2 cpu: 173 cells (220 nodes against about 700 origins per half);
  - D1 persistence: 96 cells, whose rank is 7/8.
- These cells are reported as not estimable and are not imputed.

### Reconciliation runtime (B4)

| | Hours |
|---|---|
| Projected (worst measured model per dataset × metric) | 1.84 |
| First full pass (run concurrently with the neural reruns, 2026-12-05) | 3.4 wall clock + 0.5 top-up for late v1.1 partitions |
| **Final full recompute at RECON_VERSION 1.1** (2026-12-06 08:55 → 10:27, machine otherwise idle) | **1.53 wall clock, 1.52 summed** (D2 1.42, D1 0.10) |
| Phase 3 evaluation (`da reconcile eval`, clean worktree at `5f6104b`) | 0.30 |

- The non-negative QPs (nn_mint_shrink, nn_ols on D2 cpu) account for almost all of the time.
- The first pass ran over the projection only because of CPU contention with the reruns; the final recompute came in under the projection.

## 5. Tables and figures

### Figures
Median rel by lead, per method and level (symlog axis, linear inside ±5 %):
- [`phase3_rel_timetrack_cpu.png`](figures/phase3_rel_timetrack_cpu.png)
- [`phase3_rel_timetrack_disk.png`](figures/phase3_rel_timetrack_disk.png)
- [`phase3_rel_timetrack_mem.png`](figures/phase3_rel_timetrack_mem.png)
- [`phase3_rel_alibaba2018_cpu.png`](figures/phase3_rel_alibaba2018_cpu.png)
- [`phase3_rel_alibaba2018_mem.png`](figures/phase3_rel_alibaba2018_mem.png)

Relative change by lead is also tabulated in:
- T4 (D1 cpu cluster, per base model);
- T8 (D2 levels × BU / MO / TD / MinT-shrink).

### 5.1 Does reconciliation help, and where? (T1, T2, T4)

**Headline: only modestly, and almost only where the base forecasts are strongly incoherent.**

**Where it helps**
- **D1 cpu cluster.** Base forecasts there are 5.7–13.9 % incoherent (T16a), against < 1.7 % in every other cell. This is the D1 cluster level built in Phase 1.
  - Medians: BU −1.5 %, MinT-shrink −1.7 %, WLS-var −1.9 %, nn_mint_shrink −2.1 %.
  - In 6–7 of 40 model × lead cells the improvement is practically relevant (T2).
  - The gains concentrate at **lead 1** (T4), where the reductions are:

    | Base model | BU | MinT-shrink |
    |---|---|---|
    | lgbm_local | −17.8 % | −17.2 % |
    | lgbm_global | −14.8 % | −14.5 % |
    | Ridge | −12.1 % | −11.5 % |
    | ETS | −9.5 % | −8.9 % |
    | ARIMA | −8.4 % | −7.9 % |

  - At leads 7–43 most of these shrink to between −1 and −7 %.
  - DLinear, PatchTST and iTransformer gain 1–3 % at every lead.
  - Persistence is coherent by construction and stays at 0.
- **D1 mem cluster:** medians −1.5 to −1.7 %, with 5–6 practically relevant cells.
- **D2 mem cluster:** medians around −0.9 %, with 3–4 practically relevant cells.

**Where it does not help**
- **D2 cpu, every level:** medians within ±0.1 % for every projection method.
- **Machine level, everywhere:** no method is practically better in any cell. The only exception is ERM on D1 mem machine (3 cells), which comes with 37 worse cells.
- **Projections that hurt at machine level:**
  - OLS: +30 to +156 %;
  - WLS-struct: +14 to +97 %;
  - nn_ols (follows OLS);
  - TD-hist: +34 % to +14,906 %;
  - TD-fcst: up to +171 %;
  - MO (D2 mem): +23 %.

  These methods impose aggregate-level information on leaf series of very different scale.
- **ERM is worse everywhere** (§8).

### 5.2 Share of the MinT gain that BU already delivers (T3 F-BU, T5)

- **Where MinT-shrink gains, BU usually delivers all of it.** On D1 cpu and D1 mem cluster, BU delivers a median share of **1.03 and 1.07** of MinT-shrink's gain (IQR about 0.7–1.3).
- On D2 cluster and domain the share is 0.47–0.80.
- At machine level BU is identical to the independent forecasts, so the share is 0 by construction.
- **MinT-shrink vs BU (F-BU):** the median rel is about 0 in every cell.
  - **Better:** MinT-shrink is meaningfully better only on **D1 disk cluster**, in 21 of 40 cells, 9 of them by > 5 %. The median there is −1.1 % (CI −2.2 to −0.4).
  - **Worse:** at machine level MinT-shrink is often significantly worse than BU:
    - D2 mem: 33 of 40 cells, median +1.3 %;
    - D1 cpu: 28 of 40 cells, median +0.5 %.
- **BU vs TD-hist (F-TD):**
  - BU wins at machine level in 40 of 40 cells, or 44 of 44 for D2 cpu, with medians of −25 % to −99 %.
  - BU also wins at D2 domain level: 37 of 44 cells (cpu) and 40 of 40 (mem).

### 5.3 Lead dependence of method rankings (T6, T8)

- **Machine level:** rankings are stable across leads, with Kendall τ between the first and last lead of 0.72–0.93. BU or nn_wls_var is best.
- **D2 cluster and domain:** rankings are much less stable, τ 0.11–0.49.
  - MinT-shrink is the best method at lead 1.
  - At lead 30, WLS-struct, nn_wls_var or MO is best.
- **D1 cpu cluster:** τ = 0.76. nn_mint_shrink is best at lead 1 and nn_wls_var at lead 43.
- The size of the gains is strongly lead-dependent on D1 cpu (§5.1).

### 5.4 Model × method interaction (T7)

Spearman ρ between the base model's independent MASE and rel, across base models, per lead.
- **Mostly weak.** For BU, MinT-shrink and WLS-var, |ρ| < 0.45 in most cells, and few individual leads reach p < 0.05.
- **Strong negative ρ:** worse base models lose less (or gain more) from the method.
  - TD-hist: D2 cpu domain and machine −0.89 / −0.90, significant at all four leads; D1 disk machine −1.0.
  - MinT-shrink on D1 cpu machine: −0.70, significant at 3 of 4 leads.
  - ERM on D1 cpu and mem: −0.54 to −0.85.
- **Practical reading:** a stronger base model leaves less room for reconciliation. The exception is the D1 cpu cluster, where all base models gain because the incoherence comes from the hierarchy itself.

### 5.5 D2 domain-level effects of BU, MO and TD (T8, T3 F-TD)

**D2 cpu**
- BU and MO are within ±0.1 % at every lead and level.
- TD-hist costs +21.5 % at domain level at lead 1, falling to +3.5 % at lead 30, and +69 % → +25 % at machine level.

**D2 mem**
- BU gains −0.8 to −1.4 % at domain level and −1.0 to −1.9 % at cluster level, at leads 5–30.
- MO gains −0.5 to −0.7 % at cluster level.
- **At machine level:**
  - MO costs +19 to +29 %;
  - TD-fcst costs +23 to +34 %;
  - TD-hist costs +152 to +1,087 %.

  Domain-level proportions do not transfer to machines.

### 5.6 Contrast cases (C6)

**D1 disk**
- **Cluster:**
  - Median rel is about 0 for the projection methods and +0.9 % for BU.
  - BU is worse in 16 of 40 cells (T2).
  - Fold-wise, the worst fold costs +188 % for both BU and MinT-shrink (T13), while the best fold gains −17 to −25 %.
- **Machine:**
  - Persistence remains essentially unbeaten.
  - TD-hist explodes (+14,906 %) because disk levels are near-constant and very unequal across machines.
- **MCS (T9):**
  - Cluster: the best route is lgbm_local|MinT-shrink at lead 1 and Chronos|nn_wls_var at leads 14 and 43.
  - Machine: the best route is persistence|BU at lead 1 and Chronos|BU at leads 14 and 43.

**D2 mem**
- Gains are small at cluster and domain level (about −1 %), and any non-BU method hurts at machine level.
- MinT-sample is not estimable in any cell.
- The MCS at machine level always contains the independent route.

### 5.7 Sensitivity (T1b, T11, T12, T13)

- **v1.0 instead of v1.1 base forecasts:**
  - The F-REC direction agrees in **95.8 %** of comparisons.
  - MinT-shrink rel for amended models differs by ≤ 2 percentage points; the largest gaps are D1 disk machine Ridge (−0.2 vs −2.0 %) and D1 mem cluster PatchTST (−3.5 vs −1.9 %).
  - T1b reproduces T1 to within 1–2 points, except the TD and OLS blow-ups on D1 disk machine.
- **D2 without the hour-181 test origins:** median loss change ≤ 0.22 %; rel shifts have a median of 0.01 points and a maximum of 5 points.
- **Fold-wise:**
  - D1 cpu cluster: MinT-shrink is better than independent in 79 % of model × lead × fold cells, and BU in 69 %. The best fold gains −23 %.
  - D2: the shares are around 45–64 %.
  - Machine level: MinT-shrink is better in only 17–37 % of cells.
- **Peaks (T14):**
  - Changes in q90 and q95 F1 are ≤ 0.01 in absolute value.
  - q95 high-load MAE changes within ±1.3 %.
  - Reconciliation does not change peak detection materially.
- **Neural seeds (T15):** the median seed standard deviation is ≤ 1.8 % of mean MASE; iTransformer has the largest spread.

### 5.8 Ridge closeness to persistence (C1, T17)

| Cells | Correlation (Ridge, persistence) | Mean \|ŷ_R − ŷ_P\| / persistence MAE | Ridge gain over persistence |
|---|---|---|---|
| D2 (all levels) | 0.88–1.00 | 0.45–0.54 | 9.5–13.9 % |
| D1 cpu | 0.48–0.53 | 0.73–0.80 | 15.9–17.1 % |
| D1 mem | 0.68 (cluster), 0.995 (machine) | 0.68–0.74 | 13.4–14.3 % |
| D1 disk | 0.99–1.00 | 0.26–0.30 | **2.4–2.9 %** |

- **D2:** "Ridge is best" largely means "lightly adjusted persistence is best", but the adjustment is worth 10–14 %.
- **D1 cpu:** Ridge is not close to persistence.
- **D1 disk:** Ridge picks α at 1e5–1e6 and is essentially persistence plus the mean change.

## 6. MCS and DM summaries

**DM tests**
- DM-HLN tests with Holm correction within each pre-declared family (C10):
  - F-REC: each method vs independent, per base model;
  - F-BU: MinT-shrink vs BU;
  - F-TD: BU vs TD-hist.
- Block-bootstrap CIs use the validation-differential block lengths in T19: 30–122 on D2, 43–146 on D1 cluster, 196–278 on D1 machine.
- Summary counts are in T2 and T3; every test is in `phase3_dm.parquet`.

**MCS at 10 % over all routes** (base model × method, per dataset × metric × level × lead; T9, T10)
- **D1:**
  - The MCS is small, with 1–2 base models and 2–10 routes at D1 cpu and D1 mem.
  - Best routes:
    - lgbm_local|BU at lead 1;
    - itransformer|nn_mint_shrink at D1 cpu cluster, leads 7–14;
    - patchtst|BU at D1 mem, leads 7–43.
  - The independent route is never in the D1 cpu or D1 mem cluster MCS.
- **D2:**
  - From lead 5 on, the MCS is large at cluster and domain level (14–85 of 140–154 routes, 3–8 base models); the method matters little there. At lead 1 on D2 mem it holds only 6 routes.
  - At machine level it narrows to 3–30 routes.
- **Methods:**
  - **ERM** is never in an MCS, apart from 2 % of D1 disk cluster routes.
  - **TD-hist** is never in a machine-level MCS.
  - **OLS and WLS-struct** are absent from the D2 cpu machine MCS.
  - **BU, MinT-shrink, WLS-var, nn_wls_var and nn_mint_shrink** appear in 28–45 % of routes at D2 cluster and domain.
- **Overall:** the base model is the first-order choice and the reconciliation method second-order. The method matters most where it removes real incoherence (D1 cpu cluster) or avoids damaging methods (TD, OLS, ERM at machine level).

## 7. SSD usage

`/Volumes/SAMSUNG` (931 GiB): **422 GiB used, 510 GiB free** (46 %) after Phase 3.

| Path under `DA_DATA_ROOT` | Size |
|---|---|
| `artifacts/reconcile` (751 partitions, RECON 1.1) | 11 GB |
| `artifacts/forecasts` (751 base partitions) | 4.0 GB |
| `artifacts/bench` | 1.2 GB |
| `artifacts/eval` (Phase 2 + Phase 3 outputs, A4 archive) | 583 MB |
| `artifacts/hf` | 182 MB |
| `raw` / `interim` / `processed` | 10 GB / 1.3 GB / 18 MB |
| **`artifacts` total** | **17 GB** |

## 8. Deviations and open questions

**Deviations.** Each one is logged in `DECISIONS.md`.

| ID | Deviation | Decided by |
|---|---|---|
| D-029 | Amendment v1.1 written after Phase 2. Rerun gate exceeded at the high bound; the literal rule was run. | You |
| D-030 | Store variant level; v1.0 partitions moved by rename. | Logged before runs |
| D-031 | Phase 3 protocol details (C8–C11) frozen before any reconciliation was fitted. | Logged before runs |
| D-032 | A4 re-evaluation and Part B implementation. ERM uses the closed form, because the lasso forms need about 110 GB on D2. | Logged |
| D-033 | ERM coherence defect (bug in the study's own apply step); applied via bottoms; full reconciliation recompute. | Bug fix, logged |

**Other points that are not design changes but must be stated**
1. **Rerun hours:**
   - PatchTST ran 10.9 h, over its 9.7 h high projection; DLinear ran 1.35 h, over its 1.13 h high.
   - The total of 22.9 h was within the bound the author accepted.
2. **Cells still at the edge or cap after the single allowed extension**, kept and reported per C3 and C4:
   - Ridge on D1 disk;
   - DLinear on D2 mem;
   - PatchTST on D1 cpu, disk and mem.
3. **MinT-sample not estimable** in 581 of 3,004 cells (all of D2 mem, part of D2 cpu, D1 persistence). These cells are reported as not estimable and are not imputed.
4. **CI was red from `d8a78ab` to `43fdbdd`:** a test needed `DA_DATA_ROOT`. The fix is in `5f6104b` (§9); no result depended on it.
5. **The first reconciliation pass ran over the B4 projection** because of CPU contention. The final recompute (1.5 h) was under it.

**Open questions for Phase 4**
1. **ERM out of sample.** The unregularised closed form is correct: it equals a direct least-squares fit to 1e-14 and lowers in-sample MSE relative to BU. Yet it is much worse than independent forecasts out of sample, on the cross-fitted validation halves and on test:

   | Split | ERM median rel |
   |---|---|
   | Validation | +21 % to +386 % |
   | Test | +11 % to +352 % |

   The cause is G overfitting with nearly collinear regressors. A regularised ERM would need a new amendment. The recommendation is to keep ERM as pre-registered, report this as a finding, and let the validation-only selector reject it.
2. **D1 cpu cluster.** The only practically relevant reconciliation gains come from the cluster level built in Phase 1, where independent forecasts are 6–14 % incoherent. Should the paper present this as "reconciliation repairs a constructed hierarchy", alongside the natural D2 hierarchy?
3. **BU ≈ MinT.** Where reconciliation helps, BU captures essentially all of MinT-shrink's gain at D1 cluster, and MinT-shrink is often worse than BU at machine level. The decision layer keeps all routes as pre-registered. This is flagged only because it narrows the effective route set.
4. **Reduced PatchTST on D1** remains under-trained at 6,000 steps. This is a limitation for the paper.

## 9. Tests, CI and commit

**Tests**
- `pytest` (full suite, 116 tests) and `ruff check` / `ruff format --check` pass locally.
- The full suite also passes against an empty data root, which is how CI runs it.
- The reconcile tests: 40 passed.

**CI**
- GitHub Actions has been red since `d8a78ab`: `test_amend.py` built partition paths through `DA_DATA_ROOT`, which runners do not set.
- Fixed in `5f6104b` (monkeypatched store root). CI passes on `1707f55` (ubuntu + macOS), the commit that added this report.

**Evaluation outputs** (`$DA_DATA_ROOT/artifacts/eval/`)
- Files: `phase3_route_table`, `phase3_rel`, `phase3_dm`, `phase3_mcs`, `phase3_bu_share`, `phase3_lead_rank`, `phase3_lead_tau`, `phase3_interaction`, `phase3_fold_table`, `phase3_hour181`, `phase3_coherence`, `phase3_ridge_closeness`, `phase3_blocks`, `phase3_inventory`.
- Each has a `.manifest.json` recording `git_commit 5f6104b`, `git_dirty false`, and input content hashes.

**Commits** (all on `main`)

| Commit | Content |
|---|---|
| `d8a78ab` | v1.1 amendment |
| `df82c5b` | variants |
| `7a40fd3` | A4 cache |
| `df8ddb3` | Part B |
| `6f01aa0` | C2–C4 evaluation |
| `34994c3` | v1.1 store complete, hyperparams |
| `43fdbdd` | D-033, tables generator |
| `5f6104b` | CI fix |

This report and the regenerated tables follow these commits.

Phase 3 stops here. Phase 4 has not been started.
