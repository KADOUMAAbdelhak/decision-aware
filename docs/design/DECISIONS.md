# Decision log

Running log of every design, cleaning and exclusion decision (date, what, why, effect).

| Date | ID | Decision | Reason | Effect |
|---|---|---|---|---|
| 2026-12-03 | D-001 | Data root on external SSD `SAMSUNG` (APFS) at `<SSD>/decision-aware-data`; code/venv/repo on internal disk (`~/decision-aware`). | Internal disk ~10 GiB free; SSD APFS (no 4 GB limit). | — |
| 2026-12-03 | D-002 | uv cache on the SSD (`UV_CACHE_DIR`), venv internal. | Save internal disk space. | venv ≈ 0.75 GB |
| 2026-12-03 | D-003 | `dev` tools declared as a PEP 735 `[dependency-groups]` group (installed by default by `uv sync`); `stats`, `dl`, `kaggle` as optional extras. `dl` declared, not installed. | uv-native way to keep dev tools out of the package metadata. | — |
| 2026-12-03 | D-004 | Origin validity is strict: an origin's whole window `[i−context+1, i+max_lead]` must lie inside its own block (train/val/test) and inside one gap segment; origins require every lead's target observed for **all** series of **all** metric hierarchies of the dataset (one common origin set per dataset). | Implements "windows never cross gaps or fold boundaries" and "common origins across leads and series" conservatively. | Loses `context−1` origins at each block start and `max_lead` at each block end. |
| 2026-12-03 | D-005 | Gap rule on the grid: a run of ≥ 3 consecutive missing grid points (i.e. step > 3× dt) starts a new segment; runs of ≤ 2 stay inside the segment (inputs may be ffilled ≤ 2 steps, targets never). | Direct translation of the pre-registered gap policy to a regular grid. | — |
| 2026-12-03 | D-006 | Lead conversion: steps = round(target_seconds / dt), ≥ 1; done from dt alone (not from naive errors). Naive diagnostics are computed after splits on the **fold-1 outer-train span**, which is contained in every fold's training data. | Avoids circularity (splits need leads; diagnostics must use outer-train only). | Task 7 runs after Task 8 in the CLI order. |
| 2026-12-03 | D-007 | Alibaba Parquet keeps raw CSV row order (DuckDB `preserve_insertion_order=true`) so raw-order monotonicity can be audited. | Audit requirement. | — |
