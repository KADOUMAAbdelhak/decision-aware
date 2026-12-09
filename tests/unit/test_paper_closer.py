"""Phase 8 (CLOSER): character counter, length limits and the paper-closer/ asset list."""

from pathlib import Path

from decision_aware.paper import count, macros


def test_count_text_ignores_all_white_space() -> None:
    assert count.count_text("a b\tc\nd  e f") == 6
    assert count.count_text("") == 0


def test_check_closer_flags_missing_and_out_of_range(tmp_path: Path, monkeypatch) -> None:
    out: list[str] = []
    count.check_closer(out, tmp_path)
    assert len(out) == 2 and all("missing" in o for o in out)

    for name in ("main.pdf", "main-anon.pdf"):
        (tmp_path / name).write_bytes(b"%PDF")
    monkeypatch.setattr(count, "count_pdf",
                        lambda p: {"pdf": p.name, "pages": 13, "chars_no_ws": 51_000,
                                   "per_page": []})  # fmt: skip
    out = []
    info = count.check_closer(out, tmp_path)
    assert any("outside" in o for o in out) and any("13 pages" in o for o in out)
    assert info[f"count:{tmp_path.name}/main-anon.pdf"] == 51_000


def test_closer_copies_use_scitepress_assets() -> None:
    copies = macros.copies_for(macros.CLOSER_DIR)
    assert copies and all("scitepress" in src for src, _ in copies)
    assert macros.copies_for(macros.PAPER_DIR) == macros.COPIES


def test_numbers_written_to_both_papers(tmp_path: Path, monkeypatch) -> None:
    a, b = tmp_path / "paper", tmp_path / "paper-closer"
    monkeypatch.setattr(macros, "PAPER_DIRS", (a, b))
    monkeypatch.setattr(macros, "render", lambda M=None: "% numbers\n")
    written = macros.write()
    assert [p.parent for p in written] == [a, b]
    assert (a / "numbers.tex").read_text() == (b / "numbers.tex").read_text()
