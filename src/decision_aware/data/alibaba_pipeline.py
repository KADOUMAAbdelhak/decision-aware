"""Alibaba v2018: timeline audit, machine selection, hierarchy build and verification."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from rich.console import Console

from decision_aware.config import load_dataset_config
from decision_aware.data.timeline import fmt_dur
from decision_aware.hierarchy.spec import HierarchySpec, three_level
from decision_aware.hierarchy.verify import aggregate_nan_safe, identity_errors
from decision_aware.manifest import RunManifest, sha256_file
from decision_aware.settings import CONFIG_DIR, DOCS_REPORTS, data_paths

console = Console()
DS = "alibaba2018"
GAP_FACTOR = 3.0

UNITS = {
    "machine_id": "identifier (m_<n>)",
    "time_stamp": "seconds since trace start (schema: 'time stamp, in second'); float",
    "cpu_util_percent": "% of the machine's CPU capacity, [0, 100] (schema)",
    "mem_util_percent": "% of the machine's (normalised) memory, [0, 100] (schema)",
    "mem_gps": "normalised memory bandwidth, [0, 100] (schema)",
    "mkpi": "cache misses per thousand instructions (schema)",
    "net_in": "normalised incoming network traffic, [0, 100] (schema)",
    "net_out": "normalised outgoing network traffic, [0, 100] (schema)",
    "disk_io_percent": "[0, 100]; abnormal values -1 or 101 (schema)",
}


def interim() -> Path:
    return data_paths().interim / DS


def processed() -> Path:
    p = data_paths().processed / DS
    p.mkdir(parents=True, exist_ok=True)
    return p


def _con() -> duckdb.DuckDBPyConnection:
    tmp = interim() / "duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{tmp}'")
    con.execute("SET memory_limit='10GB'")
    con.execute("SET threads=6")
    con.execute(f"CREATE VIEW u AS SELECT * FROM '{interim() / 'machine_usage.parquet'}'")
    con.execute(f"CREATE VIEW meta AS SELECT * FROM '{interim() / 'machine_meta.parquet'}'")
    return con


def _q(con: duckdb.DuckDBPyConnection, sql: str) -> pd.DataFrame:
    return con.execute(sql).df()


# ----------------------------------------------------------------------------- audit


def _raw_order(path: Path) -> dict[str, int]:
    """Stream the Parquet (raw CSV order) and count ordering properties."""
    pf = pq.ParquetFile(path)
    prev_m, prev_t = None, None
    nonincr = equal = runs = rows = 0
    for batch in pf.iter_batches(batch_size=2_000_000, columns=["machine_id", "time_stamp"]):
        m = batch.column(0).to_numpy(zero_copy_only=False)
        t = batch.column(1).to_numpy(zero_copy_only=False)
        if prev_m is not None:
            m = np.concatenate([[prev_m], m])
            t = np.concatenate([[prev_t], t])
        same = m[1:] == m[:-1]
        dtt = t[1:] - t[:-1]
        nonincr += int(np.sum(same & (dtt < 0)))
        equal += int(np.sum(same & (dtt == 0)))
        runs += int(np.sum(~same))
        rows += batch.num_rows
        prev_m, prev_t = m[-1], t[-1]
    return {
        "rows": rows,
        "machine_runs": runs + 1,
        "same_machine_decreasing_steps": nonincr,
        "same_machine_equal_steps": equal,
    }


def audit(rm: RunManifest) -> None:
    con = _con()
    rm.add_inputs([interim() / "machine_usage.parquet", interim() / "machine_meta.parquet"])
    res: dict[str, Any] = {}
    console.print("field inventory …")
    num = [c for c in UNITS if c not in ("machine_id",)]
    inv = []
    for c in num:
        r = _q(
            con,
            f"""SELECT count(*) n, count({c}) non_null, min({c}) mn, max({c}) mx, avg({c}) mean,
                sum(CASE WHEN {c} < 0 THEN 1 ELSE 0 END) n_neg,
                sum(CASE WHEN {c} > 100 THEN 1 ELSE 0 END) n_gt100 FROM u""",
        ).iloc[0]
        inv.append({"field": c, **r.to_dict(), "unit": UNITS[c]})
    inv_df = pd.DataFrame(inv)
    res["n_rows"] = int(inv_df.n.iloc[0])
    meta = _q(con, "SELECT * FROM meta")
    res["n_machines_meta"] = int(meta.machine_id.nunique())
    res["n_machines_usage"] = int(_q(con, "SELECT count(DISTINCT machine_id) n FROM u").n.iloc[0])
    res["frac_ts"] = float(
        _q(
            con, "SELECT avg(CASE WHEN time_stamp <> floor(time_stamp) THEN 1 ELSE 0 END) f FROM u"
        ).f.iloc[0]
    )
    console.print("raw order …")
    res["raw_order"] = _raw_order(interim() / "machine_usage.parquet")
    console.print("per-machine intervals (window over all rows) …")
    con.execute(
        """CREATE TABLE d AS SELECT machine_id, time_stamp,
           time_stamp - lag(time_stamp) OVER (PARTITION BY machine_id ORDER BY time_stamp) AS dt
           FROM u"""
    )
    res["duplicates_machine_ts"] = int(_q(con, "SELECT count(*) n FROM d WHERE dt = 0").n.iloc[0])
    pooled = _q(
        con,
        """SELECT count(dt) n, min(dt) mn, max(dt) mx,
           quantile_cont(dt, [0.01,0.05,0.25,0.5,0.75,0.95,0.99]) q FROM d WHERE dt > 0""",
    ).iloc[0]
    res["pooled_interval"] = {
        "n": int(pooled.n),
        "min": float(pooled.mn),
        "max": float(pooled.mx),
        **dict(
            zip(
                ["p01", "p05", "p25", "median", "p75", "p95", "p99"],
                map(float, pooled.q),
                strict=True,
            )
        ),
    }
    modal = _q(
        con,
        """SELECT round(dt) r, count(*) n FROM d WHERE dt > 0 GROUP BY 1 ORDER BY 2 DESC LIMIT 8""",
    )
    modal["share"] = modal.n / res["pooled_interval"]["n"]
    per_m = _q(
        con,
        """SELECT machine_id, count(*) n, min(time_stamp) first, max(time_stamp) last,
           median(dt) med_dt, max(dt) max_dt FROM d GROUP BY 1""",
    )
    med_global = res["pooled_interval"]["median"]
    thr = GAP_FACTOR * med_global
    gaps = _q(
        con,
        f"""SELECT machine_id, time_stamp - dt AS gap_start, time_stamp AS gap_end, dt AS duration
            FROM d WHERE dt > {thr} ORDER BY duration DESC""",
    )
    gaps.to_parquet(interim() / "gaps.parquet")
    per_m = per_m.merge(
        gaps.groupby("machine_id")
        .agg(
            n_gaps=("duration", "size"), gap_total=("duration", "sum"), gap_max=("duration", "max")
        )
        .reset_index(),
        on="machine_id",
        how="left",
    ).fillna({"n_gaps": 0, "gap_total": 0.0, "gap_max": 0.0})
    # coverage on the proposed grid (native median, rounded to whole seconds)
    dtg = float(max(1.0, round(med_global)))
    t0 = float(_q(con, "SELECT min(time_stamp) t FROM u").t.iloc[0])
    t1 = float(_q(con, "SELECT max(time_stamp) t FROM u").t.iloc[0])
    n_bins = int(np.floor((t1 - t0) / dtg)) + 1
    cov = _q(
        con,
        f"""SELECT machine_id, count(DISTINCT floor((time_stamp - {t0}) / {dtg})) bins
            FROM u GROUP BY 1""",
    )
    cov["coverage"] = cov.bins / n_bins
    per_m = per_m.merge(cov[["machine_id", "coverage"]], on="machine_id")
    per_m.to_parquet(interim() / "per_machine_timeline.parquet")
    # cluster-wide coverage per 5-minute bin (outage detection)
    bins5 = _q(
        con,
        f"""SELECT floor((time_stamp - {t0}) / 300) b, count(DISTINCT machine_id) m
            FROM u GROUP BY 1 ORDER BY 1""",
    )
    bins5.to_parquet(interim() / "coverage_5min.parquet")
    res.update(
        t0=t0,
        t1=t1,
        grid_dt=dtg,
        n_bins=n_bins,
        gap_threshold=thr,
        n_gaps=len(gaps),
        n_gaps_ge_1h=int((gaps.duration >= 3600).sum()),
    )
    (interim() / "audit_summary.json").write_text(json.dumps(res, indent=2, default=str))
    _write_audit_md(res, inv_df, modal, per_m, gaps, bins5, meta)
    rm.notes.update({k: v for k, v in res.items() if not isinstance(v, dict)})


def _write_audit_md(
    res: dict[str, Any],
    inv: pd.DataFrame,
    modal: pd.DataFrame,
    per_m: pd.DataFrame,
    gaps: pd.DataFrame,
    bins5: pd.DataFrame,
    meta: pd.DataFrame,
) -> None:
    pi = res["pooled_interval"]
    ro = res["raw_order"]
    L: list[str] = [
        "# Alibaba cluster-trace-v2018 — timeline audit",
        "",
        "Tables: `machine_usage`, `machine_meta` only. Generated by `da audit alibaba2018`.",
        "",
        "## Field inventory (machine_usage)",
        "",
        "Units come from the official `schema.txt`; ranges below are verified on the data.",
        "",
        inv.to_markdown(index=False, floatfmt=".4g"),
        "",
        f"* rows: {res['n_rows']:,}; machines in usage: {res['n_machines_usage']:,}; "
        f"machines in meta: {res['n_machines_meta']:,}",
        f"* share of non-integer timestamps: {res['frac_ts']:.4g}",
        "",
        "## Timestamps",
        "",
        f"* first / last: {res['t0']:.0f} s / {res['t1']:.0f} s since trace start "
        f"(span {fmt_dur(res['t1'] - res['t0'])}); the trace gives no absolute date, so the "
        "time axis is relative (anchored at 1970-01-01 UTC in processed files).",
        f"* duplicate (machine, timestamp) pairs: {res['duplicates_machine_ts']:,}",
        f"* raw-order: {ro['machine_runs']:,} machine runs for {res['n_machines_usage']:,} "
        f"machines; same-machine decreasing steps {ro['same_machine_decreasing_steps']:,}; "
        f"same-machine equal steps {ro['same_machine_equal_steps']:,}",
        "",
        "### Sampling interval (per machine, pooled; positive steps)",
        "",
        pd.DataFrame([pi]).to_markdown(index=False, floatfmt=".4g"),
        "",
        "Most frequent intervals (rounded to 1 s):",
        "",
        modal.to_markdown(index=False, floatfmt=".4g"),
        "",
        "Per-machine median interval distribution:",
        "",
        per_m.med_dt.describe(percentiles=[0.01, 0.05, 0.5, 0.95, 0.99])
        .to_frame()
        .T.to_markdown(index=False, floatfmt=".4g"),
        "",
        f"Regular grid? The pooled median is {pi['median']:.4g} s; proposed common grid "
        f"dt = {res['grid_dt']:g} s (native median rounded), values = mean over "
        "[g, g+dt) per machine.",
        "",
        f"## Gaps (> 3 × median interval = {res['gap_threshold']:.4g} s)",
        "",
        f"* total gaps: {res['n_gaps']:,}; gaps ≥ 1 h: {res['n_gaps_ge_1h']:,}",
        "* machines by number of gaps:",
        "",
        per_m.n_gaps.describe(percentiles=[0.5, 0.9, 0.99])
        .to_frame()
        .T.to_markdown(index=False, floatfmt=".4g"),
        "",
        "Longest 25 gaps:",
        "",
        gaps.head(25).to_markdown(index=False, floatfmt=".6g"),
        "",
    ]
    nm = res["n_machines_usage"]
    low = bins5[bins5.m < 0.9 * nm]
    L += [
        "### Cluster-wide coverage (machines reporting per 5-min bin)",
        "",
        f"* 5-min bins: {len(bins5)}; median machines reporting {bins5.m.median():.0f}; "
        f"min {bins5.m.min()}; bins with < 90 % of machines: {len(low)}",
        "",
    ]
    if len(low):
        L += [
            "Bins with < 90 % of machines reporting (multi-bin runs are outages):",
            "",
            low.assign(t_start=low.b * 300 + res["t0"]).head(60).to_markdown(index=False),
            "",
        ]
    cov = per_m.coverage
    L += [
        "## Missingness per series (coverage on the proposed grid)",
        "",
        cov.describe(percentiles=[0.01, 0.05, 0.25, 0.5])
        .to_frame()
        .T.to_markdown(index=False, floatfmt=".4g"),
        "",
        f"* machines with coverage ≥ 99 %: {(cov >= 0.99).sum():,} of {len(cov):,}",
        f"* machines with no gap > 3× median: {(per_m.n_gaps == 0).sum():,}",
        "",
        "## machine_meta",
        "",
        f"* records {len(meta):,}; machines {meta.machine_id.nunique():,}; "
        f"status values {meta.status.value_counts().to_dict()}",
        f"* cpu_num values {sorted(meta.cpu_num.unique().tolist())}; mem_size values "
        f"{sorted(meta.mem_size.unique().tolist())} (normalised, [0, 100])",
        "",
        "## Policy (pre-registration §3, fixed before inspection)",
        "",
        "No interpolation across gaps > 3× median interval; segments separated by such gaps are "
        "independent; short gaps may be forward-filled by at most 2 steps for model inputs only, "
        "never for scored targets.",
        "",
        "**Aggregate levels are constructed from the machine bottoms**; Alibaba v2018 has no "
        "independently measured cluster or domain series.",
        "",
    ]
    (DOCS_REPORTS / f"{DS}_timeline_audit.md").write_text("\n".join(L))


# ----------------------------------------------------------------------------- hierarchy


def _meta_domains(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return _q(
        con,
        """SELECT machine_id,
                  count(DISTINCT failure_domain_1) n_fd1, any_value(failure_domain_1) fd1,
                  count(DISTINCT failure_domain_2) n_fd2, any_value(failure_domain_2) fd2,
                  count(DISTINCT status) n_status, any_value(status) status,
                  any_value(cpu_num) cpu_num, any_value(mem_size) mem_size,
                  count(DISTINCT cpu_num) n_cpu, count(DISTINCT mem_size) n_mem
           FROM meta GROUP BY 1""",
    )


def domain_structure(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    md = _meta_domains(con)
    out: dict[str, Any] = {}
    for f in ("fd1", "fd2"):
        sizes = md.groupby(f, dropna=False).size()
        out[f] = {
            "cardinality": int(sizes.size),
            "null_machines": int(md[f].isna().sum()),
            "machines_per_domain": sizes.describe().round(2).to_dict(),
            "domains_ge5": int((sizes >= 5).sum()),
            "stable_over_time": bool((md[f"n_{f}"] <= 1).all()),
        }
    sub = md.dropna(subset=["fd1", "fd2"])
    out["fd1_in_fd2"] = bool((sub.groupby("fd1").fd2.nunique() == 1).all())
    out["fd2_in_fd1"] = bool((sub.groupby("fd2").fd1.nunique() == 1).all())
    out["n_fd1_spanning_several_fd2"] = int((sub.groupby("fd1").fd2.nunique() > 1).sum())
    out["n_fd2_spanning_several_fd1"] = int((sub.groupby("fd2").fd1.nunique() > 1).sum())
    return out


def hierarchy_build(rm: RunManifest) -> None:
    cfg = load_dataset_config(DS)
    sel = cfg.selection
    con = _con()
    summary = json.loads((interim() / "audit_summary.json").read_text())
    md = _meta_domains(con)
    struct = domain_structure(con)
    dt = float(sel.get("grid_dt", summary["grid_dt"]))
    period = sel.get("period", [summary["t0"], summary["t1"]])
    p0, p1 = float(period[0]), float(period[1])
    n_grid = int(np.floor((p1 - p0) / dt)) + 1
    max_run = int(sel.get("max_empty_run", 2))
    min_cov = float(sel.get("min_coverage", 0.99))
    # --- per-machine coverage and longest empty-bin run on the grid, inside the period ---
    per_m = _q(
        con,
        f"""WITH b AS (SELECT DISTINCT machine_id,
                         CAST(floor((time_stamp - {p0}) / {dt}) AS BIGINT) k
                  FROM u WHERE time_stamp >= {p0} AND time_stamp <= {p1}),
             g AS (SELECT machine_id, k,
                          k - lag(k) OVER (PARTITION BY machine_id ORDER BY k) - 1 AS miss
                   FROM b)
            SELECT machine_id, count(*) / {n_grid} AS coverage,
                   greatest(max(coalesce(miss, 0)), min(k), {n_grid - 1} - max(k)) AS max_empty_run
            FROM g GROUP BY 1""",
    )
    # --- eligibility (rules: pre-registration §3 as amended by D-008) ---
    df = md.merge(per_m, on="machine_id", how="inner")
    status_ok = (df.n_status == 1) & (df.status == "USING")
    dom_ok_m = (df.n_fd1 == 1) & df.fd1.notna()
    cov_ok = df.coverage >= min_cov
    gap_ok = df.max_empty_run <= max_run
    df["eligible"] = status_ok & dom_ok_m & cov_ok & gap_ok
    counts = {
        "machines_meta": len(md),
        "machines_with_usage_in_period": len(df),
        "status_stable_using": int(status_ok.sum()),
        "domain_stable": int(dom_ok_m.sum()),
        "coverage_ge_min": int(cov_ok.sum()),
        "no_gap_gt_3dt": int(gap_ok.sum()),
        "eligible": int(df.eligible.sum()),
    }
    level = sel.get("domain_field", "fd1")
    min_dom = int(sel.get("min_machines_per_domain", 5))
    dom_sizes = df[df.eligible].groupby(level).size()
    dom_ok = sorted(dom_sizes[dom_sizes >= min_dom].index.tolist())
    rng = np.random.default_rng(int(sel["seed"]))
    order = list(rng.permutation(dom_ok))
    target_min = int(sel.get("target_bottom_min", 200))
    target_max = int(sel.get("target_bottom_max", 500))
    chosen, n = [], 0
    for d in order:
        k = int(dom_sizes[d])
        if n + k > target_max:
            continue
        chosen.append(d)
        n += k
        if n >= target_min:
            break
    sel_df = df[df.eligible & df[level].isin(chosen)].sort_values("machine_id")
    machines = sel_df.machine_id.tolist()
    mapping = {
        m: f"{level}_{int(d) if isinstance(d, float | np.floating) else d}"
        for m, d in zip(sel_df.machine_id, sel_df[level], strict=True)
    }
    console.print(f"selected {len(machines)} machines in {len(chosen)} domains")
    # --- resample to the grid (mean over [g, g+dt)) ---
    con.register("selm", pd.DataFrame({"machine_id": machines}))
    g = _q(
        con,
        f"""SELECT machine_id, CAST(floor((time_stamp - {p0}) / {dt}) AS BIGINT) k,
                  avg(cpu_util_percent) cpu, avg(mem_util_percent) mem, count(*) n_raw
           FROM u WHERE machine_id IN (SELECT machine_id FROM selm)
             AND time_stamp >= {p0} AND time_stamp <= {p1}
           GROUP BY 1, 2""",
    )
    t = p0 + dt * np.arange(n_grid)
    cpu_num = dict(zip(md.machine_id, md.cpu_num, strict=True))
    mem_size = dict(zip(md.machine_id, md.mem_size, strict=True))
    panels: dict[str, pd.DataFrame] = {}
    for metric, col, weight, unit in (
        ("cpu", "cpu", cpu_num, "busy cores (cpu_num × cpu_util_percent / 100)"),
        ("mem", "mem", mem_size, "normalised memory units (mem_size × mem_util_percent / 100)"),
    ):
        wide = g.pivot(index="k", columns="machine_id", values=col).reindex(
            index=np.arange(n_grid), columns=machines
        )
        w = np.array([float(weight[m]) for m in machines])
        bottoms = wide.to_numpy(dtype="float64") * w / 100.0
        spec = three_level(f"{DS}_{metric}", metric, unit, mapping, group_level="domain")
        spec.weights = {m: float(weight[m]) for m in machines}
        spec.notes = [
            "Aggregates constructed from bottoms (no independently measured aggregate).",
            f"grid dt={dt:g}s, mean over [g, g+dt); NaN where a machine has no sample.",
        ]
        S = spec.summing_matrix()
        # aggregates: NaN if any child is NaN (no imputation); bottoms keep their own values
        agg = aggregate_nan_safe(bottoms, S.to_numpy(dtype="float64"))
        panel = pd.DataFrame(agg, columns=[n for _, n in S.index])
        panel.insert(0, "t", t)
        panels[metric] = panel
        panel.to_parquet(processed() / f"panel_{metric}.parquet")
        S.reset_index().to_parquet(processed() / f"hierarchy_{metric}.parquet")
        (processed() / f"hierarchy_{metric}.json").write_text(json.dumps(spec.to_dict()))
    sel_out = {
        "rules": {
            "status": "single status value 'USING' over all meta records",
            "domain_stable": "single failure-domain value over all meta records",
            "min_coverage": sel.get("min_coverage", 0.99),
            "no_gap_gt": f"no run of > {max_run} empty {dt:g}-s grid bins (gap > 3 x grid dt) "
            "inside the period, including period start/end",
            "period_rule": "post-outage window with near-complete cluster-wide reporting (D-008)",
            "domain_field": level,
            "min_machines_per_domain": min_dom,
            "seed": int(sel["seed"]),
            "target": [target_min, target_max],
            "stop_rule": "add whole domains in seeded random order (skip a domain that would "
            "exceed the max) until the bottom count reaches the min target",
        },
        "counts": counts,
        "eligible_domains": len(dom_ok),
        "domains_selected": [str(c) for c in chosen],
        "n_domains_selected": len(chosen),
        "n_machines_selected": len(machines),
        "domain_sizes_selected": {str(d): int(dom_sizes[d]) for d in chosen},
        "domain_structure": struct,
        "grid_dt": dt,
        "period": [p0, p1],
        "n_grid": n_grid,
    }
    (processed() / "selection.json").write_text(json.dumps(sel_out, indent=2, default=str))
    _update_config(sel_out, mapping, panels)
    rm.notes.update({"n_machines": len(machines), "n_domains": len(chosen)})
    rm.add_outputs(sorted(processed().glob("*")), processed())


def _update_config(sel_out: dict[str, Any], mapping: dict[str, str], panels: dict) -> None:
    import yaml

    path = CONFIG_DIR / "data" / f"{DS}.yaml"
    cfg = yaml.safe_load(path.read_text())
    cfg["native_interval_seconds"] = sel_out["grid_dt"]
    cfg["hierarchies"] = {
        m: {
            "levels": ["cluster", "domain", "machine"],
            "domain_field": sel_out["rules"]["domain_field"],
            "n_nodes": {
                "cluster": 1,
                "domain": sel_out["n_domains_selected"],
                "machine": sel_out["n_machines_selected"],
            },
            "bottom": "cpu_num*cpu_util_percent/100"
            if m == "cpu"
            else "mem_size*mem_util_percent/100",
            "processed": f"processed/{DS}/hierarchy_{m}.parquet",
        }
        for m in panels
    }
    cfg["selection"]["domains_selected"] = sel_out["domains_selected"]
    cfg["selection"]["machine_to_domain"] = dict(sorted(mapping.items()))
    path.write_text(yaml.safe_dump(cfg, sort_keys=False))


def hierarchy_verify(rm: RunManifest) -> None:
    rows = []
    for metric in ("cpu", "mem"):
        spec = HierarchySpec.from_dict(
            json.loads((processed() / f"hierarchy_{metric}.json").read_text())
        )
        panel = pd.read_parquet(processed() / f"panel_{metric}.parquet")
        rm.add_inputs([processed() / f"panel_{metric}.parquet"], processed())
        # recompute bottoms independently from interim data to guard alignment bugs
        for r in identity_errors(panel.drop(columns="t"), spec, tolerance_abs=1e-6):
            rows.append({"metric": metric, **r.as_dict()})
    df = pd.DataFrame(rows)
    # independent alignment check: recompute cluster and domain values straight from the raw
    # usage table (different code path: SQL group-by per grid bin) at sampled grid points
    con = _con()
    sel = json.loads((processed() / "selection.json").read_text())
    p0, dt = float(sel["period"][0]), float(sel["grid_dt"])
    rng = np.random.default_rng(0)
    spec = HierarchySpec.from_dict(json.loads((processed() / "hierarchy_cpu.json").read_text()))
    con.register(
        "mapdf",
        pd.DataFrame(
            {"machine_id": spec.bottoms, "domain": [spec.levels["domain"][b] for b in spec.bottoms]}
        ),
    )
    cpu_p = pd.read_parquet(processed() / "panel_cpu.parquet")
    mem_p = pd.read_parquet(processed() / "panel_mem.parquet")
    ks = np.sort(rng.choice(len(cpu_p), size=min(500, len(cpu_p)), replace=False))
    con.register("ks", pd.DataFrame({"k": ks}))
    raw = _q(
        con,
        f"""WITH b AS (
              SELECT u.machine_id, CAST(floor((time_stamp - {p0}) / {dt}) AS BIGINT) k,
                     avg(cpu_util_percent) cpu, avg(mem_util_percent) mem
              FROM u JOIN mapdf USING (machine_id)
              WHERE CAST(floor((time_stamp - {p0}) / {dt}) AS BIGINT) IN (SELECT k FROM ks)
              GROUP BY 1, 2)
            SELECT b.k, m.domain, count(*) n, sum(b.cpu * meta1.cpu_num / 100.0) cpu,
                   sum(b.mem * meta1.mem_size / 100.0) mem
            FROM b JOIN mapdf m USING (machine_id)
            JOIN (SELECT machine_id, any_value(cpu_num) cpu_num, any_value(mem_size) mem_size
                  FROM meta GROUP BY 1) meta1 USING (machine_id)
            GROUP BY 1, 2""",
    )
    size = pd.Series([spec.levels["domain"][b] for b in spec.bottoms]).value_counts()
    raw = raw[raw.n == raw.domain.map(size)]  # complete bins only (no imputation)
    errs = []
    for _, r in raw.iterrows():
        k = int(r.k)
        errs.append(abs(cpu_p.at[k, r.domain] - r.cpu))
        errs.append(abs(mem_p.at[k, r.domain] - r.mem))
    rm.notes["raw_recompute_checks"] = len(errs)
    rm.notes["raw_recompute_max_abs"] = float(max(errs)) if errs else None
    df.attrs["raw_recompute"] = (len(errs), float(max(errs)) if errs else float("nan"))
    out = processed() / "identity_verification.parquet"
    df.to_parquet(out)
    rm.add_outputs([out], processed())
    _write_hierarchy_md(df, sel)
    rm.notes["all_pass"] = bool(df.passes.all())
    rm.notes["panel_sha256"] = {
        m: sha256_file(processed() / f"panel_{m}.parquet") for m in ("cpu", "mem")
    }


def _write_hierarchy_md(df: pd.DataFrame, sel: dict[str, Any]) -> None:
    st = sel["domain_structure"]
    L = [
        "# Alibaba v2018 — hierarchy (machine → failure domain → cluster)",
        "",
        "## Failure-domain structure (machine_meta)",
        "",
        "```json",
        json.dumps(st, indent=2),
        "```",
        "",
        "## Selection",
        "",
        "```json",
        json.dumps(
            {
                k: sel[k]
                for k in (
                    "rules",
                    "counts",
                    "eligible_domains",
                    "n_domains_selected",
                    "n_machines_selected",
                    "domain_sizes_selected",
                    "grid_dt",
                    "period",
                    "n_grid",
                )
            },
            indent=2,
        ),
        "```",
        "",
        "## Identity verification (constructed hierarchy; guards alignment bugs)",
        "",
        "Aggregates are constructed as S·bottoms, so the identity holds by construction; the "
        "check recomputes it from the stored panel. Tolerance 1e-6 in native units.",
        "",
        df.groupby(["metric", "level"])
        .agg(
            nodes=("node", "size"),
            n_timestamps=("n_timestamps", "min"),
            max_abs=("max_abs", "max"),
            max_rel=("max_rel", "max"),
            all_pass=("passes", "all"),
        )
        .reset_index()
        .to_markdown(index=False, floatfmt=".3g"),
        "",
        "Independent alignment check (domain values recomputed directly from raw "
        "`machine_usage` rows by SQL at 500 random grid points, complete bins only): "
        f"{df.attrs['raw_recompute'][0]} comparisons, max |error| = "
        f"{df.attrs['raw_recompute'][1]:.3g}.",
        "",
    ]
    (DOCS_REPORTS / f"{DS}_hierarchy.md").write_text("\n".join(L))
