# Phase 7 report: 6-page IEEE conference manuscript

The manuscript was written only from the frozen ledger (`docs/paper/CLAIMS.md`,
`claims_numbers.json`), the Phase 2–6 reports, the pre-registration, `DECISIONS.md` and the
generated figures and tables. No experiment was run, no number was computed outside the ledger
pipeline, and nothing was submitted.

- **PDFs:** `paper/main.pdf` (camera-ready) and `paper/main-anon.pdf` (anonymous).
- **Sources:** `paper/main.tex`, `paper/sections/*.tex`, `paper/numbers.tex` (generated),
  `paper/refs.bib`, `paper/figures/`, `paper/tables/`.
- **Records:** `paper/OUTLINE.md`, `paper/REFS_CHECK.md`, `paper/CLAIM_AUDIT.md`, `paper/ASSETS.md`.

## 1. Template

| file | source | sha256 (first 12) | use |
|---|---|---|---|
| `IEEEtran.cls` | `~/Downloads/IEEE_Conference_Template__3_/IEEEtran.cls` (V1.8b, 2015/08/26) | `da751920…` | copied unchanged |
| `conference_101719.tex` | same folder | `f701ed9d…` | starting point for `main.tex` |

- `main.tex` keeps `\documentclass[conference]{IEEEtran}` and the template's package set. It
  adds `fontenc` (T1), booktabs, xspace, pifont and url.
- All template guidance text was removed, including the closing warning paragraph. The template
  copy itself was deleted from `paper/` once `main.tex` existed.
- The template ships no `.bst`. `IEEEtran.bst` 1.14 comes from the TeX bundle.
- Nothing in `~/Downloads` was modified.

## 2. Toolchain

- **TeX engine:** tectonic 0.17.0 (Homebrew), XeTeX engine. Full MacTeX is not installed.
- **Cache:** `TECTONIC_CACHE_DIR=/Volumes/SAMSUNG/tex-cache` (43 MB), set in the Makefile and
  overridable.
- **Make targets:**
  - `make paper-pdf` → `paper/main.pdf`;
  - `make paper-pdf-anon` → `paper/main-anon.pdf`.
- **Anonymity switch:** one `\newif\ifanonymous` in `main.tex`. `main-anon.tex` only defines
  `\AnonMode` and inputs `main.tex`, so both modes compile from one source.
  - On Overleaf, compile `main-anon.tex`, or put `\def\AnonMode{}` at the top of `main.tex`.
- **Overleaf compatibility:** standard packages only, PDF figures, BibTeX with IEEEtran.bst.
- **Font fix:** without `\usepackage[T1]{fontenc}`, XeTeX found no Times and substituted another
  font. With it, the PDF embeds NimbusRomNo9L (Times).
- **PDF tools:** poppler is not installed, because it would pull in about 50 Homebrew
  dependencies. Page counts, text extraction and metadata use `pypdf`; page images use
  `pymupdf`. Both ran through `uv run --no-project --with …`, so nothing was added to the project.

## 3. Pages

| | camera-ready | anonymous |
|---|---|---|
| pages | **6** | **6** |
| used (text ends on page 6) | ≈ 5.14 p | ≈ 5.02 p |

Per section (camera-ready, from heading positions in the PDF, in pages):

| § | budget | used |
|---|---|---|
| Abstract (from "Abstract"; the title block is not counted) | ≤ 190 words | 0.16 p, **190 words** as rendered |
| I Introduction | 0.75 | 0.56 |
| II Background | 0.5 | 0.26 |
| III Problem and methods | 0.9 | 0.53 |
| IV Protocol | 0.8 | 0.61 |
| V Results (with 3 figures and 1 table) | 2.0 | 1.70 |
| VI Discussion and limitations | 0.35 | 0.32 |
| VII Conclusion | 0.1 | 0.10 |
| Acknowledgement + data and code | — | 0.13 |
| References (27) | ≤ 0.7 | 0.64 |

Nothing had to be cut. About 0.85 page is free.

## 4. Floats (4)

- **Fig. 1** = `fig3_policy_vs_recon_compact.pdf` (policy vs reconciliation, C3).
- **Fig. 2** = `fig4_nonadditivity_compact.pdf` (non-additivity and M-BU violation, C4).
- **Fig. 3** = `fig5_pcr_frontier_compact.pdf`, two cells (C5):
  - D2 cpu domain: the widest frontier;
  - D1 cpu cluster: the flat contrast, on the dataset where λ\* = 1 is chosen most often.
  - The choice is justified in OUTLINE.md.
- **Table I** = `t_paper_a.tex`: T-main-B and T-main-C merged; H1–H5 and F-DEC1–3 with ✓/✗; the
  selector decomposition and the contrast with c2.

`da paper figures --variant compact` renders the compact figures. `da paper figures` without the
option renders both variants, and `da paper check` covers both. The full-variant renders are
byte-identical to before, and `FIGURES.md` is unchanged.

## 5. Numbers as macros

- `da paper macros` writes `paper/numbers.tex`:
  - 155 `\newcommand`s, letters-only names such as `\PolicyLargerDTwo`;
  - each carries its source as a comment (ledger path, prereg section, config or sidecar).
- It also copies the four floats into `paper/figures` / `paper/tables` and lists them with
  SHA-256 in `paper/ASSETS.md`.
- `da paper check` is extended. It now fails when:
  - `numbers.tex` differs from a fresh render;
  - a copied asset or `ASSETS.md` differs from its source;
  - any result-like digit pattern appears in `main.tex` or `sections/*.tex`. The patterns are
    percent, decimal, "k of n", ratio, "×" and thousands. Comments and the arguments of
    cite / ref / label / url / includegraphics / input are stripped first. Explicit allow-list:
    `IEEE 754`, `v1.x` tags, `results-v1.0`.
- **Current state:** 0 digit hits; 19 macros defined but unused (listed in §10).

## 6. References

- **27 entries, 25 verified** against Crossref, the arXiv API or the official page
  (`paper/REFS_CHECK.md`).
- **% VERIFY (2):**
  - `holm1979simple`: no DOI exists, and the JSTOR page blocked automated access, so volume,
    issue and pages are unconfirmed;
  - `meliani2025timetrack`: Crossref's author fields are malformed ("Meliani Abd" / "Elghani";
    "Arora" / "Sagar" swapped). The `.bib` gives "Meliani, Abdelghani" and "Arora, Sagar". Check
    against IEEE Xplore: "Abdelghani" was removed from DATA.md in Phase 6 as unverified.
- Every required coverage item is present (table in REFS_CHECK.md).
- **Self-citations:** none (no bibliographic records in the repository); marked
  `% AUTHOR-TODO`.

## 7. AUTHOR-TODO items

1. `main.tex` author block: department, city, country, and email or ORCID.
   - The affiliation line reads "University of Vaasa", inferred from the brief's anonymity
     list. Confirm it.
2. `main.tex`: co-authors and their affiliations, if any.
3. `sections/acknowledgements.tex`: funding statement. The placeholder text "[Funding statement
   to be added.]" is visible in the camera-ready PDF.
4. `sections/acknowledgements.tex`: confirm the AI-use disclosure wording against the venue's
   policy.
5. `sections/background.tex`: self-citations, in the third person, only if relevant.
6. `main.tex`: `\ArtifactURL` in anonymous mode is a placeholder
   (`anonymous.4open.science/r/ANONYMISED`). Create the anonymised mirror and set the real link.

## 8. Checks (D1–D5)

**D1 build.**
- Both modes build with no errors, no undefined references or citations, and no overfull hboxes.
- Remaining warnings:
  - underfull hboxes: 6 in camera-ready, 5 in anonymous. Badness ranges from 1394 to 10000; they
    come from the URLs in references and acknowledgement and from one background paragraph.
  - Font warnings `TU/ptm/*` undefined: issued while IEEEtran loads, before `fontenc` switches
    to T1. They are harmless; the body is set in Times, as the PDF font list confirms.

**D2 pages.** 6 and 6, as in §3.

**D3 `da paper check`.**
- Passes: 257 inputs, all in the archive manifest; 155 macros; 0 digit hits.
- Also run: `pytest` (183 passed), `ruff check` and `ruff format --check` (clean).

**D4 anonymity.** Text extracted with pypdf from `main-anon.pdf`; hits per pattern:

| pattern | hits | note |
|---|---|---|
| Kadouma, Abdelhak, KADOUMAAbdelhak | 0 | |
| Vaasa, Fingletek, AC3 | 0 | |
| University | 1 | "Cambridge University Press" in reference [6] |
| github | 2 | Nixtla statsforecast / neuralforecast URLs in references, third-party and not ours |

- PDF metadata in both modes: `/Creator tectonic`, `/Producer xdvipdfmx`, `/CreationDate`. There
  is no `/Author` and no `/Title`.
- The camera-ready PDF contains the name and repository URL, as intended.

**D5 claim audit.** `paper/CLAIM_AUDIT.md`: 39 finding sentences in the Abstract, Introduction,
Results and Conclusion. Each maps to a ledger ID, and scope and status match in 39 of 39. Row 9
is a hedged literature statement, not a ledger claim.

**Writing rules.**
- Scope and status labels are kept:
  - "exploratory" for the C4 mechanism and for C11;
  - H1 and H4 not supported; H2 holds only against M-BU; H3 against c1, but on D2 the selector
    does not beat c2; H5 fails on D1 CPU.
- The PCR honesty note is one sentence in §III.
- PCR is called "a family that traces this trade-off, not a remedy", and the text states that
  bottom-level under-coverage remains.
- The non-additivity condition is stated in §II: elliptical, imperfect correlation, q > 0.5. The
  text says the distributional condition is not tested.
- "Statistically significant" is used only for Holm results.
- The datasets are named "TimeTrack (D1)" and "Alibaba 2018 (D2)"; leads are in minutes.
- The thesis and PhD are not mentioned.

## 9. Readability pass

| § | one-line summary |
|---|---|
| Abstract | Reservations are per node, so we evaluate routes by cost. Four findings: policy > reconciliation on D2 only; PCR is a trade-off, H1 fails; the selector beats c1 but not c2 on D2; dynamic beats static except on D1 CPU. |
| I | Reservations = forecast + margin; quantiles don't add; the gap; four contributions; pre-registered and archived. |
| II | Reconciliation is judged by accuracy; cloud forecasting is per level; SPO trains for decisions, while we evaluate; VaR non-additivity and its condition. |
| III | Routes, three margin policies (M-TD amendment), PCR (eq. 1) with the honesty note, normalised newsvendor cost, selector and comparators c1 / c2 / c4 / c5, decomposition. |
| IV | Data, models, splits with cross-fitting, reconciliation set, 12 scenarios, statistics, the 75 % rule, pre-registration and artifact. |
| V | A modest accuracy gains; B policy vs reconciliation; C over-coverage and its mechanism; D PCR hypotheses mostly fail; E selector and decomposition; F dynamic vs static and calibration. |
| VI | Conditional guidance as policy families (C10), C11 exploratory, condensed L1–L11. |
| VII | Three sentences, per dataset, no new claim. |

**Three weakest points, and where the paper addresses each:**
1. **The headline policy effect rests on D2 alone (constructed aggregates, 3 folds, 6.13 days).**
   - Addressed: the scope is "D2 only" in the Abstract, the Introduction and V-B; the D1 reversal
     is stated beside it; L1 and L2 are in VI.
   - A reviewer may still read it as one short trace.
2. **PCR was designed after seeing the M-BU / M-TD dilemma, and its hypotheses mostly fail.**
   - Addressed: the honesty note in III; the H1/H2/H4 outcomes in the Abstract, V-D and Table I;
     L9.
   - A reviewer may ask why PCR is a contribution. The paper frames it as a family that maps the
     trade-off, not as a fix.
3. **The selector does not beat the simple independent + M-IND comparator c2 on D2.**
   - Addressed: in the Abstract, V-E, Table I(b) and the Conclusion, with the decomposition
     showing the D2 gain is avoidance of c1's policy.
   - VI turns this into conditional guidance; it is not hidden.

## 10. Notes and decisions

- **D-050 (erratum, wording only):**
  - `CLAIMS.md` C6 and the `a_c2_cells` caption labelled c2 as "MinT-shrink + M-BU". The
    pre-registration F4 and PHASE5_FOLLOWUP define c2 as the accuracy-selected model with
    **independent + M-IND**. The numbers already used the correct definition.
  - The C6 sentence "on D2 the gain comes from the coherent margin policy" now reads "from the
    margin-policy part, i.e. from avoiding c1's MinT-shrink + M-BU".
  - Both generators are fixed and the outputs regenerated. These are archived files, so the
    archive is rebuilt (§11).
- **Unused macros (19):** defined for completeness but not cited in the 6-page text, e.g. the D1
  disk decomposition, MCS shares and the D1 cpu frontier endpoints. All are in `numbers.tex` for
  a longer version.
  - `BestDiffersAll`, `FDecTwoBUMedian`, `FrontDOneCpuClu{CostBU,CostTD,ViolBU,ViolTD}`,
    `{Gain,Pol,Sel}DOneDisk`, `MCS{Method,Model}Share{DOne,DTwo}`, `MintSampleWorseDTwo`,
    `ModalMethodPolicy`, `NComparators`, `NonModalInMCS`, `OlsMachineWorse`, `ViolOtherFolds`.
- **"Statistically significantly" in V-A** follows the ledger's "significantly" (F-REC is a Holm
  family).

## 11. Reviewer risks

- Two datasets; D2 is short and its aggregates are constructed (L1, L2).
- PCR was post hoc (L9) and is mostly unsupported, so a reviewer may see it as a weak
  contribution.
- MinT-sample is not estimable in a fifth of cells (L5), and ERM fails out of sample (L6).
- Reservations are unclipped (L7).
- One laptop and one simulation, with no deployment (L11 and the scope sentence).
- The anonymous artifact link is a placeholder until the mirror exists.

## 12. Commit and archive

- **Manuscript commit:** `271282b`. After it, `da paper claims / tables / figures / macros` were
  rerun without `--allow-dirty` on the clean tree, and every output was byte-identical.
- **Archive:** `da release` was rebuilt for D-050 (no retag).
  - Included: 2,212 files (793.1 MB). By hash only: 17,846.
  - Manifest entries that changed: `design/DECISIONS.md`, `paper/CLAIMS.md`, three tables, the
    nine compact-figure files, `t_paper_a.tex` and this report.
- **Manifest hash.** This report is itself in the manifest, so the stable hash excludes its line,
  as in Phase 6:
  `grep -v '  reports/PHASE7_REPORT.md$' release/MANIFEST.sha256 | shasum -a 256` →
  `de7975e103b89b2a…`.
- **Paths:** `paper/main.pdf`, `paper/main-anon.pdf`.
- Nothing was submitted.
