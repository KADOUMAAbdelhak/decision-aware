"""Phase 9 (AINA, Springer LNCS): 12-page hard limit, paper-aina/ assets, LNCS figure jobs."""

import re
from pathlib import Path

from pypdf import PdfWriter

from decision_aware.paper import count, figures, macros, style


def _pdf(path: Path, pages: int) -> None:
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=612, height=792)
    with path.open("wb") as fh:
        w.write(fh)


def test_check_aina_flags_missing_pdfs(tmp_path: Path) -> None:
    out: list[str] = []
    assert count.check_aina(out, tmp_path) == {}
    assert len(out) == 2 and all("missing" in o for o in out)


def test_check_aina_enforces_twelve_pages(tmp_path: Path) -> None:
    _pdf(tmp_path / "main.pdf", 12)
    _pdf(tmp_path / "main-anon.pdf", 13)
    out: list[str] = []
    info = count.check_aina(out, tmp_path)
    assert info[f"pages:{tmp_path.name}/main.pdf"] == 12
    assert out == [f"{tmp_path.name}/main-anon.pdf: 13 pages (hard limit 12)"]


def test_aina_copies_use_lncs_assets_and_are_registered() -> None:
    copies = macros.copies_for(macros.AINA_DIR)
    assert copies and all("_lncs" in src for src, _ in copies)
    assert macros.AINA_DIR in macros.PAPER_DIRS
    assert macros.copies_for(macros.CLOSER_DIR) == macros.CLOSER_COPIES


def test_lncs_variant_renders_only_the_kept_figures() -> None:
    assert "lncs" in figures.VARIANTS
    names = {n for n, _ in figures.LNCS}
    assert names == {"fig3_policy_vs_recon", "fig4_nonadditivity", "fig5_pcr_frontier",
                     "fig6_selector"}  # fmt: skip
    assert abs(style.LNCS_WIDTH * 2.54 - 12.2) < 1e-9
    assert style.HSCALE == 1.0  # only set while rendering the lncs variant


def test_ai_model_version_is_allowed_but_results_are_not() -> None:
    line = "assistance of Claude Opus 5.5 (Anthropic)"
    assert any(re.search(a, line) for a in macros.ALLOW)
    assert not any(re.search(a, "cheaper by 5.5 per cent") for a in macros.ALLOW)
