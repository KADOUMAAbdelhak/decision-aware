"""Size-checked, resumable HTTP downloads and raw-data manifests."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from rich.progress import BarColumn, DownloadColumn, Progress, TransferSpeedColumn

from decision_aware.manifest import sha256_file
from decision_aware.settings import DOCS_REPORTS

SPACE_FACTOR = 2.0


class InsufficientSpaceError(RuntimeError):
    pass


def remote_size(url: str, timeout: float = 30.0) -> int:
    """Content-Length from a HEAD request (raises if absent)."""
    r = requests.head(url, allow_redirects=True, timeout=timeout)
    r.raise_for_status()
    size = r.headers.get("Content-Length")
    if size is None:
        raise RuntimeError(f"no Content-Length for {url}")
    return int(size)


def ensure_space(target_dir: Path, needed_bytes: int, factor: float = SPACE_FACTOR) -> int:
    """Abort unless free space at ``target_dir`` is at least ``factor × needed_bytes``."""
    target_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(target_dir).free
    if free < factor * needed_bytes:
        raise InsufficientSpaceError(
            f"need {factor}× {needed_bytes / 1e9:.2f} GB at {target_dir}, "
            f"only {free / 1e9:.2f} GB free"
        )
    return free


def http_download(url: str, dest: Path, expected_size: int, chunk: int = 1 << 20) -> Path:
    """Resumable download (HTTP Range) into ``dest``; skip if already complete."""
    if dest.exists() and dest.stat().st_size == expected_size:
        return dest
    part = dest.with_name(dest.name + ".part")
    start = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={start}-"} if start else {}
    with requests.get(url, stream=True, headers=headers, timeout=60) as r:
        r.raise_for_status()
        if start and r.status_code != 206:
            start = 0  # server ignored Range: restart
        mode = "ab" if start else "wb"
        with (
            part.open(mode) as fh,
            Progress(
                "[progress.description]{task.description}",
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
            ) as prog,
        ):
            task = prog.add_task(dest.name, total=expected_size, completed=start)
            for block in r.iter_content(chunk_size=chunk):
                fh.write(block)
                prog.advance(task, len(block))
    if part.stat().st_size != expected_size:
        raise RuntimeError(
            f"{dest.name}: size {part.stat().st_size} != expected {expected_size}; rerun to resume"
        )
    part.rename(dest)
    return dest


def write_raw_manifest(dataset_dir: Path, report_name: str, payload: dict[str, Any]) -> Path:
    """Write ``MANIFEST.json`` next to the raw data and a copy into ``docs/reports``."""
    payload = {"written_utc": datetime.now(UTC).isoformat(), **payload}
    text = json.dumps(payload, indent=2)
    out = dataset_dir / "MANIFEST.json"
    out.write_text(text)
    DOCS_REPORTS.mkdir(parents=True, exist_ok=True)
    (DOCS_REPORTS / report_name).write_text(text)
    return out


def verify_sha256(path: Path, expected: str | None) -> tuple[str, bool | None]:
    digest = sha256_file(path)
    return digest, (None if expected is None else digest == expected)
