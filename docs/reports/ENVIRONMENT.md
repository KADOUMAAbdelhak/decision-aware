# Computational environment (Phase 6 B3)

Cited by limitation L11. All results were produced on one machine. The package set is pinned by
`uv.lock` (SHA-256 `170147107b080bbd55f9bd27182b882fca35b777232f95b4840fd10bb59d67d6`), unchanged since commit 26ba821 (Phase 2, 2026-12-03). Every
run therefore used the versions below. Each run manifest
(`artifacts/manifests/*.json`, archived under `release/manifests/runs/`) also records its own
package versions, platform, git commit and `uv.lock` hash.

## Hardware and OS

| item | value |
|---|---|
| machine | Apple M3 (arm64), 8 cores (4 performance + 4 efficiency), 24 GB unified memory |
| OS | macOS 26.6.2 (build 25G83), Darwin 25.6.0 at the time of writing; per-run releases are in the run manifests |
| data volume | external SSD holding `DA_DATA_ROOT` |

## Software

| package | version | role |
|---|---|---|
| Python | 3.11.14 | `requires-python = ">=3.11,<3.12"` |
| uv | 0.13.12 | environment and lock |
| numpy | 2.2.6 | BLAS / LAPACK: Apple Accelerate |
| scipy | 1.17.1 | |
| pandas / pyarrow | 2.3.3 / 26.0.1 | stores (Parquet) |
| statsforecast | 2.1.1 | ETS, ARIMA |
| scikit-learn | 1.9.1 | Ridge |
| lightgbm | 4.7.0 | LightGBM local / global (OpenMP) |
| hierarchicalforecast | 1.5.3 | ERM reconciliation (closed form) and the Phase 3 cross-check |
| statsmodels | 0.15.0 | Phase 1 stationarity tests (ADF, KPSS) |
| torch | 2.15.0 | DLinear, PatchTST, iTransformer, Chronos-Bolt; **MPS** backend (built and available) |
| neuralforecast | 3.4.0 | neural model wrappers |
| chronos-forecasting / transformers | 2.3.2 / 5.25.1 | Chronos-Bolt |
| matplotlib | 3.11.2 | paper figures (deterministic PDF: creation dates stripped) |

## Neural models and MPS

- Device: `mps`, with `PYTORCH_ENABLE_MPS_FALLBACK=1` (ops without an MPS kernel fall back to the CPU).
- Seeds: `torch.manual_seed(seed)` per run; seeds 0–2 for the neural and global models (`configs/models.yaml`). MPS kernels are not guaranteed to
  be bitwise deterministic across runs, hardware or torch versions, so the smoke reproduction
  declares a tolerance for neural paths (D-049). On this machine and package set the
  2026-12-08 smoke reproduced them bit for bit anyway (SMOKE_REPRODUCTION.md).
- **Chronos-Bolt-small:** `amazon/chronos-bolt-small` at Hugging Face revision
  **`772f3d25d38aec6d914c8949dab4462e2d46f5d8`** (pinned in `models/foundation.py`;
  Apache-2.0). It is zero-shot and float32. The weights are cached under
  `DA_DATA_ROOT/artifacts/hf`; smoke runs use `HF_HUB_OFFLINE=1`.

## Other platforms

- CI runs ruff, the unit tests and the synthetic smoke on `ubuntu-latest` and
  `macos-latest` without data and without the `dl` extra.
- The `Dockerfile` (CPU only, linux/amd64 and linux/arm64) is built in CI but not used for any
  reported result. On another BLAS (OpenBLAS in the image), deterministic paths may differ in
  the last bits. Neural paths on CPU differ from MPS within the D-049 tolerance at best.
