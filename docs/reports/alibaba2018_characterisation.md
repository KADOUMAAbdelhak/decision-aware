# alibaba2018 — data characterisation (NOT results)

All numbers are **data characterisation** on the fold-1 outer-train span (1970-01-02 20:50:40 → 1970-01-04 20:59:40 UTC, 2.01 d), which is contained in every fold's training data. Persistence / seasonal-naive errors are used only to (i) check lead-to-step conversion, (ii) set the practical-relevance threshold, (iii) confirm or reject daily seasonality.

Grid step 60 s; leads (steps): {'native': 1, '300s': 5, '600s': 10, '1800s': 30}; daily lag = 1440 steps.

## Summary per metric × level

| metric   | level   |   n_series |   share_zero_median |   resets_total |   acf_daily_median |   acf_native_median |   acf_300s_median |   acf_600s_median |   acf_1800s_median |
|:---------|:--------|-----------:|--------------------:|---------------:|-------------------:|--------------------:|------------------:|------------------:|-------------------:|
| cpu      | cluster |          1 |                   0 |             10 |          0.732603  |            0.938697 |          0.795796 |          0.733359 |           0.643209 |
| cpu      | domain  |         14 |                   0 |            101 |          0.701691  |            0.929332 |          0.781364 |          0.717704 |           0.63136  |
| cpu      | machine |        205 |                   0 |           6902 |          0.577028  |            0.890568 |          0.712215 |          0.647654 |           0.548363 |
| mem      | cluster |          1 |                   0 |             18 |          0.0695421 |            0.955408 |          0.687561 |          0.530907 |           0.412546 |
| mem      | domain  |         14 |                   0 |            298 |          0.168443  |            0.954525 |          0.716906 |          0.583965 |           0.447578 |
| mem      | machine |        205 |                   0 |           6642 |          0.0466527 |            0.95632  |          0.780934 |          0.677965 |           0.510748 |

## Naive error scale (persistence MAE / mean level, median over series)

| metric   | level   |   relMAE_native |   relMAE_300s |   relMAE_600s |   relMAE_1800s |
|:---------|:--------|----------------:|--------------:|--------------:|---------------:|
| cpu      | cluster |          0.0639 |        0.1193 |        0.1374 |         0.1646 |
| cpu      | domain  |          0.071  |        0.1263 |        0.146  |         0.1706 |
| cpu      | machine |          0.1    |        0.1677 |        0.1859 |         0.212  |
| mem      | cluster |          0.0054 |        0.0142 |        0.0177 |         0.0206 |
| mem      | domain  |          0.0061 |        0.0155 |        0.0189 |         0.0221 |
| mem      | machine |          0.0087 |        0.0199 |        0.0245 |         0.0304 |

## Seasonal naive (daily) vs persistence — MAE ratio (median over series)

| metric   | level   |   snaive_ratio_native |   snaive_ratio_300s |   snaive_ratio_600s |   snaive_ratio_1800s |
|:---------|:--------|----------------------:|--------------------:|--------------------:|---------------------:|
| cpu      | cluster |                 2.212 |               1.165 |               1.03  |                0.877 |
| cpu      | domain  |                 2.109 |               1.172 |               1.033 |                0.902 |
| cpu      | machine |                 2.067 |               1.222 |               1.098 |                0.963 |
| mem      | cluster |                 5.154 |               1.944 |               1.503 |                1.273 |
| mem      | domain  |                 4.492 |               1.799 |               1.406 |                1.187 |
| mem      | machine |                 5.081 |               2.215 |               1.76  |                1.384 |

## Stationarity (longest segment; ADF + KPSS)

| metric   | level   | st_summary                               |   n |
|:---------|:--------|:-----------------------------------------|----:|
| cpu      | cluster | trend/difference-stationary or ambiguous |   1 |
| cpu      | domain  | stationary                               |   4 |
| cpu      | domain  | trend/difference-stationary or ambiguous |  10 |
| cpu      | machine | non-stationary                           |   8 |
| cpu      | machine | stationary                               |  71 |
| cpu      | machine | trend/difference-stationary or ambiguous | 126 |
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
| cpu      | machine |                  2 |          0.046 |
| mem      | cluster |                  2 |          0.046 |
| mem      | domain  |                  2 |          0.043 |
| mem      | machine |                  2 |          0.074 |

## Per-series table

Full table: `processed/alibaba2018/characterisation.parquet` (not committed). Aggregate levels:

| metric   | level   | node    |    d_mean |     d_p95 |   d_share_zero |   r_n_resets |   acf_daily |   pers_mae_native |   pers_mae_300s |   pers_mae_600s |   pers_mae_1800s | st_summary                               |
|:---------|:--------|:--------|----------:|----------:|---------------:|-------------:|------------:|------------------:|----------------:|----------------:|-----------------:|:-----------------------------------------|
| cpu      | cluster | cluster |  7424.5   | 10705.7   |              0 |           10 |      0.7326 |          474.363  |        885.709  |       1020.17   |        1221.78   | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_105 |   282.824 |   397.92  |              0 |            4 |      0.6832 |           20.3763 |         35.8389 |         41.2456 |          48.4467 | stationary                               |
| cpu      | domain  | fd1_107 |   201.66  |   286.504 |              0 |           10 |      0.7025 |           14.0676 |         25.3702 |         28.6685 |          33.9237 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_114 |   280.243 |   419.84  |              0 |            7 |      0.6969 |           21.4977 |         38.5125 |         43.6654 |          51.4858 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_176 |   315.54  |   457.064 |              0 |            6 |      0.6884 |           22.0448 |         39.4202 |         46.1125 |          53.6286 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_183 |   324.465 |   460.45  |              0 |            6 |      0.6921 |           22.3665 |         39.4168 |         44.7015 |          52.9707 | stationary                               |
| cpu      | domain  | fd1_186 |   288.537 |   434.389 |              0 |            8 |      0.7311 |           23.0379 |         40.5894 |         46.4859 |          56.4094 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_233 |   215.737 |   320.083 |              0 |           10 |      0.6669 |           18.1163 |         31.6164 |         35.5947 |          41.0829 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_26  |  1371.38  |  1943.56  |              0 |           10 |      0.734  |           85.1    |        156.45   |        179.748  |         215.807  | stationary                               |
| cpu      | domain  | fd1_271 |   197.318 |   310.288 |              0 |            5 |      0.6852 |           17.7011 |         30.7742 |         35.5712 |          41.3915 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_3   |   779.482 |  1224     |              0 |            9 |      0.7051 |           65.8556 |        120.253  |        136.957  |         161.665  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_36  |   439.988 |   669.821 |              0 |           10 |      0.7008 |           34.9045 |         61.941  |         69.9829 |          83.6682 | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_51  |  1745.75  |  2432.4   |              0 |            6 |      0.7376 |          103.344  |        189.817  |        218.137  |         259.692  | stationary                               |
| cpu      | domain  | fd1_64  |   628.539 |   904.118 |              0 |            5 |      0.7361 |           41.9679 |         74.1598 |         84.8621 |         101.265  | trend/difference-stationary or ambiguous |
| cpu      | domain  | fd1_72  |   353.036 |   506.013 |              0 |            5 |      0.7128 |           24.0208 |         43.6574 |         50.8823 |          58.7328 | trend/difference-stationary or ambiguous |
| mem      | cluster | cluster | 18265     | 18985     |              0 |           18 |      0.0695 |           98.5097 |        259.5    |        323.717  |         376.922  | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_105 |   627.388 |   658.667 |              0 |           21 |      0.154  |            4.2436 |         10.6201 |         13.5501 |          16.2798 | stationary                               |
| mem      | domain  | fd1_107 |   454.567 |   474.333 |              0 |           22 |      0.0855 |            3.0433 |          7.562  |          9.4714 |          11.0736 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_114 |   721.096 |   750.798 |              0 |           20 |      0.292  |            4.4655 |         10.9787 |         13.3613 |          15.8697 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_176 |   717.961 |   750.167 |              0 |           20 |      0.2669 |            4.7323 |         11.5917 |         14.4765 |          16.9703 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_183 |   815.032 |   844.833 |              0 |           24 |      0.3002 |            4.4939 |         11.4602 |         14.1891 |          16.4835 | stationary                               |
| mem      | domain  | fd1_186 |   914.38  |   946.5   |              0 |           24 |     -0.1301 |            4.5632 |         11.3443 |         13.7267 |          16.2198 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_233 |   541.657 |   566.608 |              0 |           22 |      0.1671 |            3.5598 |          8.8672 |         10.8464 |          12.8451 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_26  |  3092.73  |  3205.64  |              0 |           18 |      0.1698 |           17.853  |         46.1504 |         57.3054 |          66.7228 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_271 |   546.323 |   570     |              0 |           25 |      0.3408 |            3.4335 |          8.6141 |         10.6238 |          12.8133 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_3   |  2267.93  |  2423.11  |              0 |           21 |     -0.6191 |           13.8156 |         35.4445 |         42.9735 |          50.1509 | non-stationary                           |
| mem      | domain  | fd1_36  |  1336.51  |  1385.67  |              0 |           27 |     -0.0462 |            7.0822 |         17.9439 |         22.1503 |          25.3939 | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_51  |  3983.84  |  4130.67  |              0 |           15 |      0.354  |           21.5133 |         56.4893 |         71.5846 |          84.0438 | stationary                               |
| mem      | domain  | fd1_64  |  1438.03  |  1504.44  |              0 |           21 |     -0.0542 |            8.6674 |         22.0303 |         27.0826 |          31.526  | trend/difference-stationary or ambiguous |
| mem      | domain  | fd1_72  |   807.525 |   845.108 |              0 |           18 |      0.3302 |            5.0401 |         13.0128 |         16.1948 |          19.1532 | trend/difference-stationary or ambiguous |

![cpu top](figures/alibaba2018_cpu_top.png)

![mem top](figures/alibaba2018_mem_top.png)

![ACF](figures/alibaba2018_acf.png)
