"""Dataset-agnostic dispatch for the Phase 1 commands."""

from __future__ import annotations

from types import ModuleType

from decision_aware.manifest import RunManifest


def _module(dataset: str) -> ModuleType:
    if dataset == "timetrack":
        from decision_aware.data import timetrack_pipeline as mod
    elif dataset == "alibaba2018":
        from decision_aware.data import alibaba_pipeline as mod
    else:
        raise ValueError(dataset)
    return mod


def audit(dataset: str, rm: RunManifest) -> None:
    _module(dataset).audit(rm)


def hierarchy_build(dataset: str, rm: RunManifest) -> None:
    _module(dataset).hierarchy_build(rm)


def hierarchy_verify(dataset: str, rm: RunManifest) -> None:
    _module(dataset).hierarchy_verify(rm)


def make_splits(dataset: str, rm: RunManifest) -> None:
    from decision_aware.data import common

    common.make_splits(dataset, rm)


def diagnostics(dataset: str, rm: RunManifest) -> None:
    from decision_aware.data import common

    common.diagnostics(dataset, rm)
