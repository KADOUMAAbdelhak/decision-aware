# Phase 1 gate report — data, hierarchies, splits

Study: *Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry*.
Date: 2026-12-03. Scope: Phase 0 (scaffold, pre-registration draft) and Phase 1 (data
acquisition, timeline audit, hierarchies, splits, naive diagnostics). **No forecasting model,
reconciliation method or decision simulation was implemented or run.** The only forecasts
computed are persistence / seasonal-naive *data characterisation* on fold-1 outer-train spans.

Detailed reports: [timetrack_timeline_audit](timetrack_timeline_audit.md) ·
[timetrack_hierarchy](timetrack_hierarchy.md) · [timetrack_folds](timetrack_folds.md) ·
[timetrack_characterisation](timetrack_characterisation.md) ·
[alibaba2018_timeline_audit](alibaba2018_timeline_audit.md) ·
[alibaba2018_hierarchy](alibaba2018_hierarchy.md) · [alibaba2018_folds](alibaba2018_folds.md) ·
[alibaba2018_characterisation](alibaba2018_characterisation.md) ·
[decision log](../design/DECISIONS.md) · [pre-registration v0.9](../design/PREREGISTRATION.md).

---

## 1. Environment and data root

| Item | Value |
|---|---|
| Machine | MacBook Air, Apple M3, 8 cores (4P + 4E), 24 GB RAM, fanless |
| OS | macOS 26.6.2 (25G83) |
| Python | 3.11.14 (Homebrew) managed by uv 0.13.10; `uv.lock` committed; extras installed: `stats`, `kaggle`; `dl` declared, not installed |
| Repository | `~/decision-aware` (internal disk; ≈ 10 GB free) |
| Data root | `DA_DATA_ROOT=/Volumes/SAMSUNG/decision-aware-data` — external USB SSD, **APFS**, ≈ 700 GiB free |
| Layout | `raw/ interim/ processed/ artifacts/manifests/ reports/` (+ uv cache on the SSD) |

All claim-generating commands ran on a clean git tree (manifests in
[`manifests/`](manifests/)).

## 2. Manifests summary

| Dataset | Source / version | Files | Size | SHA-256 |
|---|---|---|---|---|
| D1 TimeTrack | Kaggle `abdelghanimeliani/open-air-interface-cicd-timeseries-dataset`, **version 1** (API), licence **Apache 2.0**, last updated 2025-02-13; downloaded 2026-12-03 15:57 UTC | zip → 6 CSV | zip 72,994,560 B; CSV 423.0 MB | zip `07af55b9…1de164`; per-file hashes in [timetrack_MANIFEST.json](timetrack_MANIFEST.json) |
| D2 Alibaba v2018 | `aliopentrace.oss-cn-beijing.aliyuncs.com/v2018Traces` (links from `fetchData.sh` in alibaba/clusterdata); only `machine_meta`, `machine_usage` | 2 tar.gz | 92,432 B; 1,774,523,160 B | match the **published** SHA-256 (`b5b1b786…`, `3e6ee87f…`) — [alibaba2018_MANIFEST.json](alibaba2018_MANIFEST.json) |

Ingested Parquet: TimeTrack 6 tables × 41,362 rows (network RTT 41,356); Alibaba
`machine_usage` 246,934,820 rows (1.39 GB Parquet; extracted CSV 9.0 GB kept on the SSD),
`machine_meta` 17,592 rows. Header typo `machie02 FD` → `machine02 FD` (D-010).

## 3. Timeline audit highlights

### D1 TimeTrack
* 2024-06-24 13:37:06 → 2024-07-19 16:27:05 (timestamps without zone, treated as UTC);
  41,362 records; strictly monotonic; 0 duplicates; all files share timestamps (network file: subset).
* Interval: median **42.29 s**, p01–p99 42.21–42.39 s, max 420,871 s. Near-regular with jitter, not
  an exact grid → records placed on a 42.29-s grid by cumulative rounding (D-011), no resampling.
* Gaps > 3× median (126.9 s): **2** — 5.5 min (28 Jun 06:32 → 06:38) and a **116.9 h outage
  (28 Jun 13:10 → 3 Jul 10:05)**.
* Retained segments: 3.71 d (7,569 records), 6.54 h (558), **16.27 d (33,235)**.
* Missingness: memory/disk series complete; machine CU 75–117 missing records each;
  `machine05 CF` entirely missing (not used); per-core columns ≤ 0.3 % missing.
* Units verified: memory/disk in bytes (all integer multiples of 4096); CU/CF in % (CU + CF = 100
  at the median row); per-core used/free in %; other rate units are undocumented (not used).

### D2 Alibaba v2018
* 0 → 691,190 s since trace start (8.00 d; no absolute date); exact **10-s** native grid
  (99.48 % of steps = 10 s, 0 duplicates, 1 decreasing same-machine step in raw order).
* All 4,034 machines have `cpu_num = 96`, `mem_size = 100` (normalised); 1 machine
  `IMPORT_INSTALLING` throughout; fd1/fd2 stable per machine.
* Hours 0–39: only ~2,200–3,000 of 4,023 machines report (no machine ≥ 90 % covered);
  **cluster-wide outage ≈ 39.3–44.5 h**; from 44.84 h near-complete reporting, with a
  mass short-gap event at ≈ 180.6–181.8 h.
* Every machine has gaps > 30 s (median 65 over the trace, 24 inside the post-outage window;
  typical max 130 s) → the pre-declared rule selected **0 machines at 10 s** (stopped and asked; D-008).
* Author decision: period = post-outage window **[161,440 s, 691,190 s] = 6.13 d**, grid **60 s**
  (mean over interval), 8,830 grid points; jointly observed for all 205 selected machines: 8,737
  (98.9 %).
* Aggregates are constructed from bottoms (no independent cluster/domain series) — recorded as a
  limitation in the pre-registration.

## 4. Hierarchies

### D1 TimeTrack — identity verification (raw timestamps, tolerance 1e-6 in native units)

| Identity | n timestamps | max abs | mean abs | max rel | exact |
|---|---:|---:|---:|---:|:--:|
| `cluster UM` = Σ machine UM (bytes) | 41,362 | 0 | 0 | 0 | yes |
| `cluster AM` = Σ machine AM | 41,362 | 0 | 0 | 0 | yes |
| `cluster UD` = Σ machine UD (disk used, bytes) | 41,362 | 0 | 0 | 0 | yes |
| `cluster Available disk` = Σ machine FD | 41,362 | 0 | 0 | 0 | yes |
| CPU panel (constructed cluster; alignment guard) | 40,738 | 1.8e-15 | 4e-19 | 2.9e-16 | yes |

**Core-count finding — hypothesis CONFIRMED on counts, identity PARTIAL.**
(a) Per-core columns per host: acamas 36, bellerophon 48, dedale 36, demophon 36, pegase 20,
perse 36, phaedra 24 (total 236). The host → machine mapping (acamas→01 … phaedra→07) was derived
by matching per-core means to machine CU over all 7! assignments (mean error 0.18 pp on the chosen
pairs vs 3.71 pp off-diagonal). Hence c = **(36, 48, 36, 36, 20, 36, 24)** for machine01–07, as
hypothesised. The dataset's own `totalCpuCoresmachine05/07` columns report 24/20, i.e. the 05/07
labels in those columns are swapped relative to the telemetry identifiers. (I did not check the
dataset paper's resource table; the swap is established against the in-file core-count columns.)
(b) Mean of per-core utilisation vs machine CU: exact (≤ 1e-6) on only 51–52 % of timestamps per
host; mean |error| 0.017–0.39 pp, p99 0.1–5.8 pp, max up to 79 pp; no lag (±2 records) explains the
rest → **approximate, not exact**. (c) The weighted-sum identity against a cluster CPU series
**could not be tested: TimeTrack has no cluster-level CPU utilisation column.** The CPU cluster level
is therefore constructed (Σ c_i·CU_i/100, busy cores).

**Network: excluded.** Best bond0 = Σ member-interface subsets reach relative L1 error 2e-6 to
2e-4 but are exact within 1e-6 on only 38–99.8 % of timestamps per host/direction, and there is
no cluster network series.

| D1 hierarchy | Levels (nodes) | Bottom | Top |
|---|---|---|---|
| mem | cluster (1) → machine (7) | machine UM, bytes | measured `cluster UM` |
| disk | cluster (1) → machine (7) | machine UD, bytes | measured `cluster UD` |
| cpu | cluster (1) → machine (7) | c_i·CU_i/100, busy cores | constructed |

### D2 Alibaba v2018
* `failure_domain_1`: 292 domains (median 9 machines, 254 with ≥ 5). `failure_domain_2`: 20 domains
  (165–244 machines). **Neither nests in the other** (198 fd1 domains span several fd2; 21 fd2 span
  several fd1); both are stable over time. 26 machines have ≥ 1 meta record with empty fd2.
  fd1 is the level giving 10–40 groups of ≥ 5 machines → hierarchy **machine → fd1 → cluster**.
* Eligibility (D-008 rules): 4,022 machines with usage in period → 3,893 with ≥ 99 % coverage →
  **3,533 eligible** (also no run of ≥ 3 empty 60-s bins, stable `USING`); 245 eligible fd1 domains
  with ≥ 5 eligible machines.
* Selection (seed 20261203, whole domains in random order until ≥ 200): **14 domains, 205
  machines** (domain sizes 5–44). Levels: cluster 1, domain 14, machine 205 (220 series per metric).
* Metrics: CPU busy cores = 96·util/100; memory = 100·util/100 normalised units (constant weights
  → weighted and unweighted aggregation differ only by scale).
* Identities (constructed; guard): max abs 2.2e-11 (max rel 1.2e-15) over 8,737 timestamps.
  Independent recomputation of domain values directly from raw rows via SQL at 500 random grid
  points: 13,994 comparisons, max |error| 2.3e-12.

## 5. Leads and folds

| Dataset | dt | native | ≈5 min | ≈10 min | ≈30 min | context | embargo |
|---|---|---:|---:|---:|---:|---|---|
| D1 TimeTrack | 42.29 s | 1 (42 s) | 7 (4.9 min) | 14 (9.9 min) | 43 (30.3 min) | 85 (60 min) | 128 (90 min) |
| D2 Alibaba | 60 s (grid) | 1 (1 min) | 5 | 10 | 30 | 60 (60 min) | 90 (90 min) |

| Dataset | Fold | Train (end) | Train days | Validation | Test | Origins train / val / test |
|---|---:|---|---:|---|---|---|
| D1 | 1 | → 2024-07-14 13:26 | 19.99 | 07-14 14:57 → 07-15 14:56 | 07-15 16:27 → 07-16 16:26 | 28,269 / 1,812 / 1,762 |
| D1 | 2 | → 2024-07-15 13:26 | 20.99 | 07-15 14:57 → 07-16 14:56 | 07-16 16:27 → 07-17 16:26 | 30,188 / 1,768 / 1,799 |
| D1 | 3 | → 2024-07-16 13:26 | 21.99 | 07-16 14:57 → 07-17 14:56 | 07-17 16:27 → 07-18 16:26 | 32,076 / 1,797 / 1,748 |
| D1 | 4 | → 2024-07-17 13:26 | 22.99 | 07-17 14:57 → 07-18 14:56 | 07-18 16:27 → 07-19 16:26 | 33,982 / 1,760 / 1,738 |
| D2 | 1 | → day 4 20:59 | 2.01 | d4 22:30 → d5 22:29 | d6 00:00 → d6 23:59 | 2,711 / 1,336 / 1,351 |
| D2 | 2 | → day 5 20:59 | 3.01 | d5 22:30 → d6 22:29 | d7 00:00 → d7 23:59 | 4,136 / 1,351 / 1,336 |
| D2 | 3 | → day 6 20:59 | 4.01 | d6 22:30 → d7 22:29 | d8 00:00 → d8 23:59 | 5,576 / 1,336 / 1,163 |

(D2 days are relative: "d6" = 1970-01-06 on the anchored axis.) Origin counts are identical for
every lead and every series (one common origin set per dataset across all metrics, D-004). D1
training spans include the 3.7-d pre-outage segment. Exact timestamps, origin indices and counts:
`processed/<dataset>/splits.json`. All leakage checks pass at construction time.

## 6. Characterisation highlights (fold-1 outer-train only; not results)

* **Daily seasonality** (proposed rule: median ACF(1 d) ≥ 0.3 and daily seasonal naive ≤
  persistence at ≈30 min): confirmed only for **D2 CPU** (ACF 0.58 machine / 0.70 domain / 0.73
  cluster; snaive/persistence MAE ratio at 30 min 0.88–0.96). Rejected for D2 memory (ACF
  0.05–0.17; ratio 1.19–1.38) and for all D1 metrics (CPU ACF 0.06; memory 0.23–0.37 with ratio
  1.28–1.51; disk ratio > 12).
* **Naive error scale** (persistence MAE / mean level, median series, native → 30 min):
  D1 CPU 0.31–0.42 (machine), 0.33–0.59 (cluster) — very noisy CI/CD load; D1 memory 0.011–0.027;
  D1 disk 0.0003–0.007. D2 CPU 0.10–0.21 (machine), 0.064–0.16 (cluster); D2 memory 0.009–0.030.
  Aggregates are easier than machines at every lead for D2 and for D1 memory/disk, but **D1 CPU
  cluster is relatively harder than machines beyond 1 step**.
* **Resets** (drops > 5× median |step|): frequent in all series (e.g. D1 disk machines median
  2,720 over 20 d, D2 CPU machines 6,902 in total). For disk/memory the median |step| is tiny, so
  the 5× threshold flags ordinary moves; the count is a weak reset indicator for level series.
* **Stationarity**: D1 disk non-stationary at every node; most other series "trend/difference-
  stationary or ambiguous" (ADF and KPSS disagree).
* **Between-day CV of daily persistence MAE** (30-min lead): D1 0.20–0.44 (14 days); D2
  0.03–0.07 (2 days only).
* **Proposed practical-relevance threshold: 5 % relative** for both datasets (see §7).

Figures: `figures/{timetrack,alibaba2018}_*_top.png`, `figures/*_acf.png`.

## 7. TBD-P1 items (proposals in PREREGISTRATION v0.9 §15)

| Item | Proposed value | Justification |
|---|---|---|
| D1 hierarchies (§3) | mem, disk (measured cluster, exact); CPU busy cores (constructed); no network | Identities 0 B error; no cluster CPU/network series |
| D2 hierarchy (§3) | machine → fd1 → cluster; 205 / 14 / 1; 60-s grid; post-outage window | Pre-declared rule selected 0 machines at 10 s (D-008) |
| Lead steps (§4) | D1 {1, 7, 14, 43}; D2 {1, 5, 10, 30} | round(target / dt) |
| Folds/blocks/context (§5) | D1 4 folds, D2 3 folds; 1-d test and validation; 60-min context; 90-min embargo | D2 has 6.13 usable days (D-009) |
| Seasonal naive (§6) | D2 CPU only | Only series meeting ACF ≥ 0.3 and snaive ≤ persistence |
| Bootstrap block length (§11) | Politis–White on validation loss differentials, ≥ max lead | Requires fitted models; fixed in Phase 3 before test results |
| Practical relevance (§11) | 5 % relative effect | Naive-error noise; paired differences are less noisy than level CVs |

## 8. Deviations from the prompt and open questions

Deviations (all logged in DECISIONS.md):
1. **D2 grid 60 s instead of the native 10 s**, period restricted to the post-outage window, gap rule
   applied on the 60-s grid (D-008); **3 folds instead of ≥ 4** for D2 (D-009) — both your decisions.
   As a consequence the "1 native step" lead is 60 s on D2.
2. **D1 CPU cluster is constructed**, not measured — step (c) of the core-count test was impossible.
3. **Task order**: lead conversion uses dt only; diagnostics run after splits so they can be
   restricted to the fold-1 outer-train span (D-006).
4. **Strict origin rule**: windows must lie inside their own block; one common origin set per
   dataset across all metrics (D-004).
5. `dev` tools are a PEP 735 dependency group rather than an optional extra (D-003); a `kaggle`
   extra was added. Kaggle credentials used the v2 client's `credentials.json` (OAuth), not
   `kaggle.json`.

Open questions:
1. **Practical-relevance threshold**: accept a common 5 %, or set it per dataset (e.g. D1 ≈ 10 %
   given its noisy CPU)?
2. **D1 CPU**: keep the constructed-cluster CPU hierarchy (it still tests coherence across machine
   and cluster forecasts but cannot show measurement-level incoherence), or drop CPU on D1?
3. **D2 memory** is a normalised unit and nearly flat at the cluster level (persistence error
   0.5–2 % of level). Keep it as the second D2 metric?
4. **D1 folds**: data would allow up to 16 one-day folds; keep the pre-declared 4, or use more
   (e.g. 8) for more test origins?
5. **D2 hour-181 event** (mass short gaps) falls in fold-3 test (test origin share 0.81); keep as is
   (it is real data) or document as a stress period?
6. TimeTrack timestamps have no zone; UTC assumed. Do you know the collection time zone?

## 9. Tests, CI and commit

* `uv run pytest`: **32 passed** (unit + hypothesis property tests: manifest hashing, timeline
  audit, gap segmentation, summing matrices for 2 and 3 levels, identity pass on exact sums and
  failure on a perturbed fixture, synthetic core-count derivation, fold rules, leakage detection,
  injected-gap property tests, TimeTrack grid placement). `ruff check` and `ruff format --check`
  clean.
* CI (GitHub Actions, ubuntu-latest + macos-latest; synthetic fixtures only): green on the
  latest completed runs. One earlier macOS job was **cancelled** by the runner queue (not a test failure).
* Git commit: the commit that adds this report (see `git log -1`); Phase 2 has **not** been started.
