# timetrack — data characterisation (NOT results)

All numbers are **data characterisation** on the fold-1 outer-train span (2024-06-24 13:37:06 → 2024-07-14 13:26:57 UTC, 19.99 d), which is contained in every fold's training data. Persistence / seasonal-naive errors are used only to (i) check lead-to-step conversion, (ii) set the practical-relevance threshold, (iii) confirm or reject daily seasonality.

Grid step 42.2852 s; leads (steps): {'native': 1, '300s': 7, '600s': 14, '1800s': 43}; daily lag = 2043 steps.

## Summary per metric × level

| metric   | level   |   n_series |   share_zero_median |   resets_total |   acf_daily_median |   acf_native_median |   acf_300s_median |   acf_600s_median |   acf_1800s_median |
|:---------|:--------|-----------:|--------------------:|---------------:|-------------------:|--------------------:|------------------:|------------------:|-------------------:|
| cpu      | cluster |          1 |                   0 |           1104 |          0.064861  |            0.705371 |          0.142355 |          0.108173 |          0.118667  |
| cpu      | machine |          7 |                   0 |           8491 |          0.064318  |            0.584674 |          0.275335 |          0.188965 |          0.0732779 |
| disk     | cluster |          1 |                   0 |           2274 |         -0.0777964 |            0.996541 |          0.988343 |          0.979018 |          0.959802  |
| disk     | machine |          7 |                   0 |          23471 |          0.737923  |            0.999053 |          0.995106 |          0.992696 |          0.989767  |
| mem      | cluster |          1 |                   0 |           1751 |          0.23044   |            0.710252 |          0.351355 |          0.284636 |          0.296233  |
| mem      | machine |          7 |                   0 |          12105 |          0.370304  |            0.941547 |          0.769418 |          0.744536 |          0.75159   |

## Naive error scale (persistence MAE / mean level, median over series)

| metric   | level   |   relMAE_native |   relMAE_300s |   relMAE_600s |   relMAE_1800s |
|:---------|:--------|----------------:|--------------:|--------------:|---------------:|
| cpu      | cluster |          0.3337 |        0.5454 |        0.5649 |         0.5941 |
| cpu      | machine |          0.3121 |        0.3128 |        0.3455 |         0.4231 |
| disk     | cluster |          0.0018 |        0.0036 |        0.0051 |         0.0068 |
| disk     | machine |          0.0003 |        0.0009 |        0.0009 |         0.0012 |
| mem      | cluster |          0.0088 |        0.0187 |        0.0199 |         0.0199 |
| mem      | machine |          0.0113 |        0.0254 |        0.0277 |         0.0271 |

## Seasonal naive (daily) vs persistence — MAE ratio (median over series)

| metric   | level   |   snaive_ratio_native |   snaive_ratio_300s |   snaive_ratio_600s |   snaive_ratio_1800s |
|:---------|:--------|----------------------:|--------------------:|--------------------:|---------------------:|
| cpu      | cluster |                 1.898 |               1.189 |               1.144 |                1.082 |
| cpu      | machine |                 1.877 |               1.239 |               1.105 |                1.038 |
| disk     | cluster |                47.961 |              24.318 |              16.914 |               12.572 |
| disk     | machine |                55.349 |              19.586 |              14.851 |               13.213 |
| mem      | cluster |                 2.94  |               1.373 |               1.286 |                1.277 |
| mem      | machine |                 3.023 |               1.601 |               1.468 |                1.505 |

## Stationarity (longest segment; ADF + KPSS)

| metric   | level   | st_summary                               |   n |
|:---------|:--------|:-----------------------------------------|----:|
| cpu      | cluster | trend/difference-stationary or ambiguous |   1 |
| cpu      | machine | stationary                               |   3 |
| cpu      | machine | trend/difference-stationary or ambiguous |   4 |
| disk     | cluster | non-stationary                           |   1 |
| disk     | machine | non-stationary                           |   7 |
| mem      | cluster | trend/difference-stationary or ambiguous |   1 |
| mem      | machine | non-stationary                           |   3 |
| mem      | machine | trend/difference-stationary or ambiguous |   4 |

## Between-day variability of daily persistence MAE (longest lead)

| metric   | level   |   n_days_daily_mae |   daily_mae_cv |
|:---------|:--------|-------------------:|---------------:|
| cpu      | cluster |                 14 |          0.301 |
| cpu      | machine |                 14 |          0.347 |
| disk     | cluster |                 14 |          0.435 |
| disk     | machine |                 14 |          0.443 |
| mem      | cluster |                 14 |          0.318 |
| mem      | machine |                 14 |          0.195 |

## Per-series table

Full table: `processed/timetrack/characterisation.parquet` (not committed). Aggregate levels:

| metric   | level   | node    |      d_mean |        d_p95 |   d_share_zero |   r_n_resets |   acf_daily |   pers_mae_native |   pers_mae_300s |   pers_mae_600s |   pers_mae_1800s | st_summary                               |
|:---------|:--------|:--------|------------:|-------------:|---------------:|-------------:|------------:|------------------:|----------------:|----------------:|-----------------:|:-----------------------------------------|
| cpu      | cluster | cluster | 8.7756      | 19.407       |              0 |         1104 |      0.0649 |       2.9284      |     4.7866      |     4.9575      |      5.2136      | trend/difference-stationary or ambiguous |
| disk     | cluster | cluster | 8.52185e+11 |  9.56409e+11 |              0 |         2274 |     -0.0778 |       1.51984e+09 |     3.02828e+09 |     4.31739e+09 |      5.80099e+09 | non-stationary                           |
| mem      | cluster | cluster | 1.19306e+11 |  1.28996e+11 |              0 |         1751 |      0.2304 |       1.04625e+09 |     2.22802e+09 |     2.37411e+09 |      2.37775e+09 | trend/difference-stationary or ambiguous |

![cpu top](figures/timetrack_cpu_top.png)

![disk top](figures/timetrack_disk_top.png)

![mem top](figures/timetrack_mem_top.png)

![ACF](figures/timetrack_acf.png)
