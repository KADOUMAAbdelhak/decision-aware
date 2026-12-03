"""SHA-256 file manifests, run manifests and input-hash caching.

Every CLI command runs inside :class:`RunManifest`, which records provenance (git commit,
dirty state, config hash, ``uv.lock`` hash, input/output hashes, package versions, platform)
and writes a JSON manifest to ``$DA_DATA_ROOT/artifacts/manifests``.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from decision_aware.settings import REPO_ROOT, is_appledouble

_CHUNK = 1 << 20
_PACKAGES = (
    "numpy",
    "pandas",
    "polars",
    "duckdb",
    "pyarrow",
    "pydantic",
    "scipy",
    "statsmodels",
    "statsforecast",
    "hierarchicalforecast",
    "arch",
    "lightgbm",
    "torch",
    "neuralforecast",
    "chronos-forecasting",
    "transformers",
)


def sha256_file(path: Path) -> str:
    """Streaming SHA-256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def list_files(root: Path) -> list[Path]:
    """All regular files below ``root`` (sorted), ignoring AppleDouble / .DS_Store files."""
    if root.is_file():
        return [root]
    return sorted(p for p in root.rglob("*") if p.is_file() and not is_appledouble(p))


def file_entries(paths: Iterable[Path], base: Path | None = None) -> list[dict[str, Any]]:
    """Manifest entries (relative path, size, sha256) for a set of files."""
    out = []
    for p in paths:
        rel = str(p.relative_to(base)) if base else p.name
        out.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    return out


def combined_hash(entries: Iterable[dict[str, Any]]) -> str:
    """Order-independent digest of a list of file entries."""
    keyed = sorted(f"{e['path']}:{e['sha256']}" for e in entries)
    return sha256_bytes("\n".join(keyed).encode())


def git_state(repo: Path = REPO_ROOT) -> tuple[str, bool]:
    """Return (commit hash, dirty flag). ``("unknown", True)`` outside a git checkout."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True
        ).stdout
        return commit, bool(status.strip())
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown", True


def package_versions() -> dict[str, str]:
    out = {}
    for name in _PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "not-installed"
    return out


class DirtyTreeError(RuntimeError):
    pass


@dataclass
class RunManifest:
    """Context manager collecting provenance for one command run.

    ``claim_generating`` commands refuse to run on a dirty git tree unless
    ``allow_dirty`` is set; the flag is recorded in the manifest.
    """

    command: str
    manifest_dir: Path
    claim_generating: bool = True
    allow_dirty: bool = False
    config: dict[str, Any] = field(default_factory=dict)
    inputs: list[dict[str, Any]] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)
    notes: dict[str, Any] = field(default_factory=dict)
    started: str = ""
    path: Path | None = None

    def __enter__(self) -> RunManifest:
        commit, dirty = git_state()
        if self.claim_generating and dirty and not self.allow_dirty:
            raise DirtyTreeError(
                f"`{self.command}` is claim-generating and the git tree is dirty. "
                "Commit first, or pass --allow-dirty for an exploratory run."
            )
        self._commit, self._dirty = commit, dirty
        self.started = datetime.now(UTC).isoformat()
        return self

    def add_inputs(self, paths: Iterable[Path], base: Path | None = None) -> None:
        self.inputs.extend(file_entries(paths, base))

    def add_outputs(self, paths: Iterable[Path], base: Path | None = None) -> None:
        self.outputs.extend(file_entries(paths, base))

    def to_dict(self, status: str) -> dict[str, Any]:
        lock = REPO_ROOT / "uv.lock"
        return {
            "command": self.command,
            "status": status,
            "started_utc": self.started,
            "finished_utc": datetime.now(UTC).isoformat(),
            "git_commit": self._commit,
            "git_dirty": self._dirty,
            "allow_dirty": self.allow_dirty,
            "claim_generating": self.claim_generating,
            "config_hash": sha256_bytes(
                json.dumps(self.config, sort_keys=True, default=str).encode()
            ),
            "config": self.config,
            "uv_lock_sha256": sha256_file(lock) if lock.exists() else None,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "notes": self.notes,
            "packages": package_versions(),
            "platform": {
                "python": sys.version.split()[0],
                "system": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
            },
        }

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        status = "ok" if exc_type is None else f"failed: {exc!r}"
        self.manifest_dir.mkdir(parents=True, exist_ok=True)
        stamp = self.started.replace(":", "").replace("-", "")[:15]
        name = f"{stamp}_{self.command.replace(' ', '_')}.json"
        self.path = self.manifest_dir / name
        self.path.write_text(json.dumps(self.to_dict(status), indent=2, default=str))


# --- input-hash caching ------------------------------------------------------------------


def stamp_path(output: Path) -> Path:
    return output.with_name(output.name + ".inputhash")


def is_cached(output: Path, input_hash: str) -> bool:
    """True if ``output`` exists and was produced from inputs with ``input_hash``."""
    sp = stamp_path(output)
    return output.exists() and sp.exists() and sp.read_text().strip() == input_hash


def write_stamp(output: Path, input_hash: str) -> None:
    stamp_path(output).write_text(input_hash + "\n")
