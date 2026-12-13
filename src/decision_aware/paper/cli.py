"""`da paper …`: claims ledger, figures, tables and the consistency check (Phase 6)."""

from __future__ import annotations

import typer
from rich.console import Console

paper_app = typer.Typer(help="Phase 6: claims ledger, paper figures / tables, consistency check.")
console = Console()
AllowDirty = typer.Option(False, "--allow-dirty", help="Exploratory run on a dirty tree.")
Only = typer.Option(None, "--only", help="figure prefix, e.g. fig5 (repeatable)")
Variant = typer.Option(None, "--variant", help="full | compact | scitepress | lncs (default: all)")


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
    variant: str = Variant,
    allow_dirty: bool = AllowDirty,
) -> None:
    """Render paper figures to docs/paper/figures (PDF, PNG, JSON sidecar) and FIGURES.md.
    ``--variant compact`` renders the single-column versions used by the 6-page manuscript;
    ``--variant scitepress`` renders every figure at the SCITEPRESS widths (paper-closer/);
    ``--variant lncs`` renders the AINA figures at the LNCS text width (paper-aina/)."""
    from decision_aware.paper.captions import write as write_captions
    from decision_aware.paper.figures import render

    _clean_tree(allow_dirty)
    if variant not in (None, "full", "compact", "scitepress", "lncs"):
        raise typer.BadParameter("variant must be full, compact, scitepress or lncs")
    for name in render(only, variant):
        console.print(f"figure {name}")
    console.print(f"wrote {write_captions()}")


@paper_app.command("tables")
def tables(allow_dirty: bool = AllowDirty) -> None:
    """Write the LaTeX (booktabs) tables to docs/paper/tables and their values to tables.json."""
    from decision_aware.paper.tables import write

    _clean_tree(allow_dirty)
    for name in write():
        console.print(f"table {name}")


@paper_app.command("macros")
def macros_cmd(allow_dirty: bool = AllowDirty) -> None:
    """Write paper/numbers.tex (one \\newcommand per ledger number) and copy the paper's
    figures and tables into paper/ with their hashes (paper/ASSETS.md)."""
    _clean_tree(allow_dirty)
    from decision_aware.paper import macros

    for out in macros.write():
        console.print(f"wrote {out}")
    for d in macros.PAPER_DIRS:
        for t in macros.copy_assets(d):
            console.print(f"copied {t}")


NoManifest = typer.Option(False, "--no-manifest", help="Skip the archive-manifest hash check.")


@paper_app.command("count")
def count_cmd(
    pdf: str = typer.Option(..., "--pdf", help="PDF to count"),
    report: str = typer.Option(None, "--report", help="also write the result to this JSON file"),
) -> None:
    """Characters excluding white space over the whole PDF (references, tables, captions and
    figure text included), as CLOSER counts them."""
    import json
    from pathlib import Path

    from decision_aware.paper.count import count_pdf

    res = count_pdf(Path(pdf))
    n, pages = res["chars_no_ws"], res["pages"]
    console.print(f"{pdf}: {pages} pages, {n} characters excluding white space")
    if report:
        Path(report).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
        console.print(f"wrote {report}")


@paper_app.command("check")
def check(no_manifest: bool = NoManifest) -> None:
    """Recompute every ledger number, figure sidecar and table; fail on any mismatch and on any
    input hash that differs from release/MANIFEST.sha256."""
    from decision_aware.paper.check import run

    problems, info = run(manifest_check=not no_manifest)
    console.print(f"inputs checked: {info['inputs']}; in archive manifest: "
                  f"{info['inputs_in_manifest']}")  # fmt: skip
    console.print(
        f"paper macros: {info.get('macros', 0)} ({info.get('unused', 0)} unused); "
        f"result-like digits outside numbers.tex: {info.get('digit_hits', 0)}"
    )
    for k, v in sorted(info.items()):
        if k.startswith("count:"):
            console.print(f"{k[6:]}: {v} characters excluding white space")
    if problems:
        for p in problems[:200]:
            console.print(f"[red]MISMATCH[/red] {p}")
        console.print(f"[red]{len(problems)} mismatch(es)[/red]")
        raise typer.Exit(1)
    console.print("[green]paper check passed: every number recomputed and identical[/green]")
