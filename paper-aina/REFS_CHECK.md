# Reference check: AINA 2027 paper (Phase 9)

`paper-aina/refs.bib` holds 31 entries, and every one is cited. It was copied from
`paper-closer/refs.bib` (37 entries), and the 6 entries the condensed text no longer cites were
removed. **No reference was added**, and no bibliographic field was changed except the AI-system
entry below.

**Verification status.** Every kept entry was verified in an earlier phase:
- `paper/REFS_CHECK.md`, R1–R5 (Phase 7): Crossref, arXiv API or official pages;
- `paper-closer/REFS_CHECK.md`, R6 (Phase 8): `rzadca2020autopilot`, `kumar2026predictscale`,
  `anthropic2026claude`.

No entry carries `% VERIFY` or `AUTHOR-TODO`.

## Kept (31)

`ansari2024chronos`, `anthropic2026claude`, `artzner1999coherent`, `athanasopoulos2024review`,
`bentaieb2019regularized`, `diebold1995comparing`, `embrechts2002correlation`,
`feng2025application`, `garza2022statsforecast`, `guo2019limits`, `hansen2011model`,
`harvey1997testing`, `holm1979simple`, `hu2026coherence`, `hyndman2006another`,
`hyndman2011optimal`, `ke2017lightgbm`, `kumar2026predictscale`, `liu2024itransformer`,
`loridobotran2014review`, `meliani2025timetrack`, `nie2023patchtst`,
`olivares2022hierarchicalforecast`, `olivares2022neuralforecast`, `omri2026inventory`,
`panagiotelis2023probabilistic`, `rangapuram2021endtoend`, `rzadca2020autopilot`, `wen2026value`,
`wickramasuriya2019optimal`, `zeng2023transformers`.

## Dropped (6): no longer cited after the cuts

| Key | Sentence removed |
|---|---|
| `schafer2005shrinkage` | MinT shrinkage estimator (Related work). MinT-shrink stays, cited through `wickramasuriya2019optimal` |
| `kunsch1989jackknife` | Moving-block bootstrap intervals (Protocol). No interval is reported in this paper; the artifact documents them |
| `politis2004automatic` | Politis–White block length (Protocol), same sentence |
| `elmachtoub2022smart` | Decision-focused learning contrast (Related work) |
| `kolassa2023coherent` | "Coherence and minimal absolute or percentage errors cannot both be had" (Related work) |
| `honguyen2026quantiles` | Quantile-level reconciliation through pinball loss, a working paper (Related work) |

## Changed entry

| Key | Change | Rendered as (splncs04) |
|---|---|---|
| `anthropic2026claude` | Title "Claude" → "Claude {Opus} 5.5", the model named by the author in the Phase 9 brief. The note "model and version: AUTHOR-TODO" and the AUTHOR-TODO comment were removed, and so was the note "Large language model" (to save a line) | "Anthropic: Claude Opus 5.5. https://www.anthropic.com/claude (2026)" |

## Rendering

- Style: `splncs04` (numbered, sorted alphabetically), from Springer's LNCS package v2.25.
- Software entries render with their URLs, and DOIs render as `https://doi.org/…` links.
- 0 undefined citations in either mode (`main.log`, `main-anon.log`).

## Citation support

Each `\cite` in `paper-aina/` makes the same claim as the corresponding sentence in
`paper-closer/`, or a shortened version of it:
- `paper-closer/REFS_CHECK.md`, R7 (new citations of Phase 8);
- `paper/REFS_CHECK.md`, R3–R5.

Three citation places were reworded:
- **Introduction:** `hu2026coherence`, `wen2026value` and `omri2026inventory` are cited together
  as "recent decision-based work". What each one does is stated in Section 2, as in CLOSER.
- **Related work, Hu & Kang:** "with one tourism illustration" replaces "with one illustration on
  tourism data and an asymmetric inventory loss". This only shortens the description; the
  claim is unchanged.
- **Related work, reconciling distributions:** "reconciling distributions does not avoid this
  [hu2026coherence]" condenses the CLOSER sentence that a coherent joint distribution's reported
  marginal quantiles need not add up (REFS_CHECK R4, "the quantile aggregation gap").
