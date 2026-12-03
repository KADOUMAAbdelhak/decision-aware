"""Alibaba Cluster Trace v2018 — ``machine_meta`` and ``machine_usage`` only.

Source: https://github.com/alibaba/clusterdata/tree/master/cluster-trace-v2018
(download base URL and SHA-256 checksums taken from ``trace_2018.md`` / ``fetchData.sh`` there).
Batch and container tables are deliberately NOT downloaded.
"""

from __future__ import annotations

import tarfile
from pathlib import Path

import duckdb
from rich.console import Console

from decision_aware.data.download import (
    ensure_space,
    http_download,
    remote_size,
    verify_sha256,
    write_raw_manifest,
)
from decision_aware.manifest import RunManifest, combined_hash, file_entries, is_cached, write_stamp
from decision_aware.settings import data_paths, is_appledouble

console = Console()

BASE_URL = "http://aliopentrace.oss-cn-beijing.aliyuncs.com/v2018Traces"
README_URL = "https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md"
# Published checksums from trace_2018.md ("separate files").
PUBLISHED_SHA256 = {
    "machine_meta.tar.gz": "b5b1b786b22cd413a3674b8f2ebfb2f02fac991c95df537f363ef2797c8f6d55",
    "machine_usage.tar.gz": "3e6ee87fd204bb85b9e234c5c75a5096580fdabc8f085b224033080090753a7a",
}
# Column names from schema.txt (the CSVs have no header row).
META_COLS = {
    "machine_id": "VARCHAR",
    "time_stamp": "BIGINT",
    "failure_domain_1": "BIGINT",
    "failure_domain_2": "VARCHAR",
    "cpu_num": "BIGINT",
    "mem_size": "BIGINT",
    "status": "VARCHAR",
}
USAGE_COLS = {
    "machine_id": "VARCHAR",
    "time_stamp": "DOUBLE",
    "cpu_util_percent": "BIGINT",
    "mem_util_percent": "BIGINT",
    "mem_gps": "DOUBLE",
    "mkpi": "BIGINT",
    "net_in": "DOUBLE",
    "net_out": "DOUBLE",
    "disk_io_percent": "DOUBLE",
}
# Expansion estimate used only for the free-space check before extraction (README: ~5.8×).
EXTRACT_FACTOR = 8


def raw_dir() -> Path:
    return data_paths().raw / "alibaba2018"


def download(rm: RunManifest) -> None:
    out_dir = raw_dir()
    sizes = {name: remote_size(f"{BASE_URL}/{name}") for name in PUBLISHED_SHA256}
    total = sum(sizes.values())
    free = ensure_space(out_dir, total)  # extraction space is checked again in ingest
    console.print(f"remote sizes {sizes}; free {free / 1e9:.1f} GB")
    files = []
    for name, size in sizes.items():
        dest = http_download(f"{BASE_URL}/{name}", out_dir / name, size)
        digest, ok = verify_sha256(dest, PUBLISHED_SHA256[name])
        if not ok:
            raise RuntimeError(f"{name}: SHA-256 {digest} != published {PUBLISHED_SHA256[name]}")
        files.append(
            {
                "file": name,
                "url": f"{BASE_URL}/{name}",
                "bytes": dest.stat().st_size,
                "remote_content_length": size,
                "sha256": digest,
                "published_sha256": PUBLISHED_SHA256[name],
                "checksum_verified": True,
            }
        )
    write_raw_manifest(
        out_dir,
        "alibaba2018_MANIFEST.json",
        {
            "dataset": "alibaba cluster-trace-v2018",
            "source_readme": README_URL,
            "tables": ["machine_meta", "machine_usage"],
            "files": files,
        },
    )
    rm.add_outputs([out_dir / f["file"] for f in files], out_dir)


def _extract(archive: Path, dest_dir: Path) -> list[Path]:
    """Extract regular files from a tar.gz (no links, no absolute/parent paths)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(archive, "r:gz") as tf:
        for m in tf:
            name = Path(m.name)
            if not m.isfile() or name.is_absolute() or ".." in name.parts:
                continue
            if is_appledouble(name):
                continue
            target = dest_dir / name.name
            if target.exists() and target.stat().st_size == m.size:
                out.append(target)
                continue
            src = tf.extractfile(m)
            assert src is not None
            with target.open("wb") as fh:
                while chunk := src.read(1 << 20):
                    fh.write(chunk)
            out.append(target)
    return out


def ingest(rm: RunManifest, force: bool = False) -> None:
    """Extract archives on the data root and convert to typed Parquet (streamed by DuckDB)."""
    rd = raw_dir()
    archives = [rd / n for n in PUBLISHED_SHA256]
    entries = file_entries(archives, rd)
    rm.inputs.extend(entries)
    h = combined_hash(entries)
    interim = data_paths().interim / "alibaba2018"
    interim.mkdir(parents=True, exist_ok=True)
    targets = {
        "machine_meta": (META_COLS, interim / "machine_meta.parquet"),
        "machine_usage": (USAGE_COLS, interim / "machine_usage.parquet"),
    }
    extracted = rd / "extracted"
    for table, (cols, out) in targets.items():
        if is_cached(out, h) and not force:
            console.print(f"{table}: cached")
            rm.add_outputs([out], interim)
            continue
        ensure_space(extracted, (rd / f"{table}.tar.gz").stat().st_size * EXTRACT_FACTOR)
        csvs = [p for p in _extract(rd / f"{table}.tar.gz", extracted) if p.suffix == ".csv"]
        if len(csvs) != 1:
            raise RuntimeError(f"{table}: expected one CSV, found {csvs}")
        con = duckdb.connect()
        # insertion order is preserved (DuckDB default) so the Parquet row order equals the
        # raw CSV row order; the timeline audit checks raw-order monotonicity on it.
        con.execute("SET preserve_insertion_order=true")
        coldef = ", ".join(f"'{k}': '{v}'" for k, v in cols.items())
        con.execute(
            f"""COPY (SELECT * FROM read_csv('{csvs[0]}', header=false, columns={{{coldef}}},
                     nullstr=''))
                TO '{out}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 1000000)"""
        )
        n = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()
        rm.notes[f"{table}_rows"] = n[0] if n else None
        write_stamp(out, h)
        rm.add_outputs([out], interim)
        console.print(f"{table}: {rm.notes[f'{table}_rows']:,} rows -> {out.name}")
