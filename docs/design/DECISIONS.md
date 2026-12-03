# Decision log

Running log of every design, cleaning and exclusion decision (date, what, why, effect).

| Date | ID | Decision | Reason | Effect |
|---|---|---|---|---|
| 2026-12-03 | D-001 | Data root on external SSD `SAMSUNG` (APFS) at `<SSD>/decision-aware-data`; code/venv/repo on internal disk (`~/decision-aware`). | Internal disk ~10 GiB free; SSD APFS (no 4 GB limit). | — |
| 2026-12-03 | D-002 | uv cache on the SSD (`UV_CACHE_DIR`), venv internal. | Save internal disk space. | venv ≈ 0.75 GB |
| 2026-12-03 | D-003 | `dev` tools declared as a PEP 735 `[dependency-groups]` group (installed by default by `uv sync`); `stats`, `dl`, `kaggle` as optional extras. `dl` declared, not installed. | uv-native way to keep dev tools out of the package metadata. | — |
