# timetrack — outer folds (origin rule v1.0, D-021)

Grid step dt = 42.2852 s; leads (steps) = {'native': 1, '300s': 7, '600s': 14, '1800s': 43}; embargo = 128 steps (90.2 min) ≥ max lead.
Origin rule: origin and all targets inside the block; context of **512 steps (6.01 h)** may extend into earlier data (earlier blocks, embargo) but must lie in the same gap segment as the targets; every lead's target observed for all series of all metrics. Feature context of the lag models: 85 steps (59.9 min).
Requested folds 8, max feasible 16. Origin counts are identical for every lead, every hierarchy series, every metric and every model (common origin set).

**Fold-1 training span: 15.99 days** (2024-06-24T13:37 → 2024-07-10T13:27).

|   fold | train                               |   train_span_d | val                                 | test                                |   origins_train |   origins_val |   origins_test |   test_origin_share |
|-------:|:------------------------------------|---------------:|:------------------------------------|:------------------------------------|----------------:|--------------:|---------------:|--------------------:|
|      1 | 2024-06-24T13:37 → 2024-07-10T13:27 |          15.99 | 2024-07-10T14:58 → 2024-07-11T14:57 | 2024-07-11T16:28 → 2024-07-12T16:27 |           19504 |          1841 |           1896 |               0.928 |
|      2 | 2024-06-24T13:37 → 2024-07-11T13:27 |          16.99 | 2024-07-11T14:58 → 2024-07-12T14:57 | 2024-07-12T16:28 → 2024-07-13T16:27 |           21406 |          1887 |           1848 |               0.905 |
|      3 | 2024-06-24T13:37 → 2024-07-12T13:27 |          17.99 | 2024-07-12T14:58 → 2024-07-13T14:57 | 2024-07-13T16:28 → 2024-07-14T16:27 |           23315 |          1852 |           1867 |               0.914 |
|      4 | 2024-06-24T13:37 → 2024-07-13T13:27 |          18.99 | 2024-07-13T14:58 → 2024-07-14T14:57 | 2024-07-14T16:28 → 2024-07-15T16:27 |           25203 |          1868 |           1887 |               0.924 |
|      5 | 2024-06-24T13:37 → 2024-07-14T13:26 |          19.99 | 2024-07-14T14:57 → 2024-07-15T14:56 | 2024-07-15T16:27 → 2024-07-16T16:26 |           27124 |          1888 |           1841 |               0.901 |
|      6 | 2024-06-24T13:37 → 2024-07-15T13:26 |          20.99 | 2024-07-15T14:57 → 2024-07-16T14:56 | 2024-07-16T16:27 → 2024-07-17T16:26 |           29043 |          1841 |           1873 |               0.917 |
|      7 | 2024-06-24T13:37 → 2024-07-16T13:26 |          21.99 | 2024-07-16T14:57 → 2024-07-17T14:56 | 2024-07-17T16:27 → 2024-07-18T16:26 |           30931 |          1872 |           1832 |               0.897 |
|      8 | 2024-06-24T13:37 → 2024-07-17T13:26 |          22.99 | 2024-07-17T14:57 → 2024-07-18T14:56 | 2024-07-18T16:27 → 2024-07-19T16:26 |           32837 |          1839 |           1822 |               0.892 |

## Comparison with the Phase 1 rule (D-004: whole window inside the block, context 85 steps)

| fold | Phase 1 val | Phase 1 test | v1.0 val | v1.0 test |
|---:|---:|---:|---:|---:|
| 1 | 1812 | 1762 | 1841 | 1896 |
| 2 | 1768 | 1799 | 1887 | 1848 |
| 3 | 1797 | 1748 | 1852 | 1867 |
| 4 | 1760 | 1738 | 1868 | 1887 |
| 5 | — | — | 1888 | 1841 |
| 6 | — | — | 1841 | 1873 |
| 7 | — | — | 1872 | 1832 |
| 8 | — | — | 1839 | 1822 |

Phase 1 folds are not comparable one-to-one where the number of folds changed (fold k of a different layout covers different days).
