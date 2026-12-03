"""Single source of truth for paths and run-level settings.

All data live under ``DA_DATA_ROOT`` (an external volume in the reference setup).
No absolute paths appear anywhere else in code or committed configuration.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_DIR: Path = REPO_ROOT / "configs"
DOCS_REPORTS: Path = REPO_ROOT / "docs" / "reports"
DOCS_FIGURES: Path = DOCS_REPORTS / "figures"
DECISIONS_LOG: Path = REPO_ROOT / "docs" / "design" / "DECISIONS.md"


@dataclass(frozen=True)
class DataPaths:
    """Resolved locations under the data root."""

    root: Path

    @property
    def raw(self) -> Path:
        return self.root / "raw"

    @property
    def interim(self) -> Path:
        return self.root / "interim"

    @property
    def processed(self) -> Path:
        return self.root / "processed"

    @property
    def artifacts(self) -> Path:
        return self.root / "artifacts"

    @property
    def manifests(self) -> Path:
        return self.artifacts / "manifests"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    def ensure(self) -> None:
        for p in (self.raw, self.interim, self.processed, self.manifests, self.reports):
            p.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def data_paths() -> DataPaths:
    """Return the data paths, reading ``DA_DATA_ROOT`` from the environment or ``.env``."""
    load_dotenv(REPO_ROOT / ".env", override=False)
    root = os.environ.get("DA_DATA_ROOT")
    if not root:
        raise RuntimeError(
            "DA_DATA_ROOT is not set. Copy .env.example to .env and point it at the data root."
        )
    path = Path(root).expanduser()
    if not path.exists():
        raise RuntimeError(f"DA_DATA_ROOT={path} does not exist (is the external volume mounted?)")
    return DataPaths(root=path)


def is_appledouble(path: Path) -> bool:
    """True for macOS metadata files (``._*``, ``.DS_Store``) that must be ignored everywhere."""
    return path.name.startswith("._") or path.name == ".DS_Store"
