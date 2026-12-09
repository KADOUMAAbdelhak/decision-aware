# Reference verification (Phase 7)

All 27 entries in `paper/refs.bib` are cited. Each was checked on 2026-12-09 against a primary
record: the Crossref REST API (`api.crossref.org/works/<DOI>`), the arXiv API
(`export.arxiv.org/api/query?id_list=…`) or the official page. Title, authors, venue, year,
volume, issue and pages in the `.bib` match the record unless a note says otherwise.

| key | identifier | checked against | result |
|---|---|---|---|
| hyndman2011optimal | DOI 10.1016/j.csda.2011.03.006 | Crossref | match |
| wickramasuriya2019optimal | DOI 10.1080/01621459.2018.1448825 | Crossref | match |
| bentaieb2019regularized | DOI 10.1145/3292500.3330976 | Crossref | match |
| panagiotelis2023probabilistic | DOI 10.1016/j.ejor.2022.07.040 | Crossref | match |
| athanasopoulos2024review | DOI 10.1016/j.ijforecast.2023.10.010 | Crossref | match |
| schafer2005shrinkage | DOI 10.2202/1544-6115.1175 | Crossref | match (Crossref lists no pages; none given) |
| olivares2022hierarchicalforecast | arXiv 2207.03517 | arXiv API | match (8 authors) |
| diebold1995comparing | DOI 10.1080/07350015.1995.10524599 | Crossref | match |
| harvey1997testing | DOI 10.1016/S0169-2070(96)00719-4 | Crossref | match |
| hansen2011model | DOI 10.3982/ECTA5771 | Crossref | match; Crossref has no author list for this DOI, authors confirmed by the Crossref record of the working paper (10.2139/ssrn.522382: Hansen, Lunde, Nason) |
| holm1979simple | JSTOR 4615733 | **% VERIFY** | no DOI in Crossref; the JSTOR page returned a bot challenge, so volume 6(2), pp. 65–70 is not confirmed automatically |
| kunsch1989jackknife | DOI 10.1214/aos/1176347265 | Crossref | match |
| politis2004automatic | DOI 10.1081/ETC-120028836 | Crossref | match |
| hyndman2006another | DOI 10.1016/j.ijforecast.2006.03.001 | Crossref | match |
| zeng2023transformers | DOI 10.1609/aaai.v37i9.26317 | Crossref | match (DLinear) |
| nie2022patchtst | arXiv 2211.14730 | arXiv API | match |
| liu2023itransformer | arXiv 2310.06625 | arXiv API | match |
| ansari2024chronos | arXiv 2403.07815 | arXiv API | match (18 authors) |
| ke2017lightgbm | NeurIPS proceedings URL | official page | title and 8 authors match |
| garza2022statsforecast | github.com/Nixtla/statsforecast | the repository's README citation block | match |
| olivares2022neuralforecast | github.com/Nixtla/neuralforecast | the repository's README citation block | match |
| meliani2025timetrack | DOI 10.1109/icc52391.2025.11161298 | Crossref | **% VERIFY** author names: Crossref gives given "Meliani Abd", family "Elghani", and "Arora"/"Sagar" in swapped fields. The `.bib` uses "Meliani, Abdelghani" and "Arora, Sagar", which is our reading. Earlier (Phase 6) "Abdelghani" was removed from DATA.md as unverified, so check it against IEEE Xplore. Title, venue, pages 1978–1983 and year match. |
| guo2019limits | DOI 10.1145/3326285.3329074 | Crossref | match (7 authors; subtitle "an analysis of Alibaba datacenter traces") |
| loridobotran2014review | DOI 10.1007/s10723-014-9314-7 | Crossref | match |
| elmachtoub2022smart | DOI 10.1287/mnsc.2020.3922 | Crossref | match |
| artzner1999coherent | DOI 10.1111/1467-9965.00068 | Crossref | match |
| embrechts2002correlation | DOI 10.1017/CBO9780511615337.008 | Crossref | match (chapter in *Risk Management: Value at Risk and Beyond*, CUP) |

**Verified:** 25 of 27. **% VERIFY (2):** `holm1979simple` (volume, issue and pages) and
`meliani2025timetrack` (author given and family names).

Two works were verified but are not cited, to save space: Panagiotelis et al. 2021
(10.1016/j.ijforecast.2020.06.004) and Masdari & Khoshnevis 2020 (10.1007/s10586-019-03010-3).

**Required coverage:**

| topic | entries |
|---|---|
| optimal combination | hyndman2011optimal |
| MinT | wickramasuriya2019optimal |
| ERM | bentaieb2019regularized |
| probabilistic coherence | panagiotelis2023probabilistic |
| review | athanasopoulos2024review |
| Schäfer–Strimmer | schafer2005shrinkage |
| DM | diebold1995comparing |
| HLN | harvey1997testing |
| MCS | hansen2011model |
| Holm | holm1979simple |
| moving-block bootstrap | kunsch1989jackknife |
| Politis–White | politis2004automatic |
| DLinear | zeng2023transformers |
| PatchTST | nie2022patchtst |
| iTransformer | liu2023itransformer |
| Chronos | ansari2024chronos |
| LightGBM | ke2017lightgbm |
| Nixtla hierarchicalforecast | olivares2022hierarchicalforecast |
| Nixtla statsforecast | garza2022statsforecast |
| Nixtla neuralforecast | olivares2022neuralforecast |
| TimeTrack | meliani2025timetrack |
| Alibaba 2018 | guo2019limits |
| cloud autoscaling survey | loridobotran2014review |
| decision-focused learning (SPO) | elmachtoub2022smart |
| quantile / VaR non-additivity | artzner1999coherent, embrechts2002correlation |

**Self-citations:** none. There are no bibliographic records in the repository, so they are
marked `% AUTHOR-TODO` in `sections/background.tex`.

Notes:
- IEEEtran.bst does not print the `doi` field; the DOIs stay in the `.bib` for checking.
- No bibliographic detail was taken from memory alone.
- The Chronos base model used is Chronos-Bolt-small; the citation is the Chronos paper, the only
  primary reference for the model family.
