# Data

**No dataset is redistributed here, nor in the results archive (`release/`).** Download each
dataset from its original source and accept its terms ([DATA_LICENSES.md](DATA_LICENSES.md)).
The archive lists every raw, interim and processed file by SHA-256 only
(`release/MANIFEST.sha256`, lines prefixed `data/`).

## 1. Data root

All data live under one directory outside the repository, named by `DA_DATA_ROOT`:

```bash
cp .env.example .env    # then set DA_DATA_ROOT=/path/to/decision-aware-data
```

Free space needed: raw ≈ 10.5 GB (1.9 GB of downloads, plus the extracted CSVs, mostly D2 `machine_usage.csv` at 9.0 GB); everything (interim, processed, every artifact store) ≈ 64 GB
(`release/SIZES.md`). The download commands check the remote size and the free space first,
and refuse to start if the space is short.

## 2. Download

| ID | Dataset | Command | Credentials |
|---|---|---|---|
| D1 | TimeTrack (OAI CI/CD cluster telemetry), Kaggle version 1 | `da download timetrack` | Kaggle API token in `~/.kaggle/kaggle.json` (mode 600) or `KAGGLE_USERNAME` / `KAGGLE_KEY` in the environment. Never commit it. |
| D2 | Alibaba Cluster Trace v2018, `machine_meta` + `machine_usage` only | `da download alibaba` | none |

Each download writes `raw/<dataset>/MANIFEST.json` with the remote listing, sizes and
SHA-256. Copies are in [`docs/reports/`](docs/reports/).

## 3. Expected hashes (Phase 1)

A download must match these. If it does not, the source has changed and the results may not
reproduce.

| File | Bytes | SHA-256 |
|---|---:|---|
| D1 `open-air-interface-cicd-timeseries-dataset.zip` | 72,994,560 | `07af55b92bc4888d711fc93fc93baa22ee0b04c622440af8b3d2196d251de164` |
| D1 `compute_dataset.csv` | 26,942,966 | `9204c25fe1079a18982f811131910d03f60d075aea29353f4198e434ecbe8904` |
| D1 `detailed_cpu_cores_dataset.csv` | 331,354,469 | `8630691e51d926269ebdc4f1df5c6848e2e879eafb67aa68958b5667713f708c` |
| D1 `disk_dataset.csv` | 8,425,241 | `2e4dcc1e2a79380dbba876422e42a6741a08da5cb55c15d29fb63a610d24aa6f` |
| D1 `network_dataset.csv` | 2,932,318 | `75ffdd7fc260010ad3a4549af3b3978eb1aa7657e5f992969b0c5a58e4fcf1d2` |
| D1 `packet-loss-dataset.csv` | 12,389,830 | `e586455adbb3561795ad6309c71ea3d8fb650251ec68c19c85ba08d2b4a5eb37` |
| D1 `throughputs_dataset.csv` | 40,993,889 | `22739d4527c56a15ba11ebf4090dc44138bc5549cea88d0eddc126a70053393f` |
| D2 `machine_meta.tar.gz` | 92,432 | `b5b1b786b22cd413a3674b8f2ebfb2f02fac991c95df537f363ef2797c8f6d55` (published) |
| D2 `machine_usage.tar.gz` | 1,774,523,160 | `3e6ee87fd204bb85b9e234c5c75a5096580fdabc8f085b224033080090753a7a` (published) |

## 4. From raw to processed

```bash
da ingest timetrack && da ingest alibaba
da hierarchy build timetrack && da hierarchy build alibaba2018
da hierarchy verify timetrack && da hierarchy verify alibaba2018
da splits timetrack && da splits alibaba2018
```

Or `da reproduce --to splits`, which also checks every output against the archive manifest.
The later stages are in [REPRODUCING.md](REPRODUCING.md).

## 5. Licences and citation

- D1: Apache License 2.0 (Kaggle metadata at download). Cite Meliani et al., IEEE ICC 2025.
- D2: the terms and the citation requested in the `alibaba/clusterdata` repository.

Committed files contain only derived aggregate statistics (reports, small figures, evaluation
tables). Raw rows are never committed or archived.
