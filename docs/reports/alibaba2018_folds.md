# alibaba2018 — outer folds (origin rule v1.0, D-021)

Grid step dt = 60 s; leads (steps) = {'native': 1, '300s': 5, '600s': 10, '1800s': 30}; embargo = 90 steps (90.0 min) ≥ max lead.
Origin rule: origin and all targets inside the block; context of **512 steps (8.53 h)** may extend into earlier data (earlier blocks, embargo) but must lie in the same gap segment as the targets; every lead's target observed for all series of all metrics. Feature context of the lag models: 60 steps (60.0 min).
Requested folds 3, max feasible 3. Origin counts are identical for every lead, every hierarchy series, every metric and every model (common origin set).

**Fold-1 training span: 2.01 days** (1970-01-02T20:50 → 1970-01-04T20:59).

|   fold | train                               |   train_span_d | val                                 | test                                |   origins_train |   origins_val |   origins_test |   test_origin_share |   sens_excl_val |   sens_excl_test |
|-------:|:------------------------------------|---------------:|:------------------------------------|:------------------------------------|----------------:|--------------:|---------------:|--------------------:|----------------:|-----------------:|
|      1 | 1970-01-02T20:50 → 1970-01-04T20:59 |           2.01 | 1970-01-04T22:30 → 1970-01-05T22:29 | 1970-01-06T00:00 → 1970-01-06T23:59 |            2259 |          1395 |           1410 |               0.979 |               0 |                0 |
|      2 | 1970-01-02T20:50 → 1970-01-05T20:59 |           3.01 | 1970-01-05T22:30 → 1970-01-06T22:29 | 1970-01-07T00:00 → 1970-01-07T23:59 |            3684 |          1410 |           1395 |               0.969 |               0 |                0 |
|      3 | 1970-01-02T20:50 → 1970-01-06T20:59 |           4.01 | 1970-01-06T22:30 → 1970-01-07T22:29 | 1970-01-08T00:00 → 1970-01-08T23:59 |            5124 |          1395 |            770 |               0.535 |               0 |               23 |

## Comparison with the Phase 1 rule (D-004: whole window inside the block, context 60 steps)

| fold | Phase 1 val | Phase 1 test | v1.0 val | v1.0 test |
|---:|---:|---:|---:|---:|
| 1 | 1336 | 1351 | 1395 | 1410 |
| 2 | 1351 | 1336 | 1410 | 1395 |
| 3 | 1336 | 1163 | 1395 | 770 |

Phase 1 folds are not comparable one-to-one where the number of folds changed (fold k of a different layout covers different days).
