# Phase 2 runtime benchmark and gate (B3)

Benchmark: fold 1 of every dataset × metric, seed 0, fit + validation and test forecasts on a representative node subset (D1: all 8 nodes; D2: cluster + 2 domains + 20 machines of those domains = 23 of 220 nodes). Machine: Apple M3, 8 cores, 24 GB, on power. Projection method in `src/decision_aware/models/bench.py`: fit time × node ratio × Σ_k(train length_k / train length_1) for ETS, ARIMA, Ridge and LightGBM; × number of folds for neural (fixed step budget) and Chronos; prediction time × node ratio × folds; × seeds. Node scaling is exact for local models and Chronos, approximate for global LightGBM and iTransformer. Peak memory = max RSS of the benchmark process or its workers.

**Gate:** any family > 8 h or total > 30 h → stop. Projected total **73.48 h**; largest family patchtst 59.56 h → **EXCEEDED**. Lower bound (fit of DLinear/PatchTST not scaled by the D2 node ratio): total **42.92 h**.

## Per family (projected full run: all folds, nodes, seeds, val + test origins)

| model              |   projected_hours |   projected_hours_low |   peak_rss_gb | device   |
|:-------------------|------------------:|----------------------:|--------------:|:---------|
| patchtst           |            59.564 |                29.756 |         1.051 | mps      |
| itransformer       |             8.044 |                 8.044 |         0.957 | mps      |
| chronos_bolt_small |             2.443 |                 2.443 |         0.982 | mps      |
| dlinear            |             1.269 |                 0.515 |         0.992 | mps      |
| lgbm_local         |             0.794 |                 0.794 |         0.331 | cpu      |
| arima              |             0.567 |                 0.567 |         0.38  | cpu      |
| lgbm_global        |             0.483 |                 0.483 |         1.144 | cpu      |
| ets                |             0.303 |                 0.303 |         0.379 | cpu      |
| ridge              |             0.014 |                 0.014 |         0.479 | cpu      |
| persistence        |             0     |                 0     |         0.333 | cpu      |
| snaive             |             0     |                 0     |         0.321 | cpu      |

## Per dataset × metric × family (fold-1 benchmark)

| dataset     | metric   | model              |   n_nodes_subset |   n_nodes_full |   n_folds |   seeds |   fit_seconds |   predict_seconds |   fold_factor |   projected_hours |   peak_rss_gb | device   |
|:------------|:---------|:-------------------|-----------------:|---------------:|----------:|--------:|--------------:|------------------:|--------------:|------------------:|--------------:|:---------|
| alibaba2018 | cpu      | arima              |               23 |            220 |         3 |       1 |        16.144 |             0.497 |         4.495 |             0.197 |         0.369 | cpu      |
| alibaba2018 | cpu      | chronos_bolt_small |               23 |            220 |         3 |       1 |         6.044 |           117.779 |         3     |             0.987 |         0.982 | mps      |
| alibaba2018 | cpu      | dlinear            |               23 |            220 |         3 |       3 |        17.861 |             0.123 |         3     |             0.43  |         0.982 | mps      |
| alibaba2018 | cpu      | ets                |               23 |            220 |         3 |       1 |         9.357 |             0.544 |         4.495 |             0.116 |         0.376 | cpu      |
| alibaba2018 | cpu      | itransformer       |               23 |            220 |         3 |       3 |       116.207 |             0.573 |         3     |             2.793 |         0.957 | mps      |
| alibaba2018 | cpu      | lgbm_global        |               23 |            220 |         3 |       1 |         8.43  |             0.267 |         4.495 |             0.103 |         0.531 | cpu      |
| alibaba2018 | cpu      | lgbm_local         |               23 |            220 |         3 |       1 |        16.335 |             0.242 |         4.495 |             0.197 |         0.331 | cpu      |
| alibaba2018 | cpu      | patchtst           |               23 |            220 |         3 |       3 |       586.321 |             1.656 |         3     |            14.06  |         1.051 | mps      |
| alibaba2018 | cpu      | persistence        |               23 |            220 |         3 |       1 |         0     |             0     |         3     |             0     |         0.333 | cpu      |
| alibaba2018 | cpu      | ridge              |               23 |            220 |         3 |       1 |         0.194 |             0.129 |         4.495 |             0.003 |         0.331 | cpu      |
| alibaba2018 | cpu      | snaive             |               23 |            220 |         3 |       1 |         0     |             0     |         3     |             0     |         0.321 | cpu      |
| alibaba2018 | mem      | arima              |               23 |            220 |         3 |       1 |        15.05  |             0.513 |         4.495 |             0.184 |         0.38  | cpu      |
| alibaba2018 | mem      | chronos_bolt_small |               23 |            220 |         3 |       1 |         6.358 |           126.494 |         3     |             1.059 |         0.968 | mps      |
| alibaba2018 | mem      | dlinear            |               23 |            220 |         3 |       3 |        17.378 |             0.109 |         3     |             0.418 |         0.992 | mps      |
| alibaba2018 | mem      | ets                |               23 |            220 |         3 |       1 |         9.353 |             0.484 |         4.495 |             0.116 |         0.379 | cpu      |
| alibaba2018 | mem      | itransformer       |               23 |            220 |         3 |       3 |       149.879 |             0.649 |         3     |             3.6   |         0.956 | mps      |
| alibaba2018 | mem      | lgbm_global        |               23 |            220 |         3 |       1 |        10.189 |             0.226 |         4.495 |             0.123 |         0.61  | cpu      |
| alibaba2018 | mem      | lgbm_local         |               23 |            220 |         3 |       1 |        19.301 |             0.226 |         4.495 |             0.232 |         0.33  | cpu      |
| alibaba2018 | mem      | patchtst           |               23 |            220 |         3 |       3 |       805.743 |             7.765 |         3     |            19.453 |         1.027 | mps      |
| alibaba2018 | mem      | persistence        |               23 |            220 |         3 |       1 |         0     |             0     |         3     |             0     |         0.323 | cpu      |
| alibaba2018 | mem      | ridge              |               23 |            220 |         3 |       1 |         0.262 |             0.133 |         4.495 |             0.004 |         0.34  | cpu      |
| timetrack   | cpu      | arima              |                8 |              8 |         8 |       1 |        25.785 |             0.531 |         9.75  |             0.071 |         0.32  | cpu      |
| timetrack   | cpu      | chronos_bolt_small |                8 |              8 |         8 |       1 |         6.263 |            53.455 |         8     |             0.133 |         0.907 | mps      |
| timetrack   | cpu      | dlinear            |                8 |              8 |         8 |       3 |        23.535 |             0.085 |         8     |             0.157 |         0.979 | mps      |
| timetrack   | cpu      | ets                |                8 |              8 |         8 |       1 |         8.094 |             0.555 |         9.75  |             0.023 |         0.319 | cpu      |
| timetrack   | cpu      | itransformer       |                8 |              8 |         8 |       3 |        87.264 |             0.389 |         8     |             0.584 |         0.902 | mps      |
| timetrack   | cpu      | lgbm_global        |                8 |              8 |         8 |       1 |        32.478 |             0.274 |         9.75  |             0.089 |         1.144 | cpu      |
| timetrack   | cpu      | lgbm_local         |                8 |              8 |         8 |       1 |        54.889 |             0.553 |         9.75  |             0.15  |         0.256 | cpu      |
| timetrack   | cpu      | patchtst           |                8 |              8 |         8 |       3 |      1306.68  |             5.728 |         8     |             8.749 |         0.942 | mps      |
| timetrack   | cpu      | persistence        |                8 |              8 |         8 |       1 |         0.001 |             0     |         8     |             0     |         0.271 | cpu      |
| timetrack   | cpu      | ridge              |                8 |              8 |         8 |       1 |         0.755 |             0.064 |         9.75  |             0.002 |         0.479 | cpu      |
| timetrack   | disk     | arima              |                8 |              8 |         8 |       1 |        22.018 |             0.513 |         9.75  |             0.061 |         0.319 | cpu      |
| timetrack   | disk     | chronos_bolt_small |                8 |              8 |         8 |       1 |         6.127 |            52.943 |         8     |             0.131 |         0.932 | mps      |
| timetrack   | disk     | dlinear            |                8 |              8 |         8 |       3 |        19.855 |             0.076 |         8     |             0.133 |         0.979 | mps      |
| timetrack   | disk     | ets                |                8 |              8 |         8 |       1 |         8.41  |             0.499 |         9.75  |             0.024 |         0.317 | cpu      |
| timetrack   | disk     | itransformer       |                8 |              8 |         8 |       3 |        70.424 |             0.441 |         8     |             0.472 |         0.897 | mps      |
| timetrack   | disk     | lgbm_global        |                8 |              8 |         8 |       1 |        37.627 |             0.258 |         9.75  |             0.102 |         1.05  | cpu      |
| timetrack   | disk     | lgbm_local         |                8 |              8 |         8 |       1 |        39.145 |             0.431 |         9.75  |             0.107 |         0.276 | cpu      |
| timetrack   | disk     | patchtst           |                8 |              8 |         8 |       3 |      1277.49  |             6.135 |         8     |             8.558 |         0.939 | mps      |
| timetrack   | disk     | persistence        |                8 |              8 |         8 |       1 |         0.001 |             0     |         8     |             0     |         0.27  | cpu      |
| timetrack   | disk     | ridge              |                8 |              8 |         8 |       1 |         0.749 |             0.066 |         9.75  |             0.002 |         0.369 | cpu      |
| timetrack   | mem      | arima              |                8 |              8 |         8 |       1 |        19.844 |             0.51  |         9.75  |             0.055 |         0.319 | cpu      |
| timetrack   | mem      | chronos_bolt_small |                8 |              8 |         8 |       1 |         6.149 |            53.592 |         8     |             0.133 |         0.932 | mps      |
| timetrack   | mem      | dlinear            |                8 |              8 |         8 |       3 |        19.608 |             0.028 |         8     |             0.131 |         0.977 | mps      |
| timetrack   | mem      | ets                |                8 |              8 |         8 |       1 |         8.562 |             0.491 |         9.75  |             0.024 |         0.317 | cpu      |
| timetrack   | mem      | itransformer       |                8 |              8 |         8 |       3 |        88.841 |             0.419 |         8     |             0.595 |         0.9   | mps      |
| timetrack   | mem      | lgbm_global        |                8 |              8 |         8 |       1 |        24.163 |             0.193 |         9.75  |             0.066 |         1.055 | cpu      |
| timetrack   | mem      | lgbm_local         |                8 |              8 |         8 |       1 |        39.516 |             0.325 |         9.75  |             0.108 |         0.276 | cpu      |
| timetrack   | mem      | patchtst           |                8 |              8 |         8 |       3 |      1306.08  |             5.434 |         8     |             8.743 |         1.016 | mps      |
| timetrack   | mem      | persistence        |                8 |              8 |         8 |       1 |         0.001 |             0     |         8     |             0     |         0.27  | cpu      |
| timetrack   | mem      | ridge              |                8 |              8 |         8 |       1 |         0.751 |             0.07  |         9.75  |             0.002 |         0.368 | cpu      |

## Corrected projection for D2 univariate neural models (measured at 220 nodes)

For DLinear and PatchTST, the training-step budget does not depend on the number of series, so
scaling fit time by the node ratio (×9.6) overstates D2. Measured on D2 CPU fold 1 with all
220 nodes on MPS (`/tmp` probe, numbers copied here):

| family | input | train step (1024 windows) | validation check (400 origins × 220 nodes) |
|---|---|---:|---:|
| PatchTST | 60 min | 0.054 s | 1.8 s |
| PatchTST | 4 h | 0.216 s | 7.8 s |
| DLinear | 60 min | 0.002 s | 0.2 s |
| DLinear | 4 h | 0.004 s | 0.2 s |

Worst case (2000 steps, 20 checks per input size): PatchTST ≈ 730 s per D2 run + ≈ 1 min
prediction → **≈ 4 h for D2** (2 metrics × 3 folds × 3 seeds), not 33.5 h. D1 PatchTST
needs no correction (all 8 nodes benchmarked): **≈ 26 h** (8.6–8.7 h per metric; both input
sizes ran the full 2000 steps; 4-h input ≈ 1,060 s per run, 60-min input ≈ 230 s per run).

**Corrected totals:** PatchTST ≈ 30 h; iTransformer ≈ 8.0 h (linear node scaling,
approximate); all other families ≈ 6 h together; **total ≈ 44 h → gate EXCEEDED** (PatchTST
> 8 h; total > 30 h). AutoARIMA is feasible (0.57 h) and is retained.

## Options (not chosen — awaiting the author's decision)

Estimates use the measured per-run costs above.

| Option | What changes | PatchTST | Total | Cost to the design |
|---|---|---:|---:|---|
| **A** | PatchTST grid = {60 min} only (drop the 4-h input for PatchTST) | ≈ 6 h | ≈ 20 h | Deviation from the input-size grid; D1 fold 1 chose the 4-h input for PatchTST on all 3 metrics, so PatchTST may be handicapped on D1. |
| **B** | Smaller PatchTST under the prereg clause "library-default sizes except where the M3 benchmark forces smaller ones (log it)": e.g. hidden 64, 2 encoder layers, 8 heads, 256 training windows per step; grid {60 min, 4 h} kept | ≈ 5–8 h (to be re-benchmarked before running) | ≈ 19–22 h | Non-default size, already provided for in prereg v1.0 §6; keeps the input-size grid and 3 seeds. |
| **C** | PatchTST 1 seed instead of 3 | ≈ 10 h | ≈ 24 h | PatchTST still > 8 h; breaks the 3-seed rule for one family. |
| **D** | Thin val/test origins to every k-th | < 1 h saved | ≈ 43 h | Ineffective: training, not prediction, dominates. |
| **E** | Accept ≈ 44 h (about two days, resumable batches, on power) | ≈ 30 h | ≈ 44 h | No design change; relaxes the gate only. |
| **F** | Drop PatchTST | 0 | ≈ 14 h | Loses one of the three pre-registered neural families. |

iTransformer (≈ 8.0 h) sits at the family limit with an approximate projection. It can be
re-measured at 220 channels before the run if wanted. `chronos-bolt-base` was not
benchmarked; under every option the primary `chronos-bolt-small` (≈ 2.4 h) is used and base
is not added.

## Addendum 2026-12-04 — re-benchmark after D-025 (option B chosen)

PatchTST now runs at hidden 64, 2 encoder layers, 8 heads, linear_hidden 128, 256 windows per
step (`configs/models.yaml`). Re-measured on fold 1, seed 0: D1 with all 8 nodes via
`da forecast bench`; D2 with **all 220 nodes** (fit + val/test prediction, no extrapolation
over nodes). iTransformer was re-measured on D2 with all 220 channels at the same time.

| Family | Run | Fit (s) | Predict (s) | Chosen input | Steps run (60 min / 4 h) |
|---|---|---:|---:|---|---|
| PatchTST | D1 cpu | 93 | ≈ 1 | 4 h | 2000 / 2000 |
| PatchTST | D1 mem | 87 | ≈ 1 | 4 h | 2000 / 2000 |
| PatchTST | D1 disk | 87 | ≈ 1 | 4 h | 2000 / 2000 |
| PatchTST | D2 cpu (220 nodes) | 134 | 5 | 60 min | 2000 / 1500 |
| PatchTST | D2 mem (220 nodes) | 166 | 23 | 4 h | 2000 / 2000 |
| iTransformer | D2 cpu (220 channels) | 1,278 | 8 | 60 min | 1100 / 2000 |
| iTransformer | D2 mem (220 channels) | 1,366 | 8 | 4 h | 1200 / 2000 |

**Projections** (× folds × 3 seeds; neural training has a fixed step budget, so it does not
scale with training length):

| Family | D1 | D2 | Total |
|---|---:|---:|---:|
| PatchTST (reduced) | 1.8 h | 0.8 h | **2.6 h** (was ≈ 30 h) |
| iTransformer | 1.65 h | 6.65 h | **8.3 h** (was ≈ 8.0 h, approximate) |
| All other families | | | ≈ 6 h |
| **Total** | | | **≈ 17 h** |

Total is within the 30 h gate. **iTransformer is now measured (not extrapolated) at ≈ 8.3 h,
4 % above the 8 h family limit**, so the gate rule is still formally triggered for that family.

Quality cost of the PatchTST reduction (fold-1 validation MAE, chosen input, D1):
cpu 1.167 vs 1.110 (+5.1 %), mem 5.45e8 vs 5.08e8 (+7.3 %), disk 1.08e9 vs 1.02e9 (+6.1 %).
The best checkpoint is at the last step (2000) for every D1 run, so the smaller model is still
improving at the pre-registered step cap. This is reported as a limitation, not tuned away.
