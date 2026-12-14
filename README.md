# decision-aware

**Decision-Aware Coherent Forecasting for Hierarchical Cloud Telemetry** — research code
(PhD, University of Vaasa). The study compares independent and reconciled forecasts of
hierarchical cloud telemetry (machine → group → cluster) on accuracy, coherence and
*decision value* in a provisioning simulation, and tests a validation-only route selector.

The pre-registration draft is in [`docs/design/PREREGISTRATION.md`](docs/design/PREREGISTRATION.md);
every decision about the data, protocol, code and analyses is summarised in
[`docs/design/DEVIATIONS.md`](docs/design/DEVIATIONS.md).

## Status

| Phase | Content | Status |
|---|---|---|
| 0 | Scaffold, pre-registration draft | done |
| 1 | Data acquisition, timeline audit, hierarchies, splits, naive diagnostics | done, reviewed |
| 2 | Pre-registration v1.0, split amendment, base forecasts | in progress |
| 3–5 | Reconciliation, decision layer, selector | not started |

## Setup

```bash
uv sync --locked --all-extras           # Python 3.11; the locked set used for all results
cp .env.example .env                    # then set DA_DATA_ROOT
uv run da env-check
```

`DA_DATA_ROOT` points to a folder (ideally on an external SSD) that will hold
`raw/ interim/ processed/ artifacts/ reports/`. Nothing under it is committed. On exFAT
volumes, AppleDouble `._*` files are ignored everywhere.

## Data

No data are redistributed (see [`DATA_LICENSES.md`](DATA_LICENSES.md)). You download them yourself:

* **D1 TimeTrack** (Kaggle `abdelghanimeliani/open-air-interface-cicd-timeseries-dataset`) — needs Kaggle
  API credentials in `~/.kaggle/kaggle.json` (mode 600) or `KAGGLE_USERNAME`/`KAGGLE_KEY`.
* **D2 Alibaba cluster-trace-v2018** — `machine_meta` and `machine_usage` only.

TimeTrack timestamps have no time zone in the source; they are kept naive and labelled UTC.
No time-of-day feature is used for D1, so the zone does not matter (D-018).

## Phase 1 pipeline

```bash
uv run da download timetrack && uv run da download alibaba
uv run da ingest timetrack   && uv run da ingest alibaba
uv run da audit timetrack    && uv run da audit alibaba2018
uv run da hierarchy build timetrack   && uv run da hierarchy verify timetrack
uv run da hierarchy build alibaba2018 && uv run da hierarchy verify alibaba2018
uv run da splits timetrack   && uv run da splits alibaba2018
uv run da diagnostics timetrack && uv run da diagnostics alibaba2018
uv run da report phase1
```

Every command is idempotent (outputs are cached by input hash) and writes a run manifest
(git commit, config hash, `uv.lock` hash, input/output SHA-256, package versions, platform)
to `$DA_DATA_ROOT/artifacts/manifests/`. Claim-generating commands refuse to run on a dirty
git tree unless `--allow-dirty` is passed (recorded in the manifest).

## Reproducing the results

The full and smoke reproductions are described in [`REPRODUCING.md`](REPRODUCING.md). The
post-hoc, descriptive analyses added after two internal reviews (D-058, D-058b) need only the
stored outputs (≈ 15 min):

```bash
uv run da revision   # SLA compliance, SLA-feasible selectors (with tolerance), cost-matched panel,
                     # comparator c1', margin ratio, level weighting, lambda*, MCS, provenance,
                     # selector choices, C4.1 by the confirmatory estimator per scenario
```

They write `$DA_DATA_ROOT/artifacts/revision/*.csv`; the hashes are in `release/MANIFEST.sha256`
under `revision/`. No model is fitted and no confirmatory result changes.

## Tests

```bash
uv run ruff check . && uv run pytest
```

Tests use tiny synthetic fixtures only; CI never touches real data or the network.

## Licence

Code: MIT. Data: see `DATA_LICENSES.md`.
