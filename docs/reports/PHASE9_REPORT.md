# Phase 9 report: AINA 2027 version (Springer LNCS, 12 pages) and submission package

**Date:** 13 December 2026.

**Venue:** AINA 2027, main conference, EDAS track T07. The author decided this with Prof. Shukla
because CLOSER/SCITEPRESS is JUFO level 0:
- the AINA series is JUFO 50433, level 1;
- its proceedings series, LNDECT, is JUFO 88115, level 1.

**What changed in the repository:**
- New: `paper-aina/` and `paper-aina/submission/`.
- Tooling: `--variant lncs` for figures, an LNCS layout for Table 2, and a 12-page check.
- `paper/` and `paper-closer/` are untouched, and every figure and table they use is
  byte-identical.
- Nothing was submitted.

## 1. Venue facts (`paper-aina/VENUE_NOTES.md`)

| Topic | Finding | URL |
|---|---|---|
| Review model | **Not stated** on the AINA submission page, the EDAS track list or the T07 form. → The named PDF is the submission version; the anonymous one is built as a fallback | https://voyager.ce.fit.ac.jp/conf/aina/2027/Papersummit, https://edas.info/N35435 |
| Deadlines (EDAS) | Register paper and upload review manuscript by **26 December 2026** | https://edas.info/N35435 |
| Abstract limit | EDAS: 10 to 1,000 words. The paper's abstract has 199 words (EDAS text: 194) | https://edas.info/newPaper.php?c=35435&track=138442 |
| Metadata | Title, abstract, up to 6 optional keywords, authors. There is no topic field when registering | same |
| PDF rules | "Manuscripts should not contain page numbers, headers or footers." No font or PDF/A rule found | same |
| CFP PDF | Rendered blank in the browser and was not downloaded (not an allowed download). The format rules come from the CFP text you gave in the brief | https://voyager.ce.fit.ac.jp/conf/aina/2027/public/CFPs-AINA-2027-V8.pdf |

## 2. Template

- **Used:** Springer's LNCS proceedings package, `llncs.cls` **v2.25 (2026/09/03)** and
  `splncs04.bst`. It was taken from Springer's LNCS author page (zip SHA-256 `330e76ec…6162`).
- **Why not AINA's zip:** the AINA template zip (SHA-256 `2b08d506…0dd1`) was downloaded first,
  but it holds only `svproc.cls` v1.3 (2016) with `splncs03`, not the `llncs.cls`/`splncs04` the
  brief asks for. So the brief's alternative source, Springer's page, was used.
  - The text block is the same (12.2 × 19.3 cm).
  - Page size is US Letter, as in Springer's own sample PDF.
- **Template features used:**
  - the `credits` environment with `\ackname` (Acknowledgments) and `\discintname` (Disclosure of
    Interests);
  - `\pagestyle{empty}`, so there are no page numbers or running heads;
  - `newtxtext`/`newtxmath` (Times), as in Springer's sample.
- All template sample text was removed.
- Both zips were saved in the session scratch folder, outside the repository. Only `llncs.cls` and
  `splncs04.bst` were copied in.

## 3. Pages

| Mode | Pages | Overfull boxes | Undefined refs | Fonts embedded |
|---|---|---|---|---|
| Named (`main.pdf`, submission) | **12** | 0 | 0 | 18 of 18 |
| Anonymous (`main-anon.pdf`) | **12** | 0 | 0 | 16 of 16 |

**There is no slack.** The named version fills page 12 completely, so one added line moves a
reference to page 13. `da paper check` fails above 12 pages.

### Per-section budget: planned against actual

- Actual spans run from heading to heading in the named PDF, so they include any floats placed
  inside a section.
- Details: `paper-aina/OUTLINE.md`.

| § | Planned | Actual |
|---|---|---|
| Title, authors, abstract | 0.70 | 0.65 |
| 1 Introduction | 1.00 | 0.84 |
| 2 Related work | 0.90 | 0.75 |
| 3 Methods | 1.50 | 1.16 |
| 4 Protocol | 1.00 | 0.94 |
| 5 Results (text and floats) | 4.50 | 3.43, plus Fig. 3, Table 1 and Fig. 4 placed in §§ 6–7 |
| 6 Discussion | 0.60 | 0.94 (includes Fig. 3 and Table 1) |
| 7 Threats | 0.50 | 0.71 (includes Fig. 4) |
| 8 Conclusion | 0.20 | 0.14 |
| Declarations | 0.35 | 0.60 |
| References | 1.60 | 1.85 |
| **Total** | **12.85** | **12.00** |

**Process note.**
- The budget was planned in-session before condensing. `OUTLINE.md` itself was written after the
  text, not before it as the brief asked.
- The first full LNCS build was **16 pages**. It reached 12 through the cut order in section 5.

## 4. Floats

| AINA | From CLOSER | Form |
|---|---|---|
| Fig. 1 | Fig. 3 policy vs reconciliation | `fig3_policy_vs_recon_lncs` |
| Fig. 2 | Fig. 4 non-additivity | `fig4_nonadditivity_lncs` |
| Fig. 3 | Fig. 5 PCR frontier | **compact** two-cell version (`fig5_pcr_frontier_compact_lncs`); the three-panel version had overlapping titles at 12.2 cm |
| Fig. 4 | Fig. 6 selector | **compact**: c1, c2, c4 and the oracle (`fig6_selector_compact_lncs`), cut-order step 4. c5 is the H4 row of Table 1; c3 is dropped |
| Table 1 | Table 2 outcomes and decomposition | `t_paper_a_lncs` (parts a and b side by side, note below) |
| dropped | Fig. 1 design | replaced by one sentence in the Introduction that walks through the pipeline |
| dropped | Fig. 2 accuracy | its key numbers stay in § 5.1 |
| dropped | Table 1 datasets | folded into § 4 "Data" |

**Figure rendering:**
- All figures come from stored outputs, each with a JSON sidecar.
- They are rendered at the 12.2 cm text width, with fonts of at least 7 pt at print size and the
  same palette.
- A height factor of 0.8 (`style.LNCS_HSCALE`) applies to the LNCS variant only.
- Every IEEE, compact, full and SCITEPRESS render was regenerated and is byte-identical (no git
  diff).

## 5. Cuts (brief's order)

1. **Related-work prose:**
   - the decision-focused-learning sentence;
   - the Kolassa and Ho-Nguyen et al. sentence;
   - the shrinkage-estimator citation;
   - shorter descriptions throughout.

   The required items stay: reconciliation, decision-based evaluation, Hu & Kang with its two
   companion works, the cloud workload-prediction works, and "What this paper adds".
2. **Protocol detail the artifact documents:**
   - bootstrap intervals (no interval is reported);
   - the method list shortened;
   - the D1 measured/constructed note (still stated in Threats);
   - "one laptop" (still stated in Threats);
   - the artifact URL, which moved to Data and code availability.
3. **Secondary descriptive results** (CLOSER audit rows): calibration detail at 1 % and q = 0.5
   (CL57); MCS shares and C2 (CL35); BU share, machine losses and MinT-sample (CL31–33); Kendall τ
   (CL39); λ* shares (CL50); D2 selection counts (CL53); D1 frontier and machine numbers (CL46,
   CL49); M-TD machine-cell counts (CL45); F-DEC2 M-BU figures (CL56); C11 (CL63); two of the
   three operator implications (CL61).
4. **Fig. 6** reduced to four comparators.

**Not cut:**
- Every confirmatory outcome and its status.
- Every failure: H1 and H4 not supported, H2 against M-TD and M-IND, H5 on D1 CPU, c2 on D2, ERM,
  MinT-sample, PCR machine under-coverage, D1 fold five (audit rows 28, 37, 40, 42, 43, 49).
- Every scope qualifier: "D2 parent levels only", "we state the claim for D2 only", "on coherent
  routes", "on TimeTrack only", "simulated on two traces" (rows 8, 12, 29, 30, 52).
  - "On coherent routes" was lost in one cut and restored before the final build.
- The PCR honesty note (row 20) and the c2 contrast (rows 6, 40).
- The quota wording as implication or interpretation (rows 7, 13, 46, 52).
- The AI disclosure (row 23 and the declarations).
- **Threats:** every limitation stated in CLOSER is still stated (rows 49–51). Conclusion validity
  is merged into the internal-validity paragraph.

## 6. References

- **Kept:** 31.
- **Dropped:** 6 (no longer cited): `schafer2005shrinkage`, `kunsch1989jackknife`,
  `politis2004automatic`, `elmachtoub2022smart`, `kolassa2023coherent`, `honguyen2026quantiles`.
- **Added:** none.
- **Changed:** `anthropic2026claude` now reads "Claude Opus 5.5"; its AUTHOR-TODO was removed.
- All kept entries were verified in Phases 7 and 8 (`paper-aina/REFS_CHECK.md`).

## 7. Front matter and declarations

- **Authors:**
  - Kadouma, Kribaa, Shukla, Elmusrati, with the CLOSER/IEEE affiliations and emails, in LNCS
    `\institute` style.
  - **Kadouma is marked as corresponding author (✉): please confirm.**
- **Acknowledgments:** the confirmed text (EURECOM/OAI, Alibaba, no-funding sentence), followed by
  the full CLOSER AI declaration naming Claude Opus 5.5 (Anthropic).
  - The CLOSER acknowledgement's shorter duplicate AI sentence is not repeated.
  - "It is not an author" was added, per Springer's policy.
- **AI sentence in § 4:** as specified.
- **Disclosure of Interests:** the exact wording from the brief.
- **Data and code availability:**
  - named version: the GitHub URL with tag `results-v1.0`;
  - anonymous version: the anonymous mirror (checked: the page returns 302 and its file API
    lists the repository).
- **Anonymous mode:** no acknowledgements. It keeps the AI declaration, the Disclosure of
  Interests and the mirror link.

## 8. Checks (Part D)

| Check | Result |
|---|---|
| D1 Build | Both modes: 0 errors, 0 undefined citations or references, 0 overfull boxes (one 12.6 pt overfull line in the Conclusion was rephrased). All fonts embedded (pymupdf). |
| D2 Pages | 12 and 12; `da paper check` enforces at most 12 for both (`count.check_aina`, tested). |
| D3 Paper check | `da paper check` **passed** for `paper/`, `paper-closer/` and `paper-aina/`: 258 inputs in the manifest, 0 result-like digits outside `numbers.tex`, assets match their sources, and figure sidecars were recomputed. The allow-list gained "Claude Opus N.N" (the model name). |
| D4 Claim audit | `paper-aina/CLAIM_AUDIT.md`: **52 of 52 rows match**; quota rows marked as interpretation. |
| D5 Anonymity | `main-anon.pdf`: **0 hits** for the Phase 8 list (all names, Vaasa, uwasa, South Asian University, KADOUMAAbdelhak, github.com/KADOUMA, Fingletek, AC3, DynAPM) plus "thesis", "EURECOM" and "Acknowledg". PDF metadata has no author or title. |
| D6 Leftovers | 0 hits for AUTHOR-TODO, TODO, VERIFY or template sample text, in both PDFs and in the sources. |
| D7 Tests | pytest: 183 passed, 9 skipped (192 tests, including 5 new in `tests/unit/test_paper_aina.py`); ruff check and format clean. CI: see section 12. |

**Incident:**
- The data SSD was disconnected mid-session. Two rebuilds failed silently because their output
  was hidden, so for a while I read stale PDFs.
- After you reconnected it, both modes were rebuilt with checked exit codes, and every check
  above was re-run on the fresh PDFs.

## 9. Repository visibility

`gh repo view --json visibility` → **PRIVATE** (13 December 2026). The named PDF links to
`https://github.com/KADOUMAAbdelhak/decision-aware` (tag `results-v1.0`, present on the remote).
Reviewers cannot open it while the repository is private. Visibility is your decision; it was not
changed.

**Update (13 December 2026):** you made the repository public. The repository URL and the tag page
both open without login (HTTP 200).

## 10. Submission package (`paper-aina/submission/`)

| File | Content |
|---|---|
| `AINA2027_WhenDoesCoherencePay.pdf` | Submission version (named, 12 pages) |
| `AINA2027_WhenDoesCoherencePay_ANONYMOUS-alternative-not-for-submission.pdf` | Anonymous build, only if the chairs require double-blind review |
| `source.zip` | `main.tex`, `main.bbl`, `numbers.tex`, `refs.bib`, `llncs.cls`, `splncs04.bst`, `sections/`, `figures/`, `tables/` (`tables/` is needed: `main.tex` inputs the generated table). Unzipped into an empty folder and built with tectonic: 12 pages, text identical to the submission PDF |
| `EDAS_METADATA.md` | Title, plain-text abstract (194 words), 6 keywords, authors with affiliations, emails and corresponding author, recommended track T07 with reasons (alternatives T06 and General), topics to tick |
| `SUBMISSION_CHECKLIST.md` | The checklist from the brief; verified items ticked, author items open |

Not prepared, as instructed: the copyright form and the Excel sheet (camera-ready only).

## 11. Open items for you

1. **Repository visibility:** it is private, so the paper's link does not resolve for reviewers.
   Make it public, or tell me to switch the named PDF's link.
2. **Corresponding author:** confirm Kadouma (✉), and confirm the author list with all
   co-authors.
3. **AI declaration wording:** approve the AI declaration text, including "It is not an author".
4. **Dual submission:** confirm that CLOSER was not submitted, or has been withdrawn.
5. **CFP PDF:** check it for a review-model statement and for its topic list. I could not read it
   in the browser.
6. **Corresponding-author mark:** ✉ is set with `marvosym`'s `\Letter`. Springer adds its own
   mark at camera-ready, so you may drop it then.
7. **Float placement:** Table 1 and Figs. 3–4 sit about one page after their first citation. The
   paper has no slack to move them.
8. **Deadline:** register the paper in EDAS by **26 December 2026**.

## 12. Commits

| Commit | Content |
|---|---|
| `a3b9823` | Tooling: `--variant lncs`, the LNCS table layout, the AINA 12-page check, the AI-model allow-list, make targets, tests |
| `8a10bc5` | `paper-aina/` (sources, both PDFs, outline, venue notes, claim audit, reference check, submission package), D-056, regenerated ledger, this report |
| this commit | Commit hashes in this report |

All three are pushed to `origin/main`. Nothing was submitted to EDAS. CI on `8a10bc5`: see the
closing message of this phase.
