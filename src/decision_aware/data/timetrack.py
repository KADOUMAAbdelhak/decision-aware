"""TimeTrack (OpenAirInterface CI/CD cluster telemetry) — Kaggle download and ingestion.

Kaggle: ``abdelghanimeliani/open-air-interface-cicd-timeseries-dataset``
(Meliani et al., IEEE ICC 2025). Credentials are read by the Kaggle client from
``~/.kaggle`` or environment variables; they are never printed, logged or stored here.
"""

from __future__ import annotations

import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rich.console import Console

from decision_aware.data.download import ensure_space, write_raw_manifest
from decision_aware.manifest import RunManifest, file_entries, list_files
from decision_aware.settings import data_paths, is_appledouble

console = Console()
SLUG = "abdelghanimeliani/open-air-interface-cicd-timeseries-dataset"


def raw_root() -> Path:
    return data_paths().raw / "timetrack"


def _api() -> Any:
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    return api


def _dataset_info(api: Any) -> dict[str, Any]:
    """Version number, licence and size as reported by the Kaggle API."""
    owner, name = SLUG.split("/")
    info: dict[str, Any] = {}
    for d in api.dataset_list(search=name, user=owner) or []:
        ref = getattr(d, "ref", None) or getattr(d, "_ref", None)
        if ref == SLUG:
            for attr in (
                "current_version_number",
                "license_name",
                "total_bytes",
                "last_updated",
                "title",
                "url",
            ):
                val = getattr(d, attr, None)
                if val is not None:
                    info[attr] = str(val)
    return info


def _safe_unzip(zpath: Path, dest: Path) -> list[Path]:
    out = []
    with zipfile.ZipFile(zpath) as zf:
        for m in zf.infolist():
            p = Path(m.filename)
            if m.is_dir() or p.is_absolute() or ".." in p.parts or is_appledouble(p):
                continue
            target = dest / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(m) as src, target.open("wb") as fh:
                while chunk := src.read(1 << 20):
                    fh.write(chunk)
            out.append(target)
    return out


def download(rm: RunManifest) -> None:
    api = _api()
    info = _dataset_info(api)
    listing = api.dataset_list_files(SLUG, page_size=200)
    remote = [
        {"name": f.name, "bytes": int(getattr(f, "total_bytes", 0) or 0)}
        for f in (listing.files or [])
    ]
    total = sum(f["bytes"] for f in remote) or int(info.get("total_bytes", 0) or 0)
    root = raw_root()
    existing = sorted(d for d in root.glob("20*") if d.is_dir()) if root.exists() else []
    if existing and (existing[-1] / "DOWNLOAD_COMPLETE").exists():
        console.print(f"already downloaded: {existing[-1].name}")
        rm.notes["skipped"] = str(existing[-1].name)
        return
    ensure_space(root, total * 2)  # zip + extracted
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    dest = root / day
    dest.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).isoformat()
    api.dataset_download_files(SLUG, path=str(dest), quiet=False, unzip=False)
    zips = [p for p in dest.glob("*.zip") if not is_appledouble(p)]
    if len(zips) != 1:
        raise RuntimeError(f"expected one zip in {dest}, got {zips}")
    zip_entry = file_entries(zips, dest)[0]
    _safe_unzip(zips[0], dest / "files")
    files = list_files(dest / "files")
    entries = file_entries(files, dest / "files")
    (dest / "DOWNLOAD_COMPLETE").write_text(ts + "\n")
    write_raw_manifest(
        root,
        "timetrack_MANIFEST.json",
        {
            "dataset": SLUG,
            "kaggle_metadata": info,
            "download_utc": ts,
            "download_dir": day,
            "remote_file_listing": remote,
            "archive": zip_entry,
            "files": entries,
        },
    )
    rm.add_outputs(files, dest / "files")
    console.print(f"{len(files)} files, {sum(e['bytes'] for e in entries) / 1e6:.1f} MB")


# Header fixes applied at ingestion (logged in DECISIONS.md, D-010).
COLUMN_RENAMES = {"machie02 FD": "machine02 FD"}


def latest_files_dir() -> Path:
    days = sorted(d for d in raw_root().glob("20*") if (d / "DOWNLOAD_COMPLETE").exists())
    if not days:
        raise RuntimeError("TimeTrack not downloaded; run `da download timetrack`")
    return days[-1] / "files"


def ingest(rm: RunManifest, force: bool = False) -> None:
    """Each CSV -> typed Parquet (raw row order kept; ``t`` = epoch seconds, timestamps parsed
    as naive and treated as UTC because the dataset states no time zone)."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as pacsv
    import pyarrow.parquet as pq

    from decision_aware.manifest import is_cached, sha256_file, write_stamp

    src = latest_files_dir()
    out_dir = data_paths().interim / "timetrack"
    out_dir.mkdir(parents=True, exist_ok=True)
    for csv in list_files(src):
        if csv.suffix != ".csv":
            continue
        out = out_dir / (csv.stem.replace("-", "_") + ".parquet")
        h = sha256_file(csv)
        rm.inputs.append({"path": csv.name, "bytes": csv.stat().st_size, "sha256": h})
        if is_cached(out, h) and not force:
            console.print(f"{csv.name}: cached")
            rm.add_outputs([out], out_dir)
            continue
        tbl = pacsv.read_csv(
            csv,
            convert_options=pacsv.ConvertOptions(
                column_types={"timestamp": pa.string()}, strings_can_be_null=True
            ),
        )
        names = [COLUMN_RENAMES.get(n, n) for n in tbl.column_names]
        tbl = tbl.rename_columns(names)
        ts = pc.cast(tbl["timestamp"], pa.timestamp("us"))  # ISO-8601, optional fraction
        bad = int(pc.sum(pc.is_null(ts)).as_py() or 0)
        if bad:
            raise RuntimeError(f"{csv.name}: {bad} unparsable timestamps")
        t = pc.divide(pc.cast(pc.cast(ts, pa.int64()), pa.float64()), 1e6)
        tbl = tbl.drop(["timestamp"]).add_column(0, "t", t).add_column(0, "timestamp", ts)
        # every non-time column must be numeric
        for name, typ in zip(tbl.column_names, tbl.schema.types, strict=True):
            if name not in ("timestamp", "t") and not (
                pa.types.is_floating(typ) or pa.types.is_integer(typ) or pa.types.is_null(typ)
            ):
                raise RuntimeError(f"{csv.name}: column {name!r} is {typ}, expected numeric")
        pq.write_table(tbl, out, compression="zstd")
        write_stamp(out, h)
        rm.add_outputs([out], out_dir)
        rm.notes[out.stem] = {"rows": tbl.num_rows, "cols": tbl.num_columns}
        console.print(f"{csv.name}: {tbl.num_rows:,} rows × {tbl.num_columns} cols")
