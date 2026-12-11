# Anonymised code mirror for the CLOSER double-blind review

This guide is for the author. Claude prepares the `anon-review` branch locally. Claude never
changes repository visibility, never pushes before the author confirms the repository is private,
and never creates accounts or mirrors.

## 0. Before anything is pushed

1. **Make the GitHub repository private for the review period.** CLOSER forbids public posting of
   the submitted paper, and `main` contains `paper/` and `paper-closer/` with their PDFs. Do this
   yourself: GitHub → repository → Settings → General → Danger Zone → Change visibility →
   Private.
2. **Check the result:**

   ```bash
   gh repo view --json visibility -q .visibility
   ```

   It must print `PRIVATE`.
3. **Tell Claude.** Only then are `main` and `anon-review` pushed:

   ```bash
   git push origin main
   ```

   ```bash
   git push origin anon-review
   ```

## 1. What the `anon-review` branch contains

The branch is created from `main` after the Phase 8 commit.

**Removed**
- `paper/`, `paper-closer/` and `docs/paper/`: the manuscript sources, PDFs, ledger and paper assets;
- `docs/reports/PHASE7_REPORT.md` and `docs/reports/PHASE8_REPORT.md`, which hold manuscript text;
- `CITATION.cff`.

**Scrubbed** (author names, affiliation, GitHub user name and URLs):
- `README.md`: the PhD and university line;
- `LICENSE`: the copyright holder becomes "the authors";
- `pyproject.toml`: the author entry;
- `docs/design/PREREGISTRATION.md`:
  - the author row;
  - the non-overlap statement now refers to "earlier work by the authors" instead of naming the
    projects;
  - "thesis" becomes "project". The original tagged pre-registration stays in the private
    repository under its `prereg-v*` tags;
- `docs/design/DECISIONS.md`: the earlier-project name in D-053;
- `docs/reports/PHASE5_FOLLOWUP.md`: a CI run URL containing the GitHub user name.

**Kept:** all code, configs, tests, `release/MANIFEST.sha256`, the pre-registration and the
decision log.

**Verification**
- The grep list of Part C5 was run over every tracked file of the branch, with 0 hits.
- The synthetic smoke run passed on the branch.
- The results are in `docs/reports/PHASE8_REPORT.md` on `main`.

## 2. Create the anonymous mirror

1. Open https://anonymous.4open.science and sign in with GitHub. The service needs read access to
   the private repository.
2. Choose **Anonymize a repository**, select `decision-aware` and the branch **`anon-review`**.
3. **Terms to anonymise**, as a safety net in case anything remains. Enter one per line:

   ```text
   Kadouma
   Abdelhak
   Kribaa
   Wassim
   Shukla
   Amit
   Elmusrati
   Mohammed
   Vaasa
   uwasa
   South Asian University
   KADOUMAAbdelhak
   Fingletek
   AC3
   DynAPM
   ```

4. **Options**
   - Disable "Link to the original repository".
   - Set the expiration to after the CLOSER notification date.
   - Leave the commit history off; the mirror shows files only. Commit messages and author
     metadata of the private repository are not exposed.
5. Create the mirror and note its id, the last path part of
   `https://anonymous.4open.science/r/<id>`.
6. Open the mirror in a private browser window. Search it for each term above and check that the
   README renders.

## 3. Point the anonymous PDF at the mirror

1. In `paper-closer/main.tex`, replace `ANONYMISED` in
   `\newcommand{\ArtifactURL}{\url{https://anonymous.4open.science/r/ANONYMISED}}` with the mirror
   id, and remove the AUTHOR-TODO comment above it.
2. Rebuild and check:

   ```bash
   make closer-pdf-anon
   ```

   ```bash
   .venv/bin/da paper check
   ```

3. Re-run the anonymity check of Part C5 on `paper-closer/main-anon.pdf`; the command is in
   `PHASE8_REPORT.md`.
4. Commit. The anonymous PDF is the file to upload to the CLOSER submission system. Claude does
   not submit anything.
