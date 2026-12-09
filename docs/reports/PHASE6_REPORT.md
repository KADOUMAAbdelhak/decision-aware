# Phase 6 report: claims ledger, reproduction, results archive, paper assets

Phase 6 computed no new experimental results. The only recomputation is C2.4, from the stored PCR λ grid, as the brief allowed. Every number below comes from committed files or from the commands named. The paper text is not written here.

## 1. Claims ledger (A)

`da paper claims` → [`docs/paper/CLAIMS.md`](../paper/CLAIMS.md) and `claims_numbers.json` (every number, plus the SHA-256 of each input).

| part | count | note |
|---|---:|---|
| claims | 11 (C1–C11) | each with numbers, evidence (report § / table), scope and limits |
| limitations | 11 (L1–L11) | L11 cites [ENVIRONMENT.md](ENVIRONMENT.md) |
| deviations | 49 (D-001–D-049) | parsed from `DECISIONS.md`, contiguous (unit test) |
| inputs hashed | 257 | all present in `release/MANIFEST.sha256` with equal hashes |

Errata found while building the ledger from the stored data, logged and not silently fixed:
- **D-047:** the D-043 zero rule applied to two Phase 4 ≥ 75 % counts.
- **D-048:** the PHASE5_REPORT λ* range should read 65–98 %, not 55–98 %.
- The **C1 wording** was corrected: the D1 and D2 mem clusters also gain, so the gain is not "only at D1 cpu".

## 2. Reproduction (B1–B3)

- **`da reproduce`:**
  - runs the stages data → splits → forecast → reconcile → decision → pcr → select → eval → paper, with `--stage`, `--from`, `--to`, `--dry-run` and `--force`;
  - compares each stage's inputs and outputs with the archive manifest, skips stages that match, and refuses a dirty tree.
  - On the reference data root, `--dry-run` reports every stage as matching. For example, forecast 1,504, reconcile 4,506, decision 3,124, PCR 4,506 and eval 5,651 files match, with 0 differing and 0 missing.
- **Makefile:** `reproduce`, `smoke`, `smoke-synthetic`, `paper`, `check`, `release`.
- **Smoke (`da reproduce --smoke`, D-045 scope, D-049 tolerances set before the run):** [SMOKE_REPRODUCTION.md](SMOKE_REPRODUCTION.md).

| check | result |
|---|---|
| deterministic store files exact (persistence, ETS, Ridge, LightGBM-local, static, and everything downstream) | PASS: every file identical |
| neural paths (DLinear, Chronos-Bolt-small on MPS) within \|Δ\| ≤ 0.01 | PASS: every file identical, so the tolerance was not used |
| level tables (normalised cost, violation rate) | PASS: 0 unmatched rows, max \|Δ\| = 0 |
| selector, same routes | PASS: 144 of 144 cells, max \|Δ test cost\| = 0 |
| stored `phase5_candidates` reproduced | PASS: 9,792 rows, max \|Δ\| = 0 |

Runtime: 49 min on the M3. Stage times in seconds: forecast 1,585, of which Chronos-Bolt on D2 took 1,196; reconcile 441; decision 311; PCR 582.

- **Synthetic smoke (`da reproduce --synthetic`, the CI variant):**
  - runs the whole decision chain twice on a generated hierarchy;
  - checks that the two runs are byte-identical, that coherent routes are coherent, that the PCR endpoints equal M-BU and M-TD bit for bit, that M-IND keeps its own margin, and that the selector picks one route per cell;
  - runs in CI on Ubuntu and macOS, and inside the Docker image.
- **Environment (B3):**
  - [ENVIRONMENT.md](ENVIRONMENT.md): Apple M3 with 24 GB, macOS 26.6.2, torch 2.15.0 on MPS, and the Chronos-Bolt-small revision `772f3d25…`.
  - `uv.lock` was unchanged across all 751 forecast partitions, every one recorded with a clean tree.
  - [DATA.md](../../DATA.md): download steps, the Phase 1 hashes and the licences.
  - Optional CPU [Dockerfile](../../Dockerfile) for amd64 and arm64, built in CI only (never locally).

## 3. Results archive (B4)

`da release` → `release/` (git-ignored apart from `MANIFEST.sha256`, `SIZES.md` and `README.md`).

| | files | size |
|---|---:|---:|
| included: eval outputs, paper assets, reports, run manifests, decision log, pre-registrations v0.9 (commit ed703f9, D-046) to v1.3 | 2,201 | 792.7 MB |
| excluded, listed by SHA-256 only: raw, interim, processed, and the forecast, reconcile, decision, PCR, bench and HF stores | 17,846 | 63.3 GB |

Breakdown: [`release/SIZES.md`](../../release/SIZES.md). Also updated:
- `CITATION.cff` is at 1.0.0.
- [REPRODUCING.md](../../REPRODUCING.md) gives three levels: check (≈ 10 s), smoke (≈ 49 min) and full. The full pipeline's measured compute is ≈ 50 h: forecast 40.1, reconcile 1.5, decision 1.3 and PCR 7.1 h, summed from the partition manifests.

## 4. Paper assets (C1–C4)

- **Figures:** seven in `docs/paper/figures/`, each as PDF, PNG at 300 dpi and a JSON sidecar.
  - Sized for IEEE single or double column, using the Okabe–Ito palette (adjacent-pair CVD ΔE ≥ 9.6 by the validator) with marker and line-style encoding, and fonts of 7 pt or larger.
  - Byte-deterministic.
  - Captions are generated from the data in [FIGURES.md](../paper/FIGURES.md).

| figure | content |
|---|---|
| Fig. 1 (double) | study design, counts from the data |
| Fig. 2 | reconciliation accuracy vs independent (median ΔMASE, symlog) |
| Fig. 3 | margin-policy effect vs point-reconciliation effect per parent cell |
| Fig. 4 | (a) non-additivity of residual quantiles; (b) M-BU vs M-IND violation |
| Fig. 5 (double) | PCR frontier over λ (median and IQR), test, primary scenario |
| Fig. 6 | decision-aware selector vs comparators c1–c5 and the oracle |
| Fig. 7 (double) | violation vs over-provisioning per route, with static profiles |

- **Tables:** LaTeX booktabs in `docs/paper/tables/`: `t_main_a`, `t_main_b`, `t_main_c` and appendix tables `a_rules`, `a_c2_cells`, `a_deviations`.
- **`da paper check`:** recomputes every ledger number, figure sidecar, PDF, caption and table and compares them with the committed files. Result: **passed**, every number identical, all 257 input hashes match the archive manifest, in ≈ 10 s.

## 5. Fresh-clone verification (D)

The repository was cloned from GitHub onto the SSD and installed with `uv sync --locked` (all extras), with `DA_DATA_ROOT` pointing at the existing data root.

| command | result |
|---|---|
| `da reproduce --synthetic` | 5 of 5 PASS |
| `da paper check` | passed, 257 of 257 inputs in the manifest |
| `da reproduce --smoke` (new scratch root, nothing cached) | 5 of 5 PASS, every compared file identical; 48 min |

- Only `SMOKE_REPRODUCTION.md` changed in the clone, and only its runtime line.
- No file under the data root was created or modified during the clone runs, checked with `find -newer` against a marker file.
- Locally: all unit tests pass (data-dependent tests skip) and ruff reports no errors.
- CI: green on Ubuntu, macOS and the Docker build. One earlier macOS job was cancelled after 15 min in the runner queue without starting, which is not a test failure.

## 6. Deviations from the Phase 6 brief

| item | what was done | log |
|---|---|---|
| D2 smoke subset | the full D2 cpu hierarchy (fold 1) instead of a cluster + 2-domain sub-hierarchy, which would be a different hierarchy and could not reproduce the stored numbers | D-045 |
| pre-registration v0.9 | exported from commit ed703f9; v0.9 was never tagged | D-046 |
| Phase 4 ≥ 75 % counts | the D-043 zero rule applied, with dated notes | D-047 |
| Phase 5 λ* range | erratum only | D-048 |
| smoke tolerances and CI variant | tolerances fixed before the run. CI has no data, so it runs the synthetic smoke rather than the data smoke | D-049 |
| `da paper check` in CI | not feasible, because it needs the 788 MB of evaluation outputs, which are not in git; it was run locally and from the fresh clone instead | — |
| Docker | not built locally, as the brief asked; CI builds both architectures | — |

## 7. Tag

`results-v1.0` is on the commit that adds this report and the final archive manifest.

## Post-tag note (2026-12-09): documentation polish, no result changed

These changes came after `results-v1.0` (563f1ef). No result, table, figure, ledger number or `data/` entry changed, and the tag was not moved.
- REPRODUCING.md: the check runs in seconds, not minutes.
- REPRODUCING.md and ENVIRONMENT.md: MPS determinism is now worded as "not guaranteed; identical in the recorded smoke reproductions".
- Setup is now `uv sync --locked --all-extras`, in REPRODUCING.md and README. In a fresh clone this installs exactly the 152 packages of the reference environment, and `da reproduce --synthetic` passes 5 of 5.

`da paper check` still passes, with 257 of 257 inputs in the manifest. Only two archived files changed: `REPRODUCING.md` and `reports/ENVIRONMENT.md`.

The archive manifest changed:

| manifest | SHA-256 of `release/MANIFEST.sha256` |
|---|---|
| at the tag `results-v1.0` | `30ebf2bc47b4e519afaec53688f738472f48342b2672990672b06d1daa10cb48` |
| after the polish, before this note | `d093e9a70e9933c7dd1b039b22474c674f2c83f0fb112f8b268d4503588a6afd` |
| current, excluding the line for this report | `f382f657e38bc28b8488c35ce1d598da47b74ca32184470fad0f74fc57a04fc3` |

The manifest lists this report as well, so a hash of the whole manifest cannot be recorded here: adding the note changes that hash. The last row is stable and can be checked with:

```bash
grep -v '  reports/PHASE6_REPORT.md$' release/MANIFEST.sha256 | shasum -a 256
```
