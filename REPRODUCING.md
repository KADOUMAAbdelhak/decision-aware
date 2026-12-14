# Reproducing the results

Everything was produced on one Apple M3 (24 GB) under macOS with the package set pinned by
`uv.lock` ([docs/reports/ENVIRONMENT.md](docs/reports/ENVIRONMENT.md)). Three levels of
reproduction are available, from seconds to days.

## 0. Setup

```bash
uv sync --locked --all-extras  # stats, ml, dl, kaggle + the default dev group
cp .env.example .env          # set DA_DATA_ROOT (see DATA.md)
```

This installs exactly the locked package set used for the reported runs: all four extras
(`stats`, `ml`, `dl`, and `kaggle` for `da download timetrack`) and the `dev` dependency group
(pytest, ruff), which `uv sync` includes by default.

Claim-generating commands refuse a dirty git tree unless `--allow-dirty` is given; each run writes
a manifest (commit, `uv.lock` hash, package versions, input and output hashes).

## 1. Paper check

The paper tooling (`da paper`, `make check`) and the manuscripts are not part of this repository.
The `results-v1.0` tag contains the state that produced the pre-registered results;
`results-v1.1` adds the post hoc revision analyses below, and `results-v1.2` adds the public
deviation and decision log ([`docs/design/DEVIATIONS.md`](docs/design/DEVIATIONS.md)), and `results-v1.3`
adds `n1_test_viol_nodes` (test violation rates of the strict SLA selector, c1 and c2, median and
mean over nodes; D-058f).

## 1b. Post-hoc revision analyses (≈ 15 min, no recomputation)

```bash
da revision                   # A1–A11, N1, N2 from stored outputs → DA_DATA_ROOT/artifacts/revision/*.csv
```

Post hoc and descriptive (D-058, D-058b): SLA compliance per level, an SLA-feasible selector, a
cost-matched panel, an alternative accuracy-first comparator, the bottom-descendant margin
ratio, level-weighting sensitivity, λ* shares, MCS membership, pre-registration provenance and
selector choice shares (`a*.csv`); the SLA-feasible selector with tolerance δ ∈ {0, 1, 2} pp on
median-over-nodes validation violation rates, comparator pass rates and the D1 disk diagnosis
(`n1_*.csv`); the policy-vs-reconciliation comparison by the confirmatory estimator in every
cost-matched scenario, checked against the stored DM table on each run (`n2_*.csv`). Reads only
stored evaluation tables and decision partitions; fits no model. The CSV hashes are in
`release/MANIFEST.sha256` under `revision/`.

## 2. Smoke reproduction (≈ 49 min)

```bash
make smoke-synthetic          # seconds, no data (what CI runs)
make smoke                    # da reproduce --smoke → docs/reports/SMOKE_REPRODUCTION.md
```

`--smoke` reruns D1 cpu folds 1–2 and the full D2 cpu hierarchy fold 1 (D-045) from the processed
data into a scratch data root next to `DA_DATA_ROOT` (raw / interim / processed are symlinked,
never written), for persistence, ETS, Ridge, LightGBM-local, Chronos-Bolt-small and DLinear (seed
0), every reconciliation method, M-IND / M-BU / M-TD / PCR and the static profiles, and the selector.
Tolerances (D-049): deterministic paths exact; neural paths |Δ| ≤ 0.01 in normalised cost and
violation rate with identical selector routes. The 2026-12-08 run passed with every compared file
identical, neural paths included ([SMOKE_REPRODUCTION.md](docs/reports/SMOKE_REPRODUCTION.md);
forecast 26 min, of which Chronos-Bolt on D2 20 min; reconcile 7; decision 5; PCR 10).

## 3. Full pipeline (≈ 2 days on an M3)

```bash
da download timetrack && da download alibaba     # DATA.md; Kaggle credentials for D1
make reproduce                                   # da reproduce
```

`da reproduce` runs the stages in order and, for each, compares its inputs and outputs with the
archive manifest: a stage whose outputs all match is skipped; inputs that differ stop the run
(`--force` overrides). `--stage NAME`, `--from NAME`, `--to NAME` select stages; `--dry-run`
reports the status only. The partition runners are content-hash keyed, so an interrupted stage
resumes where it stopped.

| stage | commands | measured compute (sum over partitions) |
|---|---|---|
| data | `da ingest`, `da hierarchy build/verify` | ≈ 2 min (+ ≈ 11 min download) |
| splits | `da splits` | < 1 min |
| forecast | 751 partitions (12 models × folds × seeds) | **40.1 h** (D2 22.7 h, D1 17.4 h) |
| reconcile | 751 partitions | 1.5 h |
| decision | 781 partitions (incl. static) | 1.3 h |
| pcr | 751 partitions | 7.1 h |
| select, eval | `da decision pcr-eval`, evaluation and table commands | not recorded per partition |

Total ≈ 50 h of compute, run on one machine between 2026-12-03 and 2026-12-08.
Neural partitions on MPS are not guaranteed to be bitwise deterministic; in the recorded smoke
reproductions they were identical ([SMOKE_REPRODUCTION.md](docs/reports/SMOKE_REPRODUCTION.md)).
The declared tolerance for them is D-049, and `da reproduce` reports (never hides) partitions
whose hashes differ.

## 4. Docker (optional, CPU only)

```bash
docker build -t decision-aware .
docker run --rm -v "$DA_DATA_ROOT":/data -e DA_DATA_ROOT=/data decision-aware reproduce --dry-run
```

Not used for any reported result (OpenBLAS instead of Accelerate; no MPS).

## 5. Results archive

`make release` stages `release/` (evaluation outputs, paper tables / figures / ledger, reports, run
manifests, decision log, pre-registrations v0.9–v1.3) and writes `release/MANIFEST.sha256` (every
included file, and every excluded raw / large file by hash only) and `release/SIZES.md`.
