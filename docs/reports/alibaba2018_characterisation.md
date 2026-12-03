# alibaba2018 — data characterisation (NOT results)

All numbers are **data characterisation** on the fold-1 outer-train span (1970-01-02 20:50:40 → 1970-01-04 20:59:40 UTC, 2.01 d), which is contained in every fold's training data. Persistence / seasonal-naive errors are used only to (i) check lead-to-step conversion, (ii) set the practical-relevance threshold, (iii) confirm or reject daily seasonality.

Grid step 60 s; leads (steps): {'native': 1, '300s': 5, '600s': 10, '1800s': 30}; daily lag = 1440 steps.

## Summary per metric × level

| metric   | level   |   n_series |   share_zero_median |   resets_total |   acf_daily_median |   acf_native_median |   acf_300s_median |   acf_600s_median |   acf_1800s_median |
|:---------|:--------|-----------:|--------------------:|---------------:|-------------------:|--------------------:|------------------:|------------------:|-------------------:|
| cpu      | cluster |          1 |                   0 |             10 |          0.732603  |            0.938697 |          0.795796 |          0.733359 |           0.643209 |
| cpu      | domain  |         14 |                   0 |            106 |          0.698966  |            0.931432 |          0.781225 |          0.717907 |           0.628408 |
| cpu      | machine |        205 |                   0 |           7026 |          0.574907  |            0.891266 |          0.714661 |          0.648564 |           0.548624 |
| mem      | cluster |          1 |                   0 |             18 |          0.0695421 |            0.955408 |          0.687561 |          0.530907 |           0.412546 |
| mem      | domain  |         14 |                   0 |            296 |          0.160132  |            0.953283 |          0.715894 |          0.580625 |           0.443554 |
| mem      | machine |        205 |                   0 |           6658 |          0.045937  |            0.954013 |          0.777454 |          0.675705 |           0.509508 |

## Naive error scale (persistence MAE / mean level, median over series)

| metric   | level   |   relMAE_native |   relMAE_300s |   relMAE_600s |   relMAE_1800s |
|:---------|:--------|----------------:|--------------:|--------------:|---------------:|
| cpu      | cluster |          0.0639 |        0.1193 |        0.1374 |         0.1646 |
| cpu      | domain  |          0.0709 |        0.126  |        0.1454 |         0.1702 |
| cpu      | machine |          0.1004 |        0.1677 |        0.1853 |         0.2121 |
| mem      | cluster |          0.0054 |        0.0142 |        0.0177 |         0.0206 |
| mem      | domain  |          0.0061 |        0.0155 |        0.0189 |         0.022  |
| mem      | machine |          0.0087 |        0.0199 |        0.0245 |         0.0304 |

## Seasonal naive (daily) vs persistence — MAE ratio (median over series)

| metric   | level   |   snaive_ratio_native |   snaive_ratio_300s |   snaive_ratio_600s |   snaive_ratio_1800s |
|:---------|:--------|----------------------:|--------------------:|--------------------:|---------------------:|
| cpu      | cluster |                 2.212 |               1.165 |               1.03  |                0.877 |
| cpu      | domain  |                 2.112 |               1.176 |               1.039 |                0.905 |
| cpu      | machine |                 2.082 |               1.228 |               1.1   |                0.967 |
| mem      | cluster |                 5.154 |               1.944 |               1.503 |                1.273 |
| mem      | domain  |                 4.551 |               1.824 |               1.422 |                1.191 |
| mem      | machine |                 5.098 |               2.22  |               1.764 |                1.375 |

## Stationarity (longest segment; ADF + KPSS)

| metric   | level   | st_summary                               |   n |
|:---------|:--------|:-----------------------------------------|----:|
| cpu      | cluster | trend/difference-stationary or ambiguous |   1 |
| cpu      | domain  | stationary                               |   3 |
| cpu      | domain  | trend/difference-stationary or ambiguous |  11 |
| cpu      | machine | non-stationary                           |   8 |
| cpu      | machine | stationary                               |  65 |
| cpu      | machine | trend/difference-stationary or ambiguous | 132 |
| mem      | cluster | trend/difference-stationary or ambiguous |   1 |
| mem      | domain  | non-stationary                           |   1 |
| mem      | domain  | stationary                               |   3 |
| mem      | domain  | trend/difference-stationary or ambiguous |  10 |
| mem      | machine | non-stationary                           |  19 |
| mem      | machine | stationary                               |  66 |
| mem      | machine | trend/difference-stationary or ambiguous | 119 |

## Between-day variability of daily persistence MAE (longest lead)

| metric   | level   |   n_days_daily_mae |   daily_mae_cv |
|:---------|:--------|-------------------:|---------------:|
| cpu      | cluster |                  2 |          0.032 |
| cpu      | domain  |                  2 |          0.028 |
| cpu      | machine |                  2 |          0.049 |
| mem      | cluster |                  2 |          0.046 |
| mem      | domain  |                  2 |          0.045 |
| mem      | machine |                  2 |          0.073 |

## Per-series table

Full table: `processed/alibaba2018/characterisation.parquet` (not committed). Aggregate levels:

| metric   | level   | node    |    d_mean |     d_p95 |   d_share_zero |   r_n_resets |   acf_daily |   pers_mae_native |   pers_mae_300s |   pers_mae_600s |   pers_mae_1800s | st_summary                               |
|:---------|:--------|:--------|----------:|----------:|---------------:|-------------:|------------:|------------------:|----------------:|----------------:|-----------------:|:-----------------------------------------|
| cpu      | cluster | cluster |  7424.5   | 10705.7   |              0 |           10 |      0.7326 |          474.363  |        885.709  |       1020.17   |        1221.78   | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_105 |   283.156 |   397.92  |              0 |            4 |      0.6862 |           20.3856 |         35.8004 |         41.087  |          48.4264 | stationary                               |
| cpu      | domain  | fd1_107 |   201.946 |   286.822 |              0 |           10 |      0.7033 |           14.0356 |         25.3626 |         28.6368 |          33.8745 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_114 |   280.67  |   420     |              0 |            7 |      0.6933 |           21.4729 |         38.5494 |         43.6218 |          51.4227 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_176 |   316.022 |   457.421 |              0 |            6 |      0.6838 |           22.0449 |         39.4381 |         46.0264 |          53.5294 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_183 |   324.827 |   460.64  |              0 |            7 |      0.6917 |           22.3803 |         39.4516 |         44.6496 |          52.8802 | stationary                               |
| cpu      | domain  | fd1_186 |   288.994 |   434.4   |              0 |            9 |      0.7267 |           23.0391 |         40.6336 |         46.4417 |          56.4788 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_233 |   215.915 |   320.152 |              0 |           10 |      0.6654 |           18.1381 |         31.6571 |         35.4969 |          40.9689 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_26  |  1372.9   |  1944.13  |              0 |           10 |      0.7325 |           85.1359 |        156.417  |        179.385  |         215.483  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_271 |   197.68  |   310.488 |              0 |            6 |      0.6835 |           17.7346 |         30.7968 |         35.5358 |          41.3543 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_3   |   780.575 |  1224.12  |              0 |           10 |      0.7003 |           65.9685 |        120.382  |        136.673  |         161.446  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_36  |   440.292 |   669.862 |              0 |           11 |      0.6976 |           34.9693 |         61.7916 |         69.7314 |          83.484  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_51  |  1747.21  |  2433.45  |              0 |            6 |      0.735  |          103.211  |        189.757  |        217.797  |         259.212  | stationary                               |
| cpu      | domain  | fd1_64  |   629.352 |   904.637 |              0 |            5 |      0.7339 |           41.9744 |         74.1795 |         84.6273 |         101.273  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_72  |   353.546 |   506.434 |              0 |            5 |      0.7102 |           24.0686 |         43.7315 |         50.7735 |          58.6933 | trend/difference-stationary or ambiguous |
| mem      | cluster | cluster | 18265     | 18985     |              0 |           18 |      0.0695 |           98.5097 |        259.5    |        323.717  |         376.922  | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_105 |   627.409 |   658.667 |              0 |           21 |      0.1524 |            4.2434 |         10.6059 |         13.5614 |          16.2752 | stationary                               |
| mem      | domain  | fd1_107 |   454.566 |   474.333 |              0 |           22 |      0.0753 |            3.0446 |          7.5668 |          9.499  |          11.0901 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_114 |   721.072 |   750.707 |              0 |           20 |      0.279  |            4.4674 |         10.99   |         13.3844 |          15.8561 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_176 |   718.006 |   750.167 |              0 |           14 |      0.2614 |            4.7343 |         11.6208 |         14.4919 |          16.9794 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_183 |   815.031 |   844.833 |              0 |           25 |      0.296  |            4.5016 |         11.4814 |         14.2026 |          16.5105 | stationary                               |
| mem      | domain  | fd1_186 |   914.297 |   946.5   |              0 |           25 |     -0.1412 |            4.5774 |         11.3575 |         13.771  |          16.2653 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_233 |   541.639 |   566.5   |              0 |           22 |      0.1573 |            3.5651 |          8.858  |         10.8653 |          12.8639 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_26  |  3092.66  |  3205.44  |              0 |           18 |      0.163  |           17.8683 |         46.1862 |         57.3441 |          66.7261 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_271 |   546.317 |   569.925 |              0 |           26 |      0.3317 |            3.4311 |          8.6102 |         10.6396 |          12.7848 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_3   |  2267.71  |  2423.01  |              0 |           22 |     -0.6262 |           13.8216 |         35.4679 |         42.9943 |          50.1095 | non-stationary                           |
| mem      | domain  | fd1_36  |  1336.46  |  1385.9   |              0 |           27 |     -0.0583 |            7.0805 |         17.9403 |         22.1674 |          25.4262 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_51  |  3983.83  |  4130.76  |              0 |           15 |      0.3483 |           21.4944 |         56.5462 |         71.7765 |          84.0962 | stationary                               |
| mem      | domain  | fd1_64  |  1438     |  1504.3   |              0 |           21 |     -0.0584 |            8.6594 |         22.0677 |         27.1658 |          31.5372 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_72  |   807.512 |   845     |              0 |           18 |      0.3258 |            5.0342 |         12.9947 |         16.1959 |          19.1451 | trend/difference-stationary or ambiguous |

![cpu top](figures/alibaba2018_cpu_top.png)

![mem top](figures/alibaba2018_mem_top.png)

![ACF](figures/alibaba2018_acf.png)
