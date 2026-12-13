# Venue notes: AINA 2027 (read 13 December 2026)

Read-only browsing in the author's Edge browser through the Claude extension. No login, paper
registration, form entry or submission. The only downloads were the template packages listed
below, saved outside the repository.

## Facts found

| Topic | Fact | Source |
|---|---|---|
| Submission system | "Submit Paper" links to EDAS conference 35435 | https://voyager.ce.fit.ac.jp/conf/aina/2027/Papersummit |
| Deadlines in EDAS | "Register paper by Dec 26"; "Review manuscript deadline Dec 26" | https://edas.info/N35435 (track list) |
| Tracks | General Track; T01–T11, including **T06 Intelligent Networking and Machine Learning** and **T07 Cloud and Services Computing**; 17 workshop tracks (labelled "Workshop-…", e.g. CCPI-2027, M2EC-2027) | https://edas.info/N35435 |
| T07 registration form | Fields: title; keywords 1–6 (each optional); "Paper abstract (between 10 and 1,000 words)"; "Add yourself as author". Then tabs "Add authors" and "Upload review manuscript". No topic field on this step | https://edas.info/newPaper.php?c=35435&track=138442 |
| Manuscript rule shown by EDAS | "Manuscripts should not contain page numbers, headers or footers." | same page |
| Review model | **Not stated** on the submission page, the EDAS track list or the T07 form. No page read says double-blind (or single-blind) | pages above |
| Abstract limit | EDAS: 10 to 1,000 words. No other limit found | T07 form |
| Required metadata | Title, abstract, optional keywords (up to 6), authors. Topics: no field at registration; may appear after registration (not checked: it would require registering a paper) | T07 form |
| PDF requirements | Only the no-page-numbers, headers or footers rule. No font-embedding or PDF/A rule found on the pages read | T07 form |
| CFP PDF | `public/CFPs-AINA-2027-V8.pdf` (linked "Download" on the home page). It rendered blank in the browser and was not downloaded (not among the allowed downloads), so its text was not read here. The page, format and proceedings rules come from the CFP text the author supplied in the Phase 9 brief | https://voyager.ce.fit.ac.jp/conf/aina/2027/ |

## Template

| Package | Source | SHA-256 | Contents used |
|---|---|---|---|
| AINA "Download Lecture Notes Templates" | https://voyager.ce.fit.ac.jp/conf/aina/2027/public/For-the-authors-LECTURE-NOTES-TEMPLATES.zip (1,820,354 bytes) | `2b08d506f35835b1da35af5345feefaaabe95987306ccdb740e5d64c452f0dd1` | **Not used.** It ships Springer's `svproc.cls` v1.3 (2016/07/20; 12.2 × 19.3 cm text block) with `splncs03.bst`, plus a Word template. It does not contain `llncs.cls` or `splncs04.bst` |
| Springer "LaTeX2e Proceedings Template (ZIP)" | Springer LNCS information-for-authors page (link.springer.com/series/558/information-for-authors-and-editors) → cms-resources.apps.public.k8s.springernature.io/…/27851904/data/… (517,214 bytes) | `330e76ec90871323d031f510b9995cb0053fb8f1a4b67ba03c1899546ae66162` | **Used:** `llncs.cls` v2.25 (2026/09/03, with the `credits` environment, `\ackname`, `\discintname`) and `splncs04.bst` |

Why Springer's package: the brief asks for the current `llncs.cls` and `splncs04.bst`, which the
AINA package does not contain. The brief names Springer's official LNCS page as the alternative
source. Both classes use the same 12.2 × 19.3 cm text block, and Springer's own sample PDF, like
ours, is US Letter.

## Consequences for the submission

- **Mode:** no page says double-blind, so the submission PDF is the **named** version. The
  anonymous version is built as well, so it is ready if the chairs ask for it.
- **Page style:** `\pagestyle{empty}` and `\thispagestyle{empty}` remove page numbers and running
  heads, as EDAS requires.
- **Track:** T07 (main conference); see `submission/EDAS_METADATA.md`.
