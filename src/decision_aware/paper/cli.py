"""`da paper …`: claims ledger, figures, tables and the consistency check (Phase 6)."""

from __future__ import annotations

import typer
from rich.console import Console

paper_app = typer.Typer(help="Phase 6: claims ledger, paper figures / tables, consistency check.")
console = Console()
AllowDirty = typer.Option(False, "--allow-dirty", help="Exploratory run on a dirty tree.")
Only = typer.Option(None, "--only", help="figure prefix, e.g. fig5 (repeatable)")


def _clean_tree(allow_dirty: bool) -> str:
    from decision_aware.manifest import git_state

    commit, dirty = git_state()
    if dirty and not allow_dirty:
        console.print("[red]claim-generating: commit first (or --allow-dirty)[/red]")
        raise typer.Exit(1)
    return commit


@paper_app.command("claims")
def claims(allow_dirty: bool = AllowDirty) -> None:
    """Write docs/paper/CLAIMS.md and claims_numbers.json from the stored evaluation outputs."""
    from decision_aware.paper.claims import write

    _clean_tree(allow_dirty)
    for p in write():
        console.print(f"wrote {p}")


@paper_app.command("figures")
def figures(
    only: list[str] = Only,
    allow_dirty: bool = AllowDirty,
) -> None:
    """Render paper figures to docs/paper/figures (PDF, PNG, JSON sidecar) and FIGURES.md."""
    from decision_aware.paper.captions import write as write_captions
    from decision_aware.paper.figures import render

    _clean_tree(allow_dirty)
    for name in render(only):
        console.print(f"figure {name}")
    console.print(f"wrote {write_captions()}")
