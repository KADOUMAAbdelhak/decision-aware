# Deviation and decision log (public summary)

One line per logged decision about the data, protocol, code or analyses, in the order taken,
with the date. Pre-registration amendments are tagged `prereg-v1.1` to `prereg-v1.3`; the
changelog in [`PREREGISTRATION.md`](PREREGISTRATION.md) has their full text. Decisions that
concern only the wording of manuscripts (D-050 to D-057 and the manuscript entries of D-058) are
not listed. Post hoc analyses (D-058, D-058b) are descriptive and change no confirmatory result.

| ID | Date | Decision |
|---|---|---|
| D-001 | 2026-12-03 | Data root on external SSD `SAMSUNG` (APFS) at `<SSD>/decision-aware-data`; code/venv/repo on internal disk (`~/decision-aware`) |
| D-002 | 2026-12-03 | uv cache on the SSD (`UV_CACHE_DIR`), venv internal |
| D-003 | 2026-12-03 | `dev` tools declared as a PEP 735 `[dependency-groups]` group (installed by default by `uv sync`); `stats`, `dl`, `kaggle` as optional extras |
| D-004 | 2026-12-03 | Origin validity is strict: an origin's whole window `[i−context+1, i+max_lead]` must lie inside its own block (train/val/test) and inside one gap segment; … |
| D-005 | 2026-12-03 | Gap rule on the grid: a run of ≥ 3 consecutive missing grid points (i.e. step > 3× dt) starts a new segment; runs of ≤ 2 stay inside the segment (inputs may … |
| D-006 | 2026-12-03 | Lead conversion: steps = round(target_seconds / dt), ≥ 1; done from dt alone (not from naive errors) |
| D-007 | 2026-12-03 | Alibaba Parquet keeps raw CSV row order (DuckDB `preserve_insertion_order=true`) so raw-order monotonicity can be audited |
| D-008 | 2026-12-03 | OPEN — awaiting author. Alibaba audit contradicts the pre-declared inclusion rule at the native grid |
| D-009 | 2026-12-03 | Author decision: Alibaba 3 outer folds × 1-day test, 1-day validation, context 60 min, embargo 90 min, min initial train 2 d |
| D-010 | 2026-12-03 | TimeTrack ingest: header typo `machie02 FD` renamed to `machine02 FD`; timestamps (no zone in source) parsed as naive and treated as UTC; raw row order kept |
| D-011 | 2026-12-03 | TimeTrack grid: no resampling |
| D-012 | 2026-12-03 | TimeTrack hierarchies: memory used (bytes; measured `cluster UM`), disk used (bytes; measured `cluster UD`), CPU busy cores c_i·CU_i/100 with constructed … |
| D-013 | 2026-12-03 | Phase 1 review: practical-relevance threshold = 5 % relative effect, common to both datasets and to accuracy and decision-cost comparisons |
| D-014 | 2026-12-03 | Phase 1 review: keep D1 CPU; label it everywhere as a constructed cluster series (busy cores = Σ c_i·CU_i/100, the quantity a cluster autoscaler computes) |
| D-015 | 2026-12-03 | Phase 1 review: D2 memory kept as a secondary metric (contrast case: flat, persistence-dominated); D2 CPU is the primary D2 metric |
| D-016 | 2026-12-03 | Phase 1 review: D1 uses 8 one-day outer folds (was 4); 1-day validation blocks and embargo rule unchanged |
| D-017 | 2026-12-03 | Phase 1 review: D2 hour-181 event kept in fold 3 (primary results include it) |
| D-018 | 2026-12-03 | Phase 1 review: TimeTrack time zone unknown; timestamps kept naive and labelled UTC |
| D-019 | 2026-12-03 | Phase 1 review: DATA_LICENSES.md records TimeTrack licence Apache 2.0 (Kaggle version 1) |
| D-020 | 2026-12-03 | Phase 1 bug fix (D2 panels). Aggregation used `bottoms @ Sᵀ`; since 0·NaN = NaN, a missing value of *any* machine blanked *every* node (other machines … |
| D-021 | 2026-12-03 | Split amendment (Phase 1 review, before any model is fitted) |
| D-022 | 2026-12-03 | Finding + author decision on D-017/D-021 |
| D-023 | 2026-12-03 | D2 characterisation (Phase 1 diagnostics) re-run on the unchanged fold-1 train span after D-020; changes ≤ 1–2 % in all summary values, conclusions … |
| D-024 | 2026-12-04 | Phase 2 implementation details (within prereg v1.0 §6, recorded before any full run): (a) neural input-size grid selected per (fold, seed) partition; (b) … |
| D-025 | 2026-12-04 | Runtime gate (B3) exceeded — Part C not started |
| D-026 | 2026-12-04 | iTransformer gate exception. After D-025 the re-benchmark (all 220 D2 channels measured) projects iTransformer at ≈ 8.3 h, 4 % over the 8 h per-family gate; … |
| D-027 | 2026-12-05 | Zero naive scale in D2 memory. Machine `m_3603` has memory constant at 4.0 at all 8,825 observed minutes, so its outer-train naive scale is 0 in every fold … |
| D-028 | 2026-12-05 | ARIMA wrapper defect found in the C4 sanity review |
| D-029 | 2026-12-05 | Pre-registration amendment v1.1 |
| D-030 | 2026-12-05 | Forecast store gains a `variant=<prereg_v1.0\|prereg_v1.1>` level below `model=`; the 483 v1.0 partitions (303 fold directories) were moved under … |
| D-031 | 2026-12-05 | Phase 3 protocol details frozen in v1.1 before any reconciliation was fitted: cross-fitted validation reconciliation (C8; split at the median validation … |
| D-032 | 2026-12-05 | Phase 3 A4 + Part B implementation |
| D-033 | 2026-12-06 | ERM coherence defect found in the C1 completeness review |
| D-034 | 2026-12-06 | Pre-registration amendment v1.2 |
| D-035 | 2026-12-06 | Phase 4 Part B implementation and B3 gate |
| D-036 | 2026-12-06 | M-TD allocation defect found in the C1 completeness review (deviation from v1.2 E6) |
| D-037 | 2026-12-07 | Author decision (Phase 4 review): the amended positive-part M-TD rule (D-036) stays primary |
| D-038 | 2026-12-07 | Author decision: M-TD × `td_hist` is not excluded by hand |
| D-039 | 2026-12-07 | Author decision: the four static profiles (p95 / p99, coherent and independent) are candidate routes in the Phase 5 selector |
| D-040 | 2026-12-07 | PHASE4_CHECK2 — parent margins on incoherent routes |
| D-041 | 2026-12-07 | Pre-registration amendment v1.3 |
| D-042 | 2026-12-07 | PCR endpoint tolerance (B3 finding; no PCR result computed yet) |
| D-043 | 2026-12-08 | ≥ 75 % rule with a zero primary contrast (F7, Phase 5 C2) |
| D-044 | 2026-12-08 | Allocation-rule conditioning census (log only; nothing changed) |
| D-045 | 2026-12-08 | Smoke reproduction scope (Phase 6 B2; user decision) |
| D-046 | 2026-12-08 | Pre-registration v0.9 in the archive (user decision) |
| D-047 | 2026-12-08 | D-043 zero rule applied to the Phase 4 ≥ 75 % counts (user decision) |
| D-048 | 2026-12-08 | Phase 5 report erratum, λ* range (log only; no result changed) |
| D-049 | 2026-12-08 | Smoke tolerances and the CI smoke variant (Phase 6 B2; set before any smoke run) |
| D-058 | 2026-12-14 | Post hoc, descriptive revision analyses A1–A11 from stored outputs only (`da revision` → `artifacts/revision/a*.csv`, hashes in `release/MANIFEST.sha256`); no model fitted, no confirmatory result changed |
| D-058b | 2026-12-14 | Post hoc, descriptive follow-up analyses N1 (SLA-feasible selector with tolerance δ ∈ {0, 1, 2} pp on median-over-nodes validation violation rates; PCR keeps the mean, as per-node validation counts are not stored) and N2 (policy vs reconciliation by the confirmatory estimator in every cost-matched scenario, checked against the stored DM table) from stored outputs only (`n1_*.csv`, `n2_*.csv`) |
| D-058f | 2026-12-14 | Post hoc, descriptive output `n1_test_viol_nodes` from the same stored per-node counts as N1: test violation rate per level of the strict SLA selector, c1 and c2, median and mean over nodes, so that c1 is reported with the selector's statistic; existing revision outputs unchanged |
