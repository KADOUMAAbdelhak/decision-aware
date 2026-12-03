# Alibaba v2018 — hierarchy (machine → failure domain → cluster)

## Failure-domain structure (machine_meta)

```json
{
  "fd1": {
    "cardinality": 292,
    "null_machines": 0,
    "machines_per_domain": {
      "count": 292.0,
      "mean": 13.82,
      "std": 11.89,
      "min": 1.0,
      "25%": 7.0,
      "50%": 9.0,
      "75%": 16.0,
      "max": 47.0
    },
    "domains_ge5": 254,
    "stable_over_time": true
  },
  "fd2": {
    "cardinality": 20,
    "null_machines": 0,
    "machines_per_domain": {
      "count": 20.0,
      "mean": 201.7,
      "std": 23.42,
      "min": 165.0,
      "25%": 182.0,
      "50%": 200.0,
      "75%": 217.5,
      "max": 244.0
    },
    "domains_ge5": 20,
    "stable_over_time": true
  },
  "fd1_in_fd2": false,
  "fd2_in_fd1": false,
  "n_fd1_spanning_several_fd2": 198,
  "n_fd2_spanning_several_fd1": 20
}
```

## Selection

```json
{
  "rules": {
    "status": "single status value 'USING' over all meta records",
    "domain_stable": "single failure-domain value over all meta records",
    "min_coverage": 0.99,
    "no_gap_gt": "no run of > 2 empty 60-s grid bins (gap > 3 x grid dt) inside the period, including period start/end",
    "period_rule": "post-outage window with near-complete cluster-wide reporting (D-008)",
    "domain_field": "fd1",
    "min_machines_per_domain": 5,
    "seed": 20261203,
    "target": [
      200,
      500
    ],
    "stop_rule": "add whole domains in seeded random order (skip a domain that would exceed the max) until the bottom count reaches the min target"
  },
  "counts": {
    "machines_meta": 4034,
    "machines_with_usage_in_period": 4022,
    "status_stable_using": 4021,
    "domain_stable": 4022,
    "coverage_ge_min": 3893,
    "no_gap_gt_3dt": 3533,
    "eligible": 3533
  },
  "eligible_domains": 245,
  "n_domains_selected": 14,
  "n_machines_selected": 205,
  "domain_sizes_selected": {
    "3": 27,
    "105": 7,
    "176": 8,
    "107": 5,
    "271": 6,
    "72": 9,
    "64": 16,
    "36": 15,
    "183": 9,
    "51": 44,
    "186": 11,
    "114": 8,
    "26": 34,
    "233": 6
  },
  "grid_dt": 60.0,
  "period": [
    161440.0,
    691190.0
  ],
  "n_grid": 8830
}
```

## Identity verification (constructed hierarchy; guards alignment bugs)

Aggregates are constructed as S·bottoms, so the identity holds by construction; the check recomputes it from the stored panel. Tolerance 1e-6 in native units.

| metric   | level   |   nodes |   n_timestamps |   max_abs |   max_rel | all_pass   |
|:---------|:--------|--------:|---------------:|----------:|----------:|:-----------|
| cpu      | cluster |       1 |           8737 |  7.28e-12 |  1.12e-15 | True       |
| cpu      | domain  |      14 |           8737 |  9.09e-13 |  5.89e-16 | True       |
| mem      | cluster |       1 |           8737 |  2.18e-11 |  1.15e-15 | True       |
| mem      | domain  |      14 |           8737 |  1.82e-12 |  4.51e-16 | True       |

Independent alignment check (domain values recomputed directly from raw `machine_usage` rows by SQL at 500 random grid points, complete bins only): 13994 comparisons, max |error| = 2.27e-12.
