# Phase 2 report — independent base forecasts (gate)

Scope: base forecasters only, forecasting every hierarchy node independently. No
reconciliation, decision simulation or selector (those are Phase 3+). All numbers are on the
**test** split, mean over outer folds and seeds unless stated. Datasets: **D1** = TimeTrack
(7 machines + constructed/measured cluster; cpu, mem, disk; 8 one-day folds; dt ≈ 42.3 s;
leads 1/7/14/43 steps ≈ 42 s/5/10/30 min), **D2** = Alibaba 2018 (220 machines, 2 domains,
cluster; cpu primary, mem secondary; 3 one-day folds; dt = 60 s; leads 1/5/10/30 min).

## 1. Part A changes

**Review decisions applied** (`docs/design/DECISIONS.md`):

- D-013: practical-relevance threshold 5 % relative.
- D-014: D1 CPU kept, labelled *constructed*.
- D-015: D2 memory is a secondary metric.
- D-016: D1 uses 8 one-day folds.
- D-017: the D2 hour-181 event stays in fold 3, with a secondary sensitivity analysis.
- D-018: D1 time zone unknown; timestamps kept naive and labelled UTC.
- D-019: TimeTrack licence Apache 2.0 (Kaggle version 1).

**Phase 1 bug found and fixed (D-020).** The D2 aggregation propagated a single machine's NaN
to every node. `aggregate_nan_safe` fixes it. D2 was rebuilt, re-verified (max identity error
2.7e-12) and its characterisation re-run (D-023: changes ≤ 1–2 %, conclusions unchanged).

**Split amendment (D-021, replaces D-004).**

- Origin and every target lie inside the origin's block. The 512-step context may reach into
  earlier data but never crosses a gap longer than 3× the median interval.
- Embargo is 90 min, at least the maximum lead.
- One common origin set requires the full 512-step context and every lead's target, for all
  series of all metrics.
- Extended leakage tests (i)–(iv) pass.
- Fold reports were regenerated: `timetrack_folds.md`, `alibaba2018_folds.md`.

| Dataset | Folds | Fold-1 train span | Val origins / fold | Test origins / fold |
|---|---:|---:|---|---|
| D1 TimeTrack | 8 | 15.99 d | 1,839–1,888 | 1,822–1,896 |
| D2 Alibaba | 3 | 2.01 d | 1,395–1,410 | 1,410 / 1,395 / **770** (D-022) |

D-022: a 41-minute joint gap at 181.04–181.71 h cuts D2 fold-3 test to 770 origins. You
chose to keep the 512-step context; the hour-181 sensitivity analysis removes only 23 further
origins.

**Pre-registration.** v1.0 frozen and tagged `prereg-v1.0` at commit `58dba0f`, before any
model fit. Phase 2 implementation details within it are logged in D-024.

## 2. Environment

| | |
|---|---|
| Machine | Apple M3, 8 cores, 24 GB, macOS (Darwin 25.6), on power |
| Python | 3.11.14 (uv, `uv.lock`) |
| Libraries | numpy 2.2.6, pandas 2.3.3, scipy 1.17.1, statsforecast 2.1.1, statsmodels 0.15.0, arch 9.0.0, lightgbm 4.7.0, torch 2.15.0, neuralforecast 3.4.0, chronos-forecasting 2.3.2, transformers 5.25.1 |
| Chronos | `amazon/chronos-bolt-small`, pinned revision `772f3d25d38aec6d914c8949dab4462e2d46f5d8` |
| Devices | MPS: DLinear, PatchTST, iTransformer (90 partitions each), Chronos-Bolt (30). CPU: persistence, seasonal naive, ETS, ARIMA, Ridge, LightGBM local/global. |
| MPS → CPU fallbacks | **0**: no non-finite loss on MPS in any partition. |
| Provenance | All 483 partitions were produced from a clean tree (`git_dirty = false`): 453 at `005ff20` and the 30 ARIMA re-runs at `131f12b`/`5be7dce`. Every manifest records config hash, splits/panel hashes, `uv.lock` hash, package versions, device and peak RSS. |

## 3. Runtime: projected vs actual

The projection is the B3 benchmark, corrected after D-025 with all-node measurements of
PatchTST and iTransformer (see `PHASE2_RUNTIME.md` and its addendum). Actual time is the sum
of fit and predict time over the manifests.

| Family | Projected (h) | Actual (h) | Peak RSS (MB) |
|---|---:|---:|---:|
| persistence / seasonal naive | 0.00 | 0.00 | 1,506 |
| ETS | 0.30 | 0.02 | 1,535 |
| ARIMA | 0.57 | 0.29 | 1,355 |
| Ridge | 0.01 | 0.01 | 1,544 |
| LightGBM local | 0.79 | 0.58 | 1,339 |
| LightGBM global | 0.48 | 0.54 | 3,733 |
| DLinear | 1.27 | 0.40 | 2,024 |
| PatchTST (reduced, D-025) | 2.63 | 3.53 | 2,127 |
| iTransformer | 8.30 | **9.64** | 1,585 |
| Chronos-Bolt-small | 2.44 | 2.39 | 1,481 |
| **Total** | **16.8** | **17.4** | |

Wall clock was 17.75 h (2026-12-04 12:15 → 2026-12-05 06:00 UTC), plus 0.3 h for the ARIMA
re-run (D-028). PatchTST ran 34 % above projection and iTransformer 16 % above. The likely cause is that the fold-1
benchmark underestimates how often later folds run the full 2,000 steps. iTransformer
exceeded the 8 h family gate; you accepted this in advance (D-026).

## 4. Hyperparameters chosen on validation

Full table: [`PHASE2_HYPERPARAMS.md`](PHASE2_HYPERPARAMS.md), generated from the manifests.

- **Ridge** chose the **upper grid edge α = 1000 in 23 of 30 partitions**: all D2 partitions,
  all D1 memory partitions, 6 of 8 D1 disk and 3 of 8 D1 CPU. On these data the grid is
  probably too narrow at the top. It is reported, not extended (prereg v1.0 grid).
- **LightGBM** `num_leaves`: local chooses 15 on D2 (6/6) and is split on D1. Global is mixed.
  Early stopping is active: for local LightGBM the median best iteration is about 90 trees, with a maximum of 306.
- **Neural input size**, selected per (fold, seed):
  - D2 CPU: iTransformer always chose 60 min.
  - D1: iTransformer chose 60 min in 68 of 72 partitions.
  - PatchTST and DLinear mostly chose 4 h (PatchTST 50/72 on D1, 15/18 on D2).
- **ETS** is A,N,N for most nodes (D2 cpu 219 of 220); the damped trend wins on a few. ARIMA
  orders vary by node, mostly (p,1,q) with p up to 5. After D-028, 1 node-fold needed an MA
  inversion.

## 5. Accuracy

Test MASE by model × level × lead, as the mean over folds (and seeds ± seed std for neural
models). The scale is the outer-train in-sample naive at the same lead. **Bold** marks the
best model in each column. Level abbreviations: clu = cluster, dom = domain, mac = machine.
Leads are in grid steps. RMSE/RMSSE, MAE and the peak metrics per node are in
`artifacts/eval/phase2_nodes.parquet`.

Figures: `figures/phase2_mase_<dataset>_<metric>.png` (MASE against lead, one panel per
level).

![](figures/phase2_mase_timetrack_cpu.png)
![](figures/phase2_mase_timetrack_mem.png)
![](figures/phase2_mase_timetrack_disk.png)
![](figures/phase2_mase_alibaba2018_cpu.png)
![](figures/phase2_mase_alibaba2018_mem.png)

### Headline (mean over leads)

| Data · metric | Best at top level | Best at machine level | Persistence (top / machine) |
|---|---|---|---|
| D1 cpu (constructed) | iTransformer 0.665 | iTransformer 0.758, LGBM-local 0.761 | 0.933 / 1.030 |
| D1 mem | Chronos-Bolt 0.623 | Chronos-Bolt 0.760 | 0.860 / 1.002 |
| D1 disk | LGBM-global 0.789 | **PatchTST 1.057 ≈ persistence 1.058 ≈ LGBM-local 1.058** | 0.865 / 1.058 |
| D2 cpu | Ridge 0.902 | Ridge 0.864 | 1.049 / 0.998 |
| D2 mem (secondary) | Ridge 0.940 | Ridge 0.965 | 1.074 / 1.039 |

**D1** (one-day folds, about 42 s steps):

- Learned global models (Chronos-Bolt, iTransformer, PatchTST) and LightGBM-local beat
  persistence by roughly 20–35 % at the top level at leads ≥ 7.
- At lead 1 the gains are smaller; LightGBM-local is best at the top level for D1 CPU.
- D1 disk at machine level is effectively unbeatable by persistence (see §8).

**D2:** linear and tree models with lag features (Ridge, LightGBM) lead at every level. Gains
over persistence are about 15–22 % at the top level at leads 10–30, and small at lead 1.

**Seed variability:** the seed std of the fold-mean MASE is at most 3.6 % of the mean
(DLinear).

**Hour-181 sensitivity (D2, prereg §12 (i)):**

- Removing the 23 fold-3 test origins changes the mean test scaled loss by −0.3 % to +0.3 %
  per model and level.
- The model ranking is unchanged: Spearman 1.0, or 0.991 for D2 cpu domain.
- The best model is the same in every metric × level.

#### alibaba2018 · cpu

| model | clu h1 | clu h5 | clu h10 | clu h30 | dom h1 | dom h5 | dom h10 | dom h30 | mac h1 | mac h5 | mac h10 | mac h30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| persistence | 1.021 | 1.064 | 1.078 | 1.033 | 1.003 | 1.044 | 1.059 | 1.026 | 0.974 | 0.999 | 1.016 | 1.002 |
| snaive | 2.781 | 1.503 | 1.342 | 1.116 | 2.615 | 1.474 | 1.323 | 1.114 | 2.273 | 1.414 | 1.290 | 1.121 |
| ets | 1.021 | 1.064 | 1.078 | 1.033 | 1.002 | 1.035 | 1.050 | 1.019 | 0.961 | 0.956 | 0.972 | 0.966 |
| arima | 0.992 | 0.949 | 0.934 | 0.885 | 0.972 | 0.926 | 0.911 | 0.875 | 0.936 | 0.875 | 0.864 | 0.845 |
| ridge | 0.989 | **0.921** | **0.892** | **0.807** | 0.969 | 0.904 | 0.877 | **0.806** | 0.934 | **0.866** | **0.848** | **0.808** |
| lgbm_local | **0.987** | 0.927 | 0.916 | 0.830 | **0.966** | 0.908 | 0.898 | 0.824 | **0.933** | 0.878 | 0.865 | 0.822 |
| lgbm_global | 1.015 | 0.922 | 0.896 | 0.808 | 0.993 | **0.903** | **0.877** | 0.807 | 1.006 | 0.904 | 0.889 | 0.837 |
| dlinear | 1.023±0.005 | 0.939±0.000 | 0.927±0.001 | 0.885±0.001 | 0.994±0.004 | 0.917±0.000 | 0.906±0.001 | 0.875±0.001 | 0.949±0.002 | 0.878±0.001 | 0.869±0.001 | 0.851±0.001 |
| patchtst | 1.005±0.011 | 0.939±0.001 | 0.930±0.003 | 0.884±0.001 | 0.979±0.008 | 0.916±0.001 | 0.909±0.002 | 0.874±0.001 | 0.938±0.005 | 0.873±0.001 | 0.867±0.001 | 0.848±0.001 |
| itransformer | 1.318±0.037 | 0.985±0.007 | 0.952±0.001 | 0.906±0.004 | 1.253±0.036 | 0.958±0.006 | 0.929±0.001 | 0.894±0.006 | 1.149±0.027 | 0.910±0.004 | 0.888±0.001 | 0.866±0.004 |
| chronos_bolt_small | 1.026 | 0.976 | 0.993 | 1.003 | 1.001 | 0.953 | 0.965 | 0.983 | 0.938 | 0.892 | 0.899 | 0.926 |

#### alibaba2018 · mem

| model | clu h1 | clu h5 | clu h10 | clu h30 | dom h1 | dom h5 | dom h10 | dom h30 | mac h1 | mac h5 | mac h10 | mac h30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| persistence | 1.063 | 1.079 | 1.060 | 1.094 | 1.047 | 1.065 | 1.050 | 1.078 | **1.045** | 1.046 | 1.035 | 1.029 |
| ets | 1.063 | 1.133 | 1.140 | 1.161 | 1.047 | 1.068 | 1.055 | 1.082 | 1.046 | 1.047 | 1.036 | 1.029 |
| arima | 1.003 | 0.990 | 0.941 | 0.915 | 0.998 | 0.975 | 0.935 | 0.916 | 1.046 | 0.985 | 0.948 | 0.917 |
| ridge | 0.998 | 0.973 | 0.915 | 0.875 | **0.995** | 0.955 | 0.906 | **0.873** | 1.057 | 0.979 | 0.933 | 0.892 |
| lgbm_local | **0.993** | 0.980 | 0.922 | 0.895 | 0.997 | 0.967 | 0.916 | 0.898 | 1.056 | **0.972** | **0.926** | **0.889** |
| lgbm_global | 1.014 | 0.977 | 0.921 | 0.895 | 1.000 | 0.960 | 0.908 | 0.886 | 1.092 | 1.006 | 0.939 | 0.921 |
| dlinear | 1.129±0.010 | 0.981±0.001 | 0.925±0.001 | 0.901±0.003 | 1.105±0.009 | 0.969±0.001 | 0.920±0.001 | 0.899±0.003 | 1.130±0.009 | 1.007±0.001 | 0.962±0.002 | 0.911±0.000 |
| patchtst | 1.036±0.008 | **0.956±0.008** | **0.899±0.005** | **0.873±0.004** | 1.022±0.007 | **0.945±0.006** | **0.894±0.004** | 0.875±0.003 | 1.067±0.011 | 0.983±0.004 | 0.938±0.006 | 0.895±0.005 |
| itransformer | 1.325±0.019 | 1.015±0.018 | 0.937±0.005 | 0.908±0.002 | 1.281±0.014 | 0.999±0.016 | 0.928±0.004 | 0.910±0.007 | 1.335±0.006 | 1.043±0.012 | 0.968±0.002 | 0.919±0.005 |
| chronos_bolt_small | 1.071 | 0.997 | 0.959 | 0.968 | 1.059 | 0.986 | 0.954 | 0.956 | 1.113 | 0.999 | 0.962 | 0.931 |

#### timetrack · cpu

| model | clu h1 | clu h7 | clu h14 | clu h43 | mac h1 | mac h7 | mac h14 | mac h43 |
|---|---|---|---|---|---|---|---|---|
| persistence | 0.996 | 0.923 | 0.880 | 0.933 | 1.050 | 1.034 | 1.027 | 1.011 |
| ets | 0.996 | 0.923 | 0.880 | 0.933 | 0.929 | 1.001 | 0.951 | 0.882 |
| arima | 0.977 | 0.766 | 0.750 | 0.779 | 0.990 | 0.980 | 0.914 | 0.850 |
| ridge | 0.931 | 0.730 | 0.725 | 0.756 | 0.890 | 0.870 | 0.821 | 0.775 |
| lgbm_local | **0.771** | 0.713 | 0.692 | 0.757 | **0.723** | 0.799 | 0.773 | 0.750 |
| lgbm_global | 0.813 | 0.722 | 0.722 | 0.761 | 0.844 | 0.885 | 0.844 | 0.806 |
| dlinear | 0.955±0.003 | 0.663±0.004 | 0.656±0.004 | 0.672±0.003 | 1.019±0.001 | 0.839±0.001 | 0.776±0.001 | 0.722±0.003 |
| patchtst | 0.871±0.021 | 0.628±0.001 | 0.618±0.002 | 0.627±0.003 | 0.949±0.012 | 0.805±0.004 | 0.746±0.004 | 0.685±0.006 |
| itransformer | 0.882±0.006 | **0.590±0.001** | **0.586±0.001** | **0.601±0.001** | 0.923±0.015 | **0.764±0.007** | **0.701±0.005** | **0.644±0.002** |
| chronos_bolt_small | 0.862 | 0.623 | 0.622 | 0.634 | 0.833 | 0.799 | 0.746 | 0.677 |

#### timetrack · disk

| model | clu h1 | clu h7 | clu h14 | clu h43 | mac h1 | mac h7 | mac h14 | mac h43 |
|---|---|---|---|---|---|---|---|---|
| persistence | 0.877 | 0.873 | 0.846 | 0.863 | **1.004** | 1.044 | 1.066 | 1.117 |
| ets | 0.877 | 0.873 | 0.846 | 0.863 | 1.017 | 1.041 | 1.064 | 1.116 |
| arima | 0.906 | **0.847** | 0.814 | 0.832 | 1.259 | 1.092 | 1.076 | 1.140 |
| ridge | 0.997 | 0.957 | 0.903 | 0.895 | 1.344 | 1.074 | 1.044 | 1.159 |
| lgbm_local | **0.616** | 0.868 | 0.878 | 0.883 | 1.059 | **0.975** | 1.006 | 1.190 |
| lgbm_global | 0.731 | 0.869 | 0.778 | 0.776 | 1.079 | 1.216 | 1.183 | 1.245 |
| dlinear | 0.900±0.013 | 0.934±0.015 | 0.893±0.020 | 0.894±0.023 | 1.122±0.040 | 1.112±0.006 | 1.089±0.009 | 1.205±0.010 |
| patchtst | 0.914±0.008 | 0.898±0.014 | 0.803±0.015 | 0.824±0.018 | 1.131±0.020 | 1.031±0.012 | 0.989±0.007 | 1.078±0.008 |
| itransformer | 1.312±0.040 | 0.943±0.017 | 0.794±0.012 | 0.791±0.004 | 1.979±0.028 | 1.023±0.015 | 0.970±0.006 | 1.045±0.004 |
| chronos_bolt_small | 1.025 | 0.894 | **0.754** | **0.761** | 1.534 | 0.996 | **0.936** | **1.044** |

#### timetrack · mem

| model | clu h1 | clu h7 | clu h14 | clu h43 | mac h1 | mac h7 | mac h14 | mac h43 |
|---|---|---|---|---|---|---|---|---|
| persistence | 0.871 | 0.851 | 0.855 | 0.863 | 0.963 | 1.008 | 1.017 | 1.020 |
| ets | 0.890 | 0.821 | 0.814 | 0.833 | 0.969 | 0.977 | 0.978 | 0.987 |
| arima | 0.894 | 0.716 | 0.701 | 0.714 | 0.983 | 0.823 | 0.798 | 0.817 |
| ridge | 0.895 | 0.716 | 0.694 | 0.722 | 0.982 | 0.768 | 0.741 | 0.762 |
| lgbm_local | 0.838 | 0.691 | 0.680 | 0.719 | **0.862** | 0.755 | 0.725 | 0.759 |
| lgbm_global | 0.908 | 0.770 | 0.749 | 0.777 | 0.949 | 1.369 | 1.275 | 1.602 |
| dlinear | 0.848±0.003 | 0.662±0.003 | 0.645±0.003 | 0.660±0.003 | 0.952±0.003 | 0.758±0.001 | 0.723±0.000 | 0.741±0.001 |
| patchtst | **0.807±0.007** | 0.613±0.004 | 0.597±0.007 | 0.611±0.006 | 0.918±0.005 | 0.724±0.004 | 0.697±0.008 | 0.716±0.003 |
| itransformer | 0.935±0.026 | 0.580±0.010 | 0.569±0.006 | 0.572±0.003 | 1.037±0.027 | **0.682±0.008** | **0.658±0.005** | **0.672±0.006** |
| chronos_bolt_small | 0.821 | **0.577** | **0.539** | **0.554** | 0.926 | 0.721 | 0.683 | 0.710 |

## 6. Coherence residuals of the independent forecasts

The table shows mean |ŷ_parent − Σ ŷ_children| / mean parent level, as a percentage. It is
averaged over parents, folds, seeds and test origins.

- Persistence and seasonal naive are exactly coherent, because the data are coherent.
- Every learned model is incoherent. The size is small for D1 memory/disk and D2 memory (< 0.5 %), moderate for D2 CPU (0.3–2.3 %)
  and large for **D1 CPU (6–14 %)**: there, the constructed cluster series is a weighted sum
  of per-core utilisations, and the independent machine forecasts do not add up to it.
- DLinear and PatchTST are the most coherent learned models. ETS, Ridge and LightGBM are the
  least coherent on D1 CPU.

#### alibaba2018 · cpu

| model | h1 | h5 | h10 | h30 |
|---|---|---|---|---|
| persistence | 0.00% | 0.00% | 0.00% | 0.00% |
| snaive | 0.00% | 0.00% | 0.00% | 0.00% |
| ets | 1.35% | 1.35% | 1.35% | 1.35% |
| arima | 1.06% | 0.86% | 0.77% | 0.76% |
| ridge | 1.01% | 1.17% | 1.26% | 1.56% |
| lgbm_local | 1.16% | 2.25% | 2.57% | 3.06% |
| lgbm_global | 1.23% | 1.61% | 1.73% | 1.89% |
| dlinear | 0.16% | 0.29% | 0.33% | 0.38% |
| patchtst | 0.21% | 0.36% | 0.38% | 0.45% |
| itransformer | 1.57% | 1.16% | 1.14% | 0.97% |
| chronos_bolt_small | 1.12% | 1.53% | 1.93% | 3.07% |

#### alibaba2018 · mem

| model | h1 | h5 | h10 | h30 |
|---|---|---|---|---|
| persistence | 0.00% | 0.00% | 0.00% | 0.00% |
| ets | 0.01% | 0.03% | 0.04% | 0.04% |
| arima | 0.10% | 0.21% | 0.26% | 0.29% |
| ridge | 0.09% | 0.21% | 0.25% | 0.30% |
| lgbm_local | 0.12% | 0.32% | 0.39% | 0.49% |
| lgbm_global | 0.07% | 0.20% | 0.24% | 0.29% |
| dlinear | 0.00% | 0.01% | 0.03% | 0.08% |
| patchtst | 0.03% | 0.12% | 0.17% | 0.24% |
| itransformer | 0.19% | 0.23% | 0.25% | 0.29% |
| chronos_bolt_small | 0.16% | 0.24% | 0.34% | 0.52% |

#### timetrack · cpu

| model | h1 | h7 | h14 | h43 |
|---|---|---|---|---|
| persistence | 0.00% | 0.00% | 0.00% | 0.00% |
| ets | 13.55% | 13.61% | 13.58% | 13.51% |
| arima | 13.02% | 5.85% | 5.45% | 5.58% |
| ridge | 13.93% | 10.76% | 9.20% | 7.62% |
| lgbm_local | 16.14% | 15.83% | 12.06% | 10.97% |
| lgbm_global | 15.52% | 12.37% | 9.45% | 7.86% |
| dlinear | 5.43% | 6.21% | 6.43% | 6.46% |
| patchtst | 5.39% | 6.03% | 6.12% | 6.46% |
| itransformer | 8.62% | 8.70% | 8.98% | 9.15% |
| chronos_bolt_small | 8.26% | 9.26% | 9.87% | 9.68% |

#### timetrack · disk

| model | h1 | h7 | h14 | h43 |
|---|---|---|---|---|
| persistence | 0.00% | 0.00% | 0.00% | 0.00% |
| ets | 0.00% | 0.00% | 0.00% | 0.00% |
| arima | 0.07% | 0.17% | 0.20% | 0.22% |
| ridge | 0.08% | 0.21% | 0.16% | 0.14% |
| lgbm_local | 0.09% | 0.23% | 0.25% | 0.41% |
| lgbm_global | 0.09% | 0.19% | 0.20% | 0.22% |
| dlinear | 0.00% | 0.02% | 0.03% | 0.04% |
| patchtst | 0.01% | 0.09% | 0.12% | 0.12% |
| itransformer | 0.09% | 0.09% | 0.09% | 0.10% |
| chronos_bolt_small | 0.09% | 0.17% | 0.18% | 0.17% |

#### timetrack · mem

| model | h1 | h7 | h14 | h43 |
|---|---|---|---|---|
| persistence | 0.00% | 0.00% | 0.00% | 0.00% |
| ets | 0.12% | 0.12% | 0.12% | 0.12% |
| arima | 0.24% | 0.44% | 0.50% | 0.48% |
| ridge | 0.28% | 0.36% | 0.29% | 0.26% |
| lgbm_local | 0.43% | 0.57% | 0.53% | 0.43% |
| lgbm_global | 0.39% | 0.51% | 0.45% | 0.37% |
| dlinear | 0.01% | 0.08% | 0.08% | 0.09% |
| patchtst | 0.07% | 0.14% | 0.14% | 0.14% |
| itransformer | 0.23% | 0.22% | 0.21% | 0.21% |
| chronos_bolt_small | 0.18% | 0.21% | 0.19% | 0.19% |

## 7. Statistical comparisons (test)

**DM-HLN tests.** Each model is compared with persistence and with the best classical model.
The best classical model is the classical model (persistence, ETS, ARIMA, Ridge, LightGBM
local/global, seasonal naive) with the lowest **validation** MASE per dataset × metric × level
× lead. It is ARIMA in most cells, and ETS or persistence in several D1 disk/mem cells.
Holm correction is applied within each family. A cell is one (level, lead): D1 has 8 cells per
metric (2 levels × 4 leads), D2 has 12 (3 × 4). Counts are significant improvements at
p_Holm < 0.05, with improvements of at least 5 % (D-013) in brackets.

| Model | D1 cpu | D1 mem | D1 disk | D2 cpu | D2 mem |
|---|---|---|---|---|---|
| ETS | 8 (3) | 6 (0) | 7 (0) | 10 (0) | 0 (0) |
| ARIMA | 8 (7) | 6 (6) | 3 (0) | 12 (9) | 11 (10) |
| Ridge | 8 (8) | 6 (6) | 0 (0) | 12 (9) | 11 (10) |
| LightGBM local | 8 (8) | 7 (7) | 3 (3) | 12 (9) | 11 (10) |
| LightGBM global | 8 (8) | 4 (3) | 3 (3) | 9 (9) | 11 (8) |
| DLinear | 8 (6) | 8 (6) | 0 (0) | 10 (9) | 9 (8) |
| PatchTST | 8 (8) | 8 (7) | 2 (1) | 11 (9) | 11 (9) |
| iTransformer | 8 (8) | 6 (6) | 2 (2) | 9 (9) | 8 (8) |
| Chronos-Bolt-small | 8 (8) | 8 (7) | 5 (4) | 8 (7) | 9 (8) |
| Seasonal naive | — | — | — | 0 (0), worse in 10 | — |

*Significant improvements over persistence (wins at p_Holm < 0.05; at least 5 % in brackets).*

Significantly **worse** than persistence:

- D1 disk: DLinear 6, Ridge 5, LightGBM-global 4, iTransformer 3 cells.
- D2 mem: ETS 10 cells (its fitted trend hurts on the flat memory series).
- iTransformer: 3 cells each on D2 cpu and D2 mem, all at lead 1 (+17 % to +29 %).

**Against the best classical model**, learned models improve significantly by at least 5 %
mainly on D1:

| D1 metric | Chronos-Bolt | PatchTST | iTransformer | LightGBM-local | DLinear |
|---|---|---|---|---|---|
| cpu | 8 of 8 | 7 | 7 | 7 | 6 |
| mem | 7 | 7 | 6 | 4 | 6 |

On **D2** almost nothing beats the best classical reference significantly by at least 5 %:
LightGBM-global 2 of 12 and Ridge 2 of 12 cells on D2 CPU, nothing on D2 memory.

**MCS at 10 %** per dataset × metric × level × lead (block length = Politis–White, floored at
the maximum lead; D1 43–264, D2 30–40; test origins pooled over folds: D1 14,866, D2 3,575):

#### alibaba2018 · cpu

| level | lead | MCS (10 %) | block |
|---|---|---|---|
| cluster | 1 | arima, ridge, lgbm_local | 30 |
| cluster | 5 | ridge, lgbm_local, lgbm_global, dlinear, patchtst | 30 |
| cluster | 10 | ridge, lgbm_global | 30 |
| cluster | 30 | ridge, lgbm_global | 38 |
| domain | 1 | arima, ridge, lgbm_local, lgbm_global, patchtst | 30 |
| domain | 5 | ridge, lgbm_local, lgbm_global, dlinear, patchtst | 30 |
| domain | 10 | ridge, lgbm_global, dlinear, patchtst | 30 |
| domain | 30 | ridge, lgbm_global | 39 |
| machine | 1 | arima, ridge, lgbm_local, patchtst, chronos_bolt_small | 31 |
| machine | 5 | ridge, patchtst | 30 |
| machine | 10 | ridge | 34 |
| machine | 30 | ridge | 40 |

#### alibaba2018 · mem

| level | lead | MCS (10 %) | block |
|---|---|---|---|
| cluster | 1 | arima, ridge, lgbm_local | 30 |
| cluster | 5 | ridge, lgbm_local, lgbm_global, patchtst | 30 |
| cluster | 10 | ridge, lgbm_local, patchtst | 30 |
| cluster | 30 | arima, ridge, lgbm_local, lgbm_global, dlinear, patchtst | 30 |
| domain | 1 | arima, ridge, lgbm_local, lgbm_global | 30 |
| domain | 5 | ridge, lgbm_global, patchtst | 30 |
| domain | 10 | ridge, patchtst | 30 |
| domain | 30 | ridge, lgbm_global, dlinear, patchtst | 30 |
| machine | 1 | persistence, arima | 30 |
| machine | 5 | lgbm_local | 30 |
| machine | 10 | lgbm_local | 30 |
| machine | 30 | ridge, lgbm_local, dlinear, patchtst | 30 |

#### timetrack · cpu

| level | lead | MCS (10 %) | block |
|---|---|---|---|
| cluster | 1 | lgbm_local | 43 |
| cluster | 7 | itransformer | 43 |
| cluster | 14 | itransformer | 43 |
| cluster | 43 | itransformer | 43 |
| machine | 1 | lgbm_local | 264 |
| machine | 7 | lgbm_local, itransformer, chronos_bolt_small | 252 |
| machine | 14 | itransformer | 174 |
| machine | 43 | itransformer | 170 |

#### timetrack · disk

| level | lead | MCS (10 %) | block |
|---|---|---|---|
| cluster | 1 | lgbm_local | 51 |
| cluster | 7 | arima, lgbm_local, lgbm_global | 43 |
| cluster | 14 | lgbm_global, itransformer, chronos_bolt_small | 167 |
| cluster | 43 | lgbm_global, itransformer, chronos_bolt_small | 174 |
| machine | 1 | persistence | 194 |
| machine | 7 | arima, lgbm_local, itransformer, chronos_bolt_small | 199 |
| machine | 14 | chronos_bolt_small | 209 |
| machine | 43 | itransformer, chronos_bolt_small | 180 |

#### timetrack · mem

| level | lead | MCS (10 %) | block |
|---|---|---|---|
| cluster | 1 | patchtst | 43 |
| cluster | 7 | itransformer, chronos_bolt_small | 50 |
| cluster | 14 | chronos_bolt_small | 43 |
| cluster | 43 | chronos_bolt_small | 43 |
| machine | 1 | lgbm_local | 43 |
| machine | 7 | itransformer | 50 |
| machine | 14 | itransformer | 43 |
| machine | 43 | itransformer | 49 |

MCS membership across cells (count of (level, lead) cells):

| Model | D2 cpu (12) | D2 mem (12) | D1 cpu (8) | D1 mem (8) | D1 disk (8) |
|---|---|---|---|---|---|
| Ridge | 12 | 9 | 0 | 0 | 0 |
| LightGBM local | 5 | 8 | 3 | 1 | 3 |
| LightGBM global | 7 | 5 | 0 | 0 | 3 |
| PatchTST | 6 | 7 | 0 | 1 | 0 |
| iTransformer | 0 | 0 | 6 | 4 | 4 |
| Chronos-Bolt | 1 | 0 | 1 | 3 | 5 |
| ARIMA | 3 | 4 | 0 | 0 | 2 |
| DLinear | 3 | 3 | 0 | 0 | 0 |
| Persistence | 0 | 1 | 0 | 0 | 1 |


## 8. Sanity review (C4)

Each check flags cells; each flag was traced through the configuration and the data path.

**Genuine bug found, fixed and re-run (D-028).**

- **What happened.** ARIMA on D1 CPU `machine03`, fold 2, gave test MASE ≈ 1e56.
  statsforecast returned a non-invertible MA(1) (θ = −1.0063), and the wrapper's
  fixed-coefficient CSS residual filter grew exponentially over the long history. The B2
  test (match statsforecast at end of training) missed it because statsforecast forecasts
  with a Kalman filter.
- **Fix.** Non-invertible MA polynomials are replaced by the observationally equivalent
  invertible representation (roots → reciprocals), as R `arima` does. A unit test was added.
- **Re-run.** All 30 ARIMA partitions were re-run; only that node-fold changed (its lead-1
  test MAE is now 0.22 against persistence 0.28).

**Other defects fixed (no change to any forecast).**

- **D-027.** D2 memory `m_3603` is constant at 4.0 in every observed minute, so its naive
  scale is 0 and MASE/RMSSE are undefined. MCS failed on the resulting non-finite losses. As
  you decided, zero-scale nodes are excluded from scaled metrics only; this affects 384 node
  rows, all of them this one machine.
- **Evaluation cache.** The cache was keyed only on the partition config hash, so a forced
  re-run would have reused stale metrics. It now also keys on the manifest finish time.
- **CI.** CI had been failing since the runtime-benchmark commit because the macOS runner
  lacks `libomp` for LightGBM. The workflow now installs it, and CI passes.

**Flags that are findings, not bugs.**

1. **More than 25 % worse than persistence at lead 1.**
   - *Seasonal naive on D2 CPU* (+133–173 %): expected; it repeats yesterday's minute.
   - *iTransformer on D2 cpu/mem* (+17–29 %, worst at cluster) and *on D1 disk*: the
     multivariate 220-channel model has a weak one-step-ahead forecast and improves sharply by
     lead 5. The configuration is the pre-registered one; validation MASE shows the same
     pattern.
   - *D1 disk machine level: ARIMA, Ridge, Chronos-Bolt and iTransformer* (+25–97 %). D1
     disk changes in rare large jumps between quiet minutes:
     - mean |Δ| exceeds the median |Δ| by 1–2 orders of magnitude;
     - `machine06` is unchanged in 61 % of minutes;
     - persistence is exact at lead 1 in 11 % of test origins.

     Models that smooth add error in quiet minutes. At the q95 threshold every model has
     F1 ≈ 0.92 at machine level, because exceedances persist.
2. **Neural seed CV above 10 %.** This occurs in 8 of 792 fold × level × lead cells. All are
   on D1 disk/cpu, in folds 2–3, at cluster level or lead 1, with CV up to 19.7 % (PatchTST,
   D1 disk cluster, lead 1, fold 3). After averaging over folds, the seed std is ≤ 3.6 % of
   the mean everywhere.
3. **Chronos-Bolt markedly worse than persistence.** This happens only at lead 1 on D1 disk
   (cluster +17 %, machine +53 %; mechanism as in 1) and on D2 memory machines (+7 %).
   Elsewhere Chronos-Bolt is among the best on D1 and close to persistence on D2.
4. **Global LightGBM much worse than local.**
   - *D1 memory, machine level: 1.299 vs 0.775.* This is driven by `machine06` (4.36 vs
     0.75), whose naive MAE is 1.5e-4 of its mean level, against 5e-3 to 4e-2 for the other
     machines. The pre-registered scaling (divide by the outer-train mean |level|) makes this
     machine's dynamics about 100× smaller than the others' in the pooled model.
   - *D2 CPU*: the median machine is unaffected (global/local MASE ratio 1.00). A tail of
     near-constant machines is affected (`m_2929` 3.7×, `m_1618` 2.6×).

   This is a limitation of mean-level scaling for global models, not a bug. The
   scale-equivariance test passes. A level-free scale (for example the naive MAE) would avoid
   it, but that would be a design change for Phase 3 to consider, not something to apply
   here.

**Further observations.**

- ETS is numerically equal to persistence at every aggregate node: the fitted α ≈ 1, and
  forecasts agree within 1e-3 relative. At machine level ETS differs.
- The reduced PatchTST (D-025) lost 5–7 % validation MAE on D1 fold 1 against the
  library-default size. Every D1 run had its best checkpoint at the 2,000-step cap, so it is
  undertrained under the pre-registered budget.
- Ridge's preference for α at the grid edge is noted in §4.

## 9. Deviations and open questions

**Deviations from the Phase 2 prompt and from prereg v1.0.** Every one is logged in
`DECISIONS.md` and was decided by you where marked.

| ID | Deviation | Decided by |
|---|---|---|
| D-024 | Implementation details within prereg §6, recorded before any full run: neural input size selected per (fold, seed); own training loop over neuralforecast modules; ETS/ARIMA forecast by fixed-parameter state filtering. | Logged before runs |
| D-025 | Runtime gate exceeded (≈ 44 h; PatchTST ≈ 30 h). **Option B**: PatchTST reduced to hidden 64, 2 layers, 8 heads, linear hidden 128, 256 windows per step, under the prereg "forced size reduction is logged" clause. | You |
| D-026 | iTransformer measured at ≈ 8.3 h projected (9.6 h actual), above the 8 h family gate; accepted without a design change. | You |
| D-027 | Zero-scale nodes excluded from MASE/RMSSE/DM/MCS (D2 mem `m_3603`); prereg silent on zero scales. | You |
| D-028 | ARIMA invertible-MA fix (bug fix). | Bug fix, logged |

The pre-registered fold-wise and seed-wise sensitivity results are stored in
`phase2_nodes.parquet` (per fold and seed); the hour-181 result is in §5. Nothing else
deviates.

**Open questions for Phase 3.**

1. **Ridge α grid.** α = 1000 is chosen in 23 of 30 partitions. Should Phase 3 base
   forecasts extend the grid (a prereg amendment), or keep v1.0 and report the result?
2. **Global-model scaling.** The mean-level scaling hurts near-constant machines (D1 mem
   `machine06`, a D2 tail). Should global LightGBM keep it as pre-registered?
3. **D1 disk.** Persistence is essentially unbeaten at machine level. It is a natural
   contrast case for the decision layer, much as D2 memory is.
4. **Coherence.** D1 CPU's independent forecasts are incoherent by 6–14 %. Reconciliation will
   matter most there, so it is the strongest Phase 3 test case.
5. **Reduced PatchTST.** It is undertrained at the step cap; this should be stated as a
   limitation in the paper.

## 10. Tests, CI and commit

- **Tests.** Local: all unit and property tests pass (`uv run pytest`), including future
  invariance for every wrapper, persistence reproducing the Phase 1 MAE, ETS/ARIMA equivalence
  with statsforecast, MA inversion, zero-scale exclusion, leakage tests (i)–(iv), store
  completeness and DM/Holm/MCS. `ruff check` and `ruff format --check` are clean.
- **CI.** GitHub Actions (ubuntu + macOS) passes after the libomp fix; neural, Chronos and data
  tests skip there without the `dl` extra and data.
- **Forecast store.** 483 of 483 partitions, 271,488,144 rows, all present
  (`PHASE2_STORE_CHECK.md`).
- **Evaluation outputs** (`$DA_DATA_ROOT/artifacts/eval/`): `phase2_nodes.parquet`,
  `phase2_coherence.parquet`, `phase2_origin_loss.parquet`, `phase2_mase_table.parquet`,
  `phase2_dm.parquet`, `phase2_mcs.parquet`.
- **Commit.** This report is committed with the evaluation code on `main`; the commit hash is
  in `git log` for this file. The forecasts and evaluation were produced at `005ff20` (runs),
  `131f12b`/`5be7dce` (ARIMA re-run, evaluation).

Phase 2 stops here. Phase 3 has not been started.
