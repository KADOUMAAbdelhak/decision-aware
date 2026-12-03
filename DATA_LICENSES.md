# Data licences

**This repository does not redistribute any dataset.** Users must download the data
themselves from the original sources and accept the original terms.

| ID | Dataset | Source | Terms |
|---|---|---|---|
| D1 | TimeTrack — OpenAirInterface CI/CD cluster telemetry | Kaggle: <https://www.kaggle.com/datasets/abdelghanimeliani/open-air-interface-cicd-timeseries-dataset>; paper: Meliani et al., IEEE ICC 2025 | **Apache License 2.0** (Kaggle dataset version 1, as reported by the Kaggle API at download time on 2026-12-03; recorded in `raw/timetrack/timetrack_MANIFEST.json`) |
| D2 | Alibaba Cluster Trace v2018 (`machine_meta`, `machine_usage` only) | <https://github.com/alibaba/clusterdata/tree/master/cluster-trace-v2018> | Terms in the clusterdata repository README/licence; users must cite the trace as requested there |

Only derived, aggregate statistics (reports, small figures) are committed here.

## Dataset notes

* **D1 time zone.** The TimeTrack CSV timestamps carry no time zone and the dataset does not
  state one. They are kept naive and labelled UTC throughout. No time-of-day features are used
  for D1 and daily seasonality was rejected for D1 in Phase 1, so the zone does not affect any
  model or result (D-018).
* **D1 CPU aggregate** is *constructed* (Σ c_i·CU_i/100); D1 memory and disk aggregates are
  *measured* cluster series (D-014). D2 aggregates are all constructed.
