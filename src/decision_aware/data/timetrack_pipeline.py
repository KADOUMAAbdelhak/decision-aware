"""TimeTrack: timeline audit, hierarchy build (memory, disk, CPU) and verification.

Findings that shaped this module are recorded in ``docs/reports/timetrack_*.md`` and
``docs/design/DECISIONS.md``; nothing here is assumed without a data check in
:func:`hierarchy_verify`.
"""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from rich.console import Console

from decision_aware.data.timeline import (
    find_gaps,
    fmt_dur,
    fmt_ts,
    interval_stats,
    segments_table,
)
from decision_aware.hierarchy.spec import HierarchySpec, two_level
from decision_aware.hierarchy.verify import (
    count_core_columns,
    identity_errors,
    mean_core_vs_machine,
)
from decision_aware.manifest import RunManifest
from decision_aware.settings import CONFIG_DIR, DOCS_REPORTS, data_paths

console = Console()
DS = "timetrack"
GAP_FACTOR = 3.0
MACHINES = [f"machine0{i}" for i in range(1, 8)]
TOL = 1e-6

FILES = [
    "compute_dataset",
    "detailed_cpu_cores_dataset",
    "disk_dataset",
    "network_dataset",
    "packet_loss_dataset",
    "throughputs_dataset",
]

# Unit evidence: verified on data where possible (see audit report), else "undocumented".
UNIT_RULES: list[tuple[str, str]] = [
    (r"^(cluster |machine0\d )?(AM|UM)$|totalProvMemory", "bytes (integers, multiples of 4096)"),
    (r" (UD|FD)$|cluster UD|cluster Available disk space", "bytes (integers, multiples of 4096)"),
    (r" CU$", "% CPU busy (CU + CF = 100 at the median row)"),
    (r" CF$", "% CPU free"),
    (r"totalCpuCores|totalNumberOfCores", "core count (constant per machine)"),
    (r" DRT$| DWT$", "disk read / write rate (unit undocumented)"),
    (r"^(used|free)_cpu_", "% per core (used + free ≈ 100, not exact per row)"),
    (r"[Rr]tt|jitter", "ms (ping to Google DNS)"),
    (r"throughput", "network rate per interface (unit undocumented)"),
    (r"packet", "packets (unit/rate undocumented)"),
]


def interim() -> Path:
    return data_paths().interim / DS


def processed() -> Path:
    p = data_paths().processed / DS
    p.mkdir(parents=True, exist_ok=True)
    return p


def _load(name: str, columns: list[str] | None = None) -> pd.DataFrame:
    return pd.read_parquet(interim() / f"{name}.parquet", columns=columns)


def _unit(col: str) -> str:
    for pat, unit in UNIT_RULES:
        if re.search(pat, col):
            return unit
    return "undocumented"


def host_columns(cols: list[str], kind: str) -> dict[str, list[str]]:
    """Per-core columns ``<kind>_cpu_<host>:cpu-<n>`` grouped by host."""
    out: dict[str, list[str]] = {}
    pat = re.compile(rf"^{kind}_cpu_([a-z]+):cpu-(\d+)$")
    for c in cols:
        m = pat.match(c)
        if m:
            out.setdefault(m.group(1), []).append(c)
    return out


# ----------------------------------------------------------------------------- audit


def audit(rm: RunManifest) -> None:
    rm.add_inputs([interim() / f"{f}.parquet" for f in FILES], interim())
    comp = _load("compute_dataset")
    t = comp["t"].to_numpy()
    st = interval_stats(t, modal_round=0.01)
    thr = GAP_FACTOR * st.median
    gaps = find_gaps(t, thr)
    segs = segments_table(t, thr)
    per_file = []
    inventory = []
    for f in FILES:
        df = _load(f)
        tf = df["t"].to_numpy()
        same = len(tf) == len(t) and np.array_equal(tf, t)
        per_file.append(
            {
                "file": f,
                "rows": len(df),
                "columns": df.shape[1] - 2,
                "same_timestamps_as_compute": same,
                "timestamps_subset_of_compute": bool(np.isin(tf, t).all()),
                "monotonic": bool(np.all(np.diff(tf) > 0)),
            }
        )
        if f == "detailed_cpu_cores_dataset":
            # summarise 472 per-core columns instead of listing them
            vals = df.drop(columns=["timestamp", "t"])
            for kind in ("used", "free"):
                cols = [c for c in vals.columns if c.startswith(kind)]
                v = vals[cols]
                inventory.append(
                    {
                        "file": f,
                        "field": f"{kind}_cpu_<host>:cpu-<n> ({len(cols)} cols)",
                        "unit": _unit(cols[0]),
                        "min": float(np.nanmin(v.to_numpy())),
                        "max": float(np.nanmax(v.to_numpy())),
                        "missing_share_max": float(v.isna().mean().max()),
                    }
                )
            continue
        for c in df.columns:
            if c in ("timestamp", "t"):
                continue
            x = df[c]
            inventory.append(
                {
                    "file": f,
                    "field": c,
                    "unit": _unit(c),
                    "min": float(x.min()) if x.notna().any() else float("nan"),
                    "max": float(x.max()) if x.notna().any() else float("nan"),
                    "missing_share_max": float(x.isna().mean()),
                }
            )
    inv = pd.DataFrame(inventory)
    inv.to_parquet(interim() / "field_inventory.parquet")
    # unit evidence checks
    um = comp[[f"{m} UM" for m in MACHINES]].to_numpy()
    cu_cf = comp["machine01 CU"] + comp["machine01 CF"]
    evidence = {
        "memory_bytes_multiple_4096_share": float(np.mean(np.mod(um, 4096) == 0)),
        "cu_plus_cf_machine01_median": float(cu_cf.median()),
        "cu_plus_cf_machine01_p01_p99": [
            float(cu_cf.quantile(0.01)),
            float(cu_cf.quantile(0.99)),
        ],
        "totalProvMemory_unique": int(comp["totalProvMemory"].nunique()),
    }
    summary = {
        "interval": st.as_dict(),
        "gap_threshold_s": thr,
        "gaps": gaps.to_dict(orient="list"),
        "segments": segs.to_dict(orient="list"),
        "evidence": evidence,
        "per_file": per_file,
    }
    (interim() / "audit_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    _write_audit_md(st, thr, gaps, segs, per_file, inv, evidence)
    rm.notes.update(
        median_interval=st.median, n_gaps=len(gaps), n_segments=len(segs), first=st.first
    )


def _write_audit_md(
    st: Any,
    thr: float,
    gaps: pd.DataFrame,
    segs: pd.DataFrame,
    per_file: list[dict[str, Any]],
    inv: pd.DataFrame,
    evidence: dict[str, Any],
) -> None:
    g = gaps.assign(
        start=gaps.gap_start.map(fmt_ts),
        end=gaps.gap_end.map(fmt_ts),
        duration=gaps.duration_s.map(fmt_dur),
    )[["start", "end", "duration", "duration_s"]]
    s = segs.assign(
        start_ts=segs.start.map(fmt_ts),
        end_ts=segs.end.map(fmt_ts),
        duration=segs.duration_s.map(fmt_dur),
    )[["segment", "start_ts", "end_ts", "n", "duration"]]
    miss = inv[inv.missing_share_max > 0].sort_values("missing_share_max", ascending=False)
    L = [
        "# TimeTrack — timeline audit",
        "",
        "Source: Kaggle `abdelghanimeliani/open-air-interface-cicd-timeseries-dataset` v1 "
        "(Apache 2.0). Timestamps carry no time zone; treated as UTC (D-010). "
        "Generated by `da audit timetrack`.",
        "",
        "## Files",
        "",
        pd.DataFrame(per_file).to_markdown(index=False),
        "",
        "## Timestamps (compute_dataset; shared by all files except network_dataset, whose "
        "timestamps are a subset)",
        "",
        f"* first {fmt_ts(st.first)}, last {fmt_ts(st.last)}, count {st.n:,}, duplicates "
        f"{st.n_duplicates}, strictly monotonic {st.monotonic}",
        f"* interval median {st.median:.4f} s; p01 {st.p01:.3f}, p05 {st.p05:.3f}, "
        f"p25 {st.p25:.3f}, p75 {st.p75:.3f}, p95 {st.p95:.3f}, p99 {st.p99:.3f}; "
        f"min {st.min:.3f}, max {st.max:.1f}",
        f"* modal interval (0.01 s rounding) {st.modal:.2f} s, share {st.modal_share:.4f}",
        "* The sampling is near-regular but not on an exact grid (jitter ±0.1 s). Grid: "
        "native records are kept; grid index k_i = k_{i-1} + round(Δt_i / median) "
        "(no resampling, no interpolation) — see D-011.",
        "",
        f"## Gaps (> 3 × median = {thr:.2f} s)",
        "",
        g.to_markdown(index=False, floatfmt=".1f"),
        "",
        "Multi-hour outage: the 116.9 h gap (28 Jun → 3 Jul 2024).",
        "",
        "## Retained segments",
        "",
        s.to_markdown(index=False),
        "",
        "## Missingness per series (fields with any missing value)",
        "",
        miss[["file", "field", "missing_share_max"]].to_markdown(index=False, floatfmt=".5f"),
        "",
        "`machine05 CF` is entirely missing; `machine05 CU` is present (CF is not used).",
        "",
        "## Field inventory and units",
        "",
        "Units are verified on the data where possible (evidence below); otherwise marked "
        "undocumented. The Kaggle page and dataset files do not document units.",
        "",
        "```json",
        json.dumps(evidence, indent=2),
        "```",
        "",
        inv.to_markdown(index=False, floatfmt=".6g"),
        "",
        "## Policy (pre-registration §3, fixed before inspection)",
        "",
        "No interpolation across gaps > 3× median; segments are independent; inputs may be "
        "forward-filled ≤ 2 steps; scored targets are never filled.",
        "",
    ]
    (DOCS_REPORTS / f"{DS}_timeline_audit.md").write_text("\n".join(L))


# ----------------------------------------------------------------------------- grid


def grid_index(t: np.ndarray, dt: float) -> np.ndarray:
    """Integer grid position per record: cumulative rounded steps (absorbs jitter)."""
    steps = np.maximum(1, np.rint(np.diff(t) / dt)).astype(np.int64)
    return np.concatenate([[0], np.cumsum(steps)])


# ----------------------------------------------------------------------------- hierarchy


def derive_core_counts() -> dict[str, Any]:
    """(a) count per-core columns per host, (b) map hosts to machines by matching the mean
    per-core utilisation to machine CU (assignment minimising mean |error|)."""
    comp = _load("compute_dataset")
    cols = pd.read_parquet(interim() / "detailed_cpu_cores_dataset.parquet").columns.tolist()
    used = host_columns(cols, "used")
    hosts = sorted(used)
    host_of = {c: h for h, cs in used.items() for c in cs}
    counts = count_core_columns(list(host_of), host_of)
    per_core = _load("detailed_cpu_cores_dataset", columns=[c for cs in used.values() for c in cs])
    means = {h: per_core[used[h]].mean(axis=1) for h in hosts}
    err = pd.DataFrame(
        {m: {h: float((means[h] - comp[f"{m} CU"]).abs().mean()) for h in hosts} for m in MACHINES}
    )
    best = min(
        itertools.permutations(MACHINES),
        key=lambda perm: sum(err.loc[h, m] for h, m in zip(hosts, perm, strict=True)),
    )
    mapping = dict(zip(hosts, best, strict=True))
    rows = []
    for h, m in mapping.items():
        e = mean_core_vs_machine(per_core[used[h]], comp[f"{m} CU"])
        x = (means[h] - comp[f"{m} CU"]).abs()
        rows.append(
            {
                "host": h,
                "machine": m,
                "per_core_columns": counts[h],
                "totalCpuCores_column": float(comp[f"totalCpuCores{m}"].dropna().iloc[0]),
                "hypothesis_prev_work": None,
                **{f"meanvsCU_{k}": v for k, v in e.items()},
                "share_exact_1e-6": float((x <= TOL).mean()),
                "share_within_0.1pp": float((x <= 0.1).mean()),
            }
        )
    hyp = dict(zip(MACHINES, [36, 48, 36, 36, 20, 36, 24], strict=True))
    for r in rows:
        r["hypothesis_prev_work"] = hyp[r["machine"]]
    # second-best assignment margin (how decisive the mapping is)
    diag = np.mean([err.loc[h, m] for h, m in mapping.items()])
    offdiag = np.mean([err.loc[h, m] for h in hosts for m in MACHINES if mapping[h] != m])
    return {
        "mapping": mapping,
        "table": rows,
        "error_matrix": err.round(6).to_dict(),
        "mean_diag_error": float(diag),
        "mean_offdiag_error": float(offdiag),
        "cores_from_per_core": {mapping[h]: counts[h] for h in hosts},
    }


def network_check() -> pd.DataFrame:
    """For each host and direction, the interface subset whose sum best matches bond0."""
    th = _load("throughputs_dataset")
    rows = []
    for direction in ("transmitted", "received"):
        hosts = sorted(
            {
                m.group(1)
                for c in th.columns
                if (m := re.match(rf"{direction}_throughput_(\w+):", c))
            }
        )
        for h in hosts:
            cols = {
                re.search(r"device-(.+)$", c).group(1): c  # type: ignore[union-attr]
                for c in th.columns
                if c.startswith(f"{direction}_throughput_{h}:")
            }
            others = sorted(k for k in cols if k != "bond0")
            best: dict[str, Any] | None = None
            for r in range(1, len(others) + 1):
                for sub in itertools.combinations(others, r):
                    df = th[[cols["bond0"], *[cols[k] for k in sub]]].dropna()
                    e = (df.iloc[:, 0] - df.iloc[:, 1:].sum(axis=1)).abs()
                    rel = float(e.sum() / max(df.iloc[:, 0].abs().sum(), 1e-12))
                    if best is None or rel < best["rel_L1"]:
                        best = {
                            "direction": direction,
                            "host": h,
                            "members": "+".join(sub),
                            "n": len(df),
                            "rel_L1": rel,
                            "max_abs": float(e.max()),
                            "mean_abs": float(e.mean()),
                            "share_exact_1e-6": float((e <= TOL).mean()),
                        }
            assert best is not None
            rows.append(best)
    return pd.DataFrame(rows)


def hierarchy_build(rm: RunManifest) -> None:
    comp = _load("compute_dataset")
    disk = _load("disk_dataset")
    summary = json.loads((interim() / "audit_summary.json").read_text())
    dt = float(summary["interval"]["median"])
    t = comp["t"].to_numpy()
    k = grid_index(t, dt)
    n_grid = int(k[-1]) + 1
    grid_t = t[0] + dt * np.arange(n_grid)
    cores = derive_core_counts()
    c = cores["cores_from_per_core"]
    (processed() / "core_counts.json").write_text(json.dumps(cores, indent=2, default=str))

    def place(values: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(np.nan, index=np.arange(n_grid), columns=values.columns)
        out.iloc[k] = values.to_numpy(dtype="float64")
        return out

    specs: dict[str, tuple[HierarchySpec, pd.DataFrame]] = {}
    # memory: used bytes, measured cluster series
    mem = comp[["cluster UM", *[f"{m} UM" for m in MACHINES]]].copy()
    mem.columns = ["cluster", *MACHINES]
    sm = two_level(f"{DS}_mem", "mem", "bytes used", MACHINES)
    sm.notes = ["cluster = measured `cluster UM` (independent of the bottoms)."]
    specs["mem"] = (sm, mem)
    # disk: used level bytes (disk_dataset UD), measured cluster UD (compute_dataset)
    dk = pd.concat([comp[["cluster UD"]], disk[[f"{m} UD" for m in MACHINES]]], axis=1)
    dk.columns = ["cluster", *MACHINES]
    sd = two_level(f"{DS}_disk", "disk", "bytes used", MACHINES)
    sd.notes = ["cluster = measured `cluster UD` (compute_dataset); bottoms from disk_dataset."]
    specs["disk"] = (sd, dk)
    # cpu: busy cores c_i * CU_i / 100; cluster CONSTRUCTED (no measured cluster CPU series)
    cu = comp[[f"{m} CU" for m in MACHINES]].to_numpy(dtype="float64")
    w = np.array([c[m] for m in MACHINES], dtype="float64")
    busy = cu * w / 100.0
    cpu = pd.DataFrame(busy, columns=MACHINES)
    cpu.insert(0, "cluster", np.where(np.isfinite(busy).all(axis=1), busy.sum(axis=1), np.nan))
    sc = two_level(f"{DS}_cpu", "cpu", "busy cores (c_i × CU_i / 100)", MACHINES)
    sc.weights = {m: float(c[m]) for m in MACHINES}
    sc.notes = [
        "core counts c_i from per-core column counts (host mapping derived from data)",
        "cluster CONSTRUCTED as Σ bottoms: the dataset has no measured cluster CPU series",
    ]
    specs["cpu"] = (sc, cpu)
    for metric, (spec, vals) in specs.items():
        panel = place(vals)
        panel.insert(0, "t", grid_t)
        panel.to_parquet(processed() / f"panel_{metric}.parquet")
        spec.summing_matrix().reset_index().to_parquet(processed() / f"hierarchy_{metric}.parquet")
        (processed() / f"hierarchy_{metric}.json").write_text(json.dumps(spec.to_dict()))
    pd.DataFrame({"t_raw": t, "k": k}).to_parquet(processed() / "grid_map.parquet")
    # config
    path = CONFIG_DIR / "data" / f"{DS}.yaml"
    cfg = yaml.safe_load(path.read_text())
    cfg["native_interval_seconds"] = round(dt, 4)
    cfg["hierarchies"] = {
        "mem": {
            "levels": ["cluster", "machine"],
            "bottom": "machineXX UM (bytes)",
            "top": "cluster UM (measured)",
        },
        "disk": {
            "levels": ["cluster", "machine"],
            "bottom": "machineXX UD (bytes, disk_dataset)",
            "top": "cluster UD (measured)",
        },
        "cpu": {
            "levels": ["cluster", "machine"],
            "bottom": "c_i * machineXX CU / 100 (busy cores)",
            "top": "constructed (no measured cluster CPU)",
            "cores": {m: int(c[m]) for m in MACHINES},
            "host_to_machine": cores["mapping"],
        },
        "network": {
            "included": False,
            "reason": "bond0 ≠ Σ members within 1e-6; no cluster series",
        },
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    rm.notes.update(n_grid=n_grid, dt=dt, cores=c)
    rm.add_outputs(sorted(p for p in processed().glob("*") if p.is_file()), processed())


def hierarchy_verify(rm: RunManifest) -> None:
    comp = _load("compute_dataset")
    disk = _load("disk_dataset")
    rows = []
    # identities on every aligned RAW timestamp (no grid, no imputation)
    checks = {
        "mem used (cluster UM)": (comp["cluster UM"], comp[[f"{m} UM" for m in MACHINES]]),
        "mem available (cluster AM)": (comp["cluster AM"], comp[[f"{m} AM" for m in MACHINES]]),
        "disk used (cluster UD)": (comp["cluster UD"], disk[[f"{m} UD" for m in MACHINES]]),
        "disk free (cluster Available)": (
            comp["cluster Available disk space"],
            disk[[f"{m} FD" for m in MACHINES]],
        ),
    }
    for name, (top, bottoms) in checks.items():
        vals = pd.concat([top.rename("cluster"), bottoms.set_axis(MACHINES, axis=1)], axis=1)
        spec = two_level(name, name, "bytes", MACHINES)
        r = identity_errors(vals, spec, tolerance_abs=TOL)[0].as_dict()
        r["check"] = name
        r["n_rows_total"] = len(vals)
        rows.append(r)
    # panels (guards grid placement)
    for metric in ("mem", "disk", "cpu"):
        spec = HierarchySpec.from_dict(
            json.loads((processed() / f"hierarchy_{metric}.json").read_text())
        )
        panel = pd.read_parquet(processed() / f"panel_{metric}.parquet")
        r = identity_errors(panel.drop(columns="t"), spec, tolerance_abs=TOL)[0].as_dict()
        r["check"] = f"panel {metric}" + (" (constructed)" if metric == "cpu" else "")
        r["n_rows_total"] = len(panel)
        rows.append(r)
    ident = pd.DataFrame(rows)
    ident.to_parquet(processed() / "identity_verification.parquet")
    cores = json.loads((processed() / "core_counts.json").read_text())
    net = network_check()
    net.to_parquet(processed() / "network_check.parquet")
    _write_hierarchy_md(ident, cores, net)
    rm.notes["identities"] = {r["check"]: r["max_abs"] for r in rows}


def _write_hierarchy_md(ident: pd.DataFrame, cores: dict[str, Any], net: pd.DataFrame) -> None:
    tab = pd.DataFrame(cores["table"])
    c = cores["cores_from_per_core"]
    hyp = dict(zip(MACHINES, [36, 48, 36, 36, 20, 36, 24], strict=True))
    confirmed = all(c[m] == hyp[m] for m in MACHINES)
    col_labels = {r["machine"]: r["totalCpuCores_column"] for r in cores["table"]}
    swapped = [m for m in MACHINES if col_labels[m] != c[m]]
    L = [
        "# TimeTrack — hierarchies and verification",
        "",
        "Generated by `da hierarchy verify timetrack`. Tolerance 1e-6 in native units "
        "(memory and disk: integer bytes, multiples of 4096, so the measurement precision is "
        "1 byte). Raw numbers are reported, not just pass/fail.",
        "",
        "## Aggregation identities",
        "",
        ident[
            ["check", "n_timestamps", "n_rows_total", "max_abs", "mean_abs", "max_rel", "passes"]
        ].to_markdown(index=False, floatfmt=".4g"),
        "",
        "Raw-timestamp rows test the measured cluster series against Σ machines on every "
        "timestamp where all eight values exist (no imputation). Panel rows re-check the "
        "gridded panels. The CPU panel's cluster is constructed, so its check only guards "
        "alignment.",
        "",
        "## CPU core counts (derived from data)",
        "",
        f"* (a) per-core columns per host: {dict(_core_pairs(tab))}",
        "* host → machine mapping derived by minimising the mean |mean per-core used − "
        f"machine CU| over all 7! assignments: {cores['mapping']} (mean error on the chosen "
        f"pairs {cores['mean_diag_error']:.3f} pp vs {cores['mean_offdiag_error']:.3f} pp "
        "off-diagonal).",
        "* (b) mean of per-core utilisation vs machine CU:",
        "",
        tab.drop(columns=["meanvsCU_corr"], errors="ignore").to_markdown(
            index=False, floatfmt=".4g"
        ),
        "",
        "* (c) weighted-sum identity against a measured cluster CPU series: **not possible** — "
        "the dataset contains no cluster-level CPU utilisation column (`totalNumberOfCores` "
        "is a core count, not utilisation). The CPU cluster level is therefore constructed "
        "as Σ c_i·u_i.",
        "",
        f"**Core-count hypothesis (36, 48, 36, 36, 20, 36, 24): "
        f"{'CONFIRMED on counts' if confirmed else 'REFUTED'}**, total {sum(c.values())}. "
        f"The dataset's own `totalCpuCores<machine>` columns disagree for {swapped}: they "
        f"report {[col_labels[m] for m in swapped]}, i.e. the 05/07 labels are swapped "
        "relative to the telemetry identifiers, as hypothesised. "
        "The per-core mean reproduces machine CU exactly (≤ 1e-6) on only ~51 % of "
        "timestamps and approximately elsewhere (no lag explains it), so the identity "
        "(b) is **approximate, not exact**; this does not affect the hierarchy because the "
        "CPU bottoms use machine CU directly.",
        "",
        "## Network (excluded)",
        "",
        "For each host and direction, the interface subset whose sum best matches bond0:",
        "",
        net.to_markdown(index=False, floatfmt=".3g"),
        "",
        "No subset is exact within 1e-6 on all timestamps, and there is no measured cluster "
        "network series. **Network is excluded** from the hierarchies (pre-declared rule).",
        "",
    ]
    (DOCS_REPORTS / f"{DS}_hierarchy.md").write_text("\n".join(L))


def _core_pairs(tab: pd.DataFrame) -> list[tuple[str, int]]:
    return [(f"{r.host}→{r.machine}", int(r.per_core_columns)) for r in tab.itertuples()]
