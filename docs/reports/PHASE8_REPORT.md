# Phase 8 report: CLOSER regular paper (SCITEPRESS, double-blind)

**Date:** 2026-12-09. **Decision:** D-055.

**Scope**
- The CLOSER version is in `paper-closer/`. The IEEE version in `paper/` is unchanged, apart from
  the shared `numbers.tex` (§ 7).
- No new experiments, no new ledger entries; every number is a macro.
- **Nothing was submitted, and nothing was pushed: the repository is public (§ 9).**

## 1. Prerequisite

Phase 7 revision 3 was already committed and pushed before Phase 8 started (`dad012f`, `8b145c6`,
`5deb3c9`).

## 2. Template (`~/Downloads/SCITEPRESS_Conference_Latex`, read only)

| File | Use |
|---|---|
| `SCITEPRESS.sty` (May 2023) | Copied unchanged. A4; text width 6.221 in (15.8 cm), two columns of 7.5 cm (`\columnwidth` 213.4 pt) with 0.8 cm between them; one-column title block; 10 pt Times (`pslatex`). |
| `apalike.sty`, `apalike.bst` | Copied unchanged. Author–year citations with `\cite` only: "(Author, Year)". There is no natbib, so no `\citep` or `\citet`; textual citations are phrased parenthetically. |
| `article.cls` | Copied unchanged, as the template instructs. |
| `Example.tex` | Used only as the structure for `main.tex`. All guidance text was removed. |
| `example.bib`, `Example.pdf`, `SCITEPRESS.eps`, `orcid.eps`, `orcid.png` | Not copied. No ORCID icons are used. |

- **Builds:** `make closer-pdf` and `make closer-pdf-anon` (tectonic, cache on the SSD). Every
  template package was fetched; nothing was missing.
- **Template rules applied:** uppercase section titles, title-case subsection titles,
  `\noindent` on first paragraphs, captions above tables and below figures, abstract at most 200
  words, keywords title case and ending with a period.

## 3. Length and pages

| Mode | Pages | Characters excluding white space (`da paper count`) |
|---|---|---|
| Anonymous (`main-anon.pdf`) | **12** | **42,052** (42,035 before the mirror URL) |
| Camera-ready (`main.pdf`) | **12** | **42,641** |

- **Targets:** 42,000–47,000 characters; hard limit 49,000, enforced by `da paper check`;
  12 pages.
- **The binding constraint was the 12 pages, not the characters.** The anonymous version is only
  35 characters above the 42,000 target. The camera-ready version's last column ends about
  45 pt above the bottom margin, so there is almost no room left in either mode.
- **What it took:**
  - After the first build, at 12 pages and 40,087 characters, Fig. 7 was dropped (§ 5).
  - The freed space was filled with ledger-backed or definitional text:
    - the MASE definition;
    - the Diebold–Mariano statistic;
    - the probabilistic-reconciliation link from [Hu & Kang];
    - operator implications, labelled as interpretation;
    - the D1 frontier;
    - the calibration details of C9;
    - three short context sentences.

## 4. Section budgets: actual against planned

Measured on the anonymous PDF text. The text of a float is counted in the section where the float
lands, so Discussion includes most of Table 2 and Fig. 6, and Related work includes Fig. 1.

| § | Planned | Actual |
|---|---|---|
| Abstract + keywords | 1,200 | 1,022 |
| 1 Introduction | 4,500 | 3,594 |
| 2 Related work (+ Fig. 1) | 5,500 | 4,960 |
| 3 Problem and methods | 7,000 | 5,101 |
| 4 Experimental protocol (+ Table 1) | 6,500 | 3,914 |
| 5 Results (+ Figs. 2–5) | 12,000 | 8,147 |
| 6 Discussion (+ Table 2, Fig. 6) | 3,000 | 5,031 |
| 7 Threats to validity | 2,500 | 2,082 |
| 8 Conclusion + AI declaration | 1,200 + 900 | 1,403 |
| Data and code availability | (in 900) | 249 |
| References (37) | 6,000 | 6,269 |
| Title block | — | 263 |

The plan's total of about 50,000 characters would not fit in 12 SCITEPRESS pages with the
figures; prose was cut first and floats were kept.

## 5. Floats

| Float | Status |
|---|---|
| Fig. 1, design | Used, double column. Box fonts scale with width (`k = min(1, width / 7.16 in)`); the IEEE render is unchanged. |
| Fig. 2, accuracy | Used, single column. |
| Fig. 3, policy vs reconciliation | Used, single column. |
| Fig. 4, non-additivity + M-BU violation | Used, single column. |
| Fig. 5, PCR frontier | Used, **full three-panel version**, double column. |
| Fig. 6, selector vs comparators by lead | Used, single column. c3 is now defined in § 3 because the figure shows it. |
| Fig. 7, Pareto | **Dropped** for the page limit, as the brief allows. Its descriptive sentence was dropped with it, because it read the figure rather than a ledger entry. Still rendered (`fig7_pareto_scitepress`) and checked. |
| Table 1, datasets | Used. Every value is a macro: hierarchy specs, `splits.json` grid, `leads.yaml`, fig1 sidecar. |
| Table 2, outcomes + decomposition | Used. New generated variant `t_paper_a_scitepress` (`table*`, with (a) and (b) side by side and the note at full width). The IEEE `t_paper_a.tex` is byte-identical. |

The figures are `da paper figures --variant scitepress`, from stored outputs only, with JSON
sidecars. `da paper check` re-renders and compares them.

## 6. References

- **37 entries:** the 34 verified IEEE entries plus 3 new ones (`paper-closer/REFS_CHECK.md` R6),
  with a citation-support row for every new `\cite` (R7).
  - `rzadca2020autopilot`: Autopilot, EuroSys 2020; Crossref 10.1145/3342195.3387524.
  - `kumar2026predictscale`: Predictscale, IEEE CCGridW 2026; Crossref
    10.1109/ccgridw69005.2026.00037.
  - `anthropic2026claude`: the AI system. Its note "model and version: AUTHOR-TODO" is **visible
    in the PDF** until you fill it in.
- **`% VERIFY` list:** empty.
- **Rendering:** author–year checked for the software, arXiv, working-paper and AI-system entries.

## 7. Ledger and macros

- **New ledger entries:** none.
- **New macros (27), all from existing entries or structure:**
  - C1: `MaseBetterDOneMem`, `MaseBetterDTwoMem`, `ErmBetter`, `WlsStructMachineWorse`,
    `TdHistMachineWorse`, `TdHistDTwoDomain`;
  - C3: `PooledCoherentLarger`, `PooledAllLarger`, `PooledCells`;
  - C4: `RuleMBUShareMin`;
  - C9: `ViolIndOne`, `ViolIndFiveQNinety`, `ViolIndHalf`;
  - C12: `TdWorseMachinesPct`, `TdBetterMachinesPct`, `TdMachineCells`, `ViolMachTDDOne`,
    `ViolMachINDDOne`, `RecBetterBUDOneCpuClu`, `RecBetterMinTDOneCpuClu`, `SelPcrDTwo`,
    `SelStaticDTwo`;
  - structure: `GridDaysDOne`, `GridDaysDTwo`, `StepDOne`, `StepDTwo`, `NNodesDOne`.
- **Shared generator:** `da paper macros` writes the same `numbers.tex` into `paper/` and
  `paper-closer/`, so `paper/numbers.tex` gains these 27 definitions. The IEEE text uses none of
  them, and the IEEE PDFs were not rebuilt or changed.

## 8. AI declaration and its citation (for your confirmation)

- **Anonymous version:** an unnumbered section, "Declaration on the use of generative AI", with
  the draft wording from the brief verbatim and a citation to `anthropic2026claude`. No
  acknowledgements section.
- **Camera-ready version:** the revision-3 acknowledgement text, exactly, followed by the same
  declaration. The declaration sits in `sections/declarations.tex`, marked
  `% AUTHOR-TODO: confirm wording and model/version`.
- **Citation placement:** one sentence at the end of the Introduction:

  > "The manuscript text was drafted with AI assistance (Anthropic, 2026) and verified by the
  > authors, as stated in the declaration at the end of the paper."

  This is the single citation the brief proposed instead of one per section. **Please confirm**
  both this choice and the declaration wording.
- **Overlap:** the camera-ready acknowledgement keeps the revision-3 AI sentence and then adds the
  fuller declaration, so it mentions AI use twice. You may want to drop the shorter sentence when
  you finalise.

## 9. Repository visibility and `anon-review`

- **Visibility:** `gh repo view --json visibility` → **PUBLIC**. Per Part D, **nothing new was
  pushed**, neither `main` nor `anon-review`.
  - The repository must be made private for the review period: CLOSER forbids public posting, and
    `main` holds `paper/` and `paper-closer/` with PDFs.
  - **You change the visibility yourself.** Claude did not change it and did not delete history.
- **`anon-review`:** prepared locally from `main` (`e4c540c`) as commit `b59017f`; **not pushed**.
  - Removed: `paper/`, `paper-closer/`, `docs/paper/`, `CITATION.cff`, `PHASE7_REPORT.md`,
    `PHASE8_REPORT.md`.
  - Scrubbed: README (PhD and university line), LICENSE ("The authors"), `pyproject.toml` author,
    PREREGISTRATION (author row, earlier-project names, "thesis" → "project"), DECISIONS D-053
    (project name), PHASE5_FOLLOWUP (a CI run URL containing the GitHub user name).
  - C5 grep over all tracked files of the branch: **0 hits** for every term, including Mohammed
    and Amit as whole words. "thesis RQ3" remains in two code docstrings and one generated table
    heading; it names no person or project and is not on the term list.
  - On the branch: synthetic smoke passed; pytest 187 passed; ruff clean.
  - Git history and commit authors still name you; the anonymous.4open.science mirror shows files
    only. Step-by-step mirror guide: `paper-closer/ANON_MIRROR.md`.

## 10. Checks

| Check | Result |
|---|---|
| Build, both modes | 0 errors; 0 undefined citations or references; 0 overfull boxes |
| Pages | 12 and 12 |
| Characters | 42,035 (anonymous), 42,641 (camera-ready) |
| `da paper check` | Passed: 258 inputs, all in the archive manifest; `paper/` and `paper-closer/` macros fresh; 0 result-like digits outside `numbers.tex`; CLOSER counts within [10,000, 49,000] and ≤ 12 pages |
| Anonymity (C5) on `main-anon.pdf` | 0 hits for all four author surnames and given names, Vaasa, uwasa, South Asian University, KADOUMAAbdelhak, github.com/KADOUMA, Fingletek, AC3 and DynAPM. No acknowledgements section; only the AI declaration. |
| PDF metadata | Anonymous and camera-ready: only `/Creator` (tectonic), `/Producer` (xdvipdfmx) and `/CreationDate`; no `/Author` and no `/Title` |
| `CLAIM_AUDIT.md` (CLOSER) | 68 of 68 rows match; the interpretation rows are labelled |
| pytest | 187 passed, 0 failed |
| ruff check, ruff format --check | Clean |
| CI | **Not run:** CI runs on push, and nothing was pushed |

## 11. Remaining AUTHOR-TODO items

1. AI declaration wording and the model / version (`sections/declarations.tex`, `refs.bib`
   `anthropic2026claude`); confirm the Introduction citation sentence.
2. ~~`\ArtifactURL`~~ done 2026-12-11: https://anonymous.4open.science/r/decision-aware-2CE0
   (branch `anon-review`, expires 11 May 2027, content removed after expiry, links not kept).
3. Self-citations, if any, in the third person. The template allows at most 20 % self-citations;
   there are none at present.
4. Camera-ready only: the double mention of AI use in the acknowledgements (§ 8).
5. Make the repository private, then confirm, so that `main` and `anon-review` can be pushed.

## 12. Tests

pytest: 187 passed, 0 failed (full suite). Unit tests were added for the counter, the CLOSER limits, the
`paper-closer/` asset list and the shared `numbers.tex` (`tests/unit/test_paper_closer.py`).

## 13. Commits

- `main`: `e4c540c` (Phase 8), followed by this report update. **Local only, not pushed.**
- `anon-review`: `b59017f`. **Local only, not pushed.**
- Push both only after you confirm the repository is private (`paper-closer/ANON_MIRROR.md` § 0).

## 14. Anonymous mirror (2026-12-11)

- Repository made private by the author; `main` and `anon-review` pushed by the author.
- Mirror: https://anonymous.4open.science/r/decision-aware-2CE0, from branch `anon-review`,
  with the redaction terms of `ANON_MIRROR.md`; "Keep links" off; expires 11 May 2027,
  content removed afterwards.
- Checked through the public API without signing in: top level has no `paper/`,
  `paper-closer/` or `CITATION.cff` (404); 0 term hits in README, LICENSE ("The authors"),
  `pyproject.toml`, PREREGISTRATION, DECISIONS and PHASE5_FOLLOWUP.
- `\ArtifactURL` set; anonymous PDF rebuilt: 12 pages, 42,052 characters, 0 overfull boxes,
  0 undefined references, 0 anonymity hits, metadata without author or title.
