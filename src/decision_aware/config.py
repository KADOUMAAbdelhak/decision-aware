"""Pydantic v2 models for the YAML configuration in ``configs/``."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from decision_aware.settings import CONFIG_DIR


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LeadsConfig(_Strict):
    """Wall-clock lead targets; converted to steps per dataset in Phase 1."""

    targets_seconds: list[int | Literal["native"]]
    rounding: Literal["nearest", "ceil"] = "nearest"
    steps: dict[str, dict[str, int]] = Field(
        default_factory=dict, description="dataset -> lead label -> steps (filled in Phase 1)"
    )


class SplitsConfig(_Strict):
    n_outer_folds: int = Field(ge=1)
    min_outer_folds: int = 4
    test_block: str  # pandas offset string, e.g. "1D"
    val_block: str
    min_initial_train: str
    origin_context_steps: int = Field(ge=1)
    embargo: str
    gap_factor: float = 3.0  # gap threshold as a multiple of the median interval
    ffill_max_steps_inputs: int = 2
    datasets: dict[str, dict[str, Any]] = Field(default_factory=dict)


class GapPolicy(_Strict):
    gap_factor: float = 3.0
    ffill_max_steps_inputs: int = 2
    ffill_targets: bool = False


class DatasetConfig(_Strict):
    name: str
    source: dict[str, Any]
    timezone: str = "UTC"
    native_interval_seconds: float | None = None
    gap_policy: GapPolicy = GapPolicy()
    hierarchies: dict[str, Any] = Field(default_factory=dict)
    selection: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def _load(path: Path) -> dict[str, Any]:
    with path.open() as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping")
    return data


def load_dataset_config(name: str, config_dir: Path = CONFIG_DIR) -> DatasetConfig:
    return DatasetConfig.model_validate(_load(config_dir / "data" / f"{name}.yaml"))


def load_leads(config_dir: Path = CONFIG_DIR) -> LeadsConfig:
    return LeadsConfig.model_validate(_load(config_dir / "leads.yaml"))


def load_splits(config_dir: Path = CONFIG_DIR) -> SplitsConfig:
    return SplitsConfig.model_validate(_load(config_dir / "splits.yaml"))


def save_yaml(data: dict[str, Any], path: Path) -> None:
    path.write_text(yaml.safe_dump(data, sort_keys=False, default_flow_style=None))
