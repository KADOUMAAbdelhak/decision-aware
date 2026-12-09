# Reference verification (Phase 7)

All 32 entries in `paper/refs.bib` are cited (27 in the first draft, 5 added in the revision, §R). Each was checked on 2026-12-09 against a primary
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
| holm1979simple | JSTOR 4615733 | author confirmation (revision) | no DOI exists; the JSTOR page blocks automated access. The author confirmed vol. 6, no. 2, pp. 65–70; `% VERIFY` removed |
| kunsch1989jackknife | DOI 10.1214/aos/1176347265 | Crossref | match |
| politis2004automatic | DOI 10.1081/ETC-120028836 | Crossref | match |
| hyndman2006another | DOI 10.1016/j.ijforecast.2006.03.001 | Crossref | match |
| zeng2023transformers | DOI 10.1609/aaai.v37i9.26317 | Crossref | match (DLinear) |
| nie2023patchtst | ICLR 2023 | official ICLR 2023 poster page (iclr.cc/virtual/2023/poster/10876): title and 4 authors; arXiv comment "Accepted by ICLR 2023" | match (revision: replaced the arXiv entry) |
| liu2024itransformer | ICLR 2024 | official ICLR 2024 proceedings page (proceedings.iclr.cc, hash 2ea18fdc…): title, 7 authors, venue | match (revision: replaced the arXiv entry) |
| ansari2024chronos | TMLR 2024 | TMLR paper list (jmlr.org/tmlr/papers, November 2024) and its BibTeX (`gerNCVqqtR.bib`) | match; author names follow the TMLR record ("Ali Caner Turkmen", "Bernie Wang"; arXiv lists "Caner Turkmen", "Yuyang Wang") (revision: replaced the arXiv entry) |
| ke2017lightgbm | NeurIPS proceedings URL | official page | title and 8 authors match |
| garza2022statsforecast | github.com/Nixtla/statsforecast | the repository's README citation block | match |
| olivares2022neuralforecast | github.com/Nixtla/neuralforecast | the repository's README citation block | match |
| meliani2025timetrack | DOI 10.1109/icc52391.2025.11161298 | Crossref (title, venue, pages 1978–1983, year) and the EURECOM record (publication 8076 and its BibTeX) for the author names | match: "Meliani, Abd Elghani", "Arora, Sagar", "Ksentini, Adlen", "Knopp, Raymond" (Crossref's fields are malformed); `% VERIFY` removed |
| guo2019limits | DOI 10.1145/3326285.3329074 | Crossref | match (7 authors; subtitle "an analysis of Alibaba datacenter traces") |
| loridobotran2014review | DOI 10.1007/s10723-014-9314-7 | Crossref | match |
| elmachtoub2022smart | DOI 10.1287/mnsc.2020.3922 | Crossref | match |
| artzner1999coherent | DOI 10.1111/1467-9965.00068 | Crossref | match |
| embrechts2002correlation | DOI 10.1017/CBO9780511615337.008 | Crossref | match (chapter in *Risk Management: Value at Risk and Beyond*, CUP) |

**Verified:** 32 of 32 (Holm by author confirmation, since no automated record is reachable). **% VERIFY:** none.

Two works were verified but are not cited, to save space: Panagiotelis et al. 2021
(10.1016/j.ijforecast.2020.06.004) and Masdari & Khoshnevis 2020 (10.1007/s10586-019-03010-3).

**Required coverage:**

| topic | entries |
|---|---|
| optimal combination | hyndman2011optimal |
| MinT | wickramasuriya2019optimal |
| ERM | bentaieb2019regularized |
| probabilistic coherence | panagiotelis2023probabilistic, rangapuram2021endtoend (end-to-end) |
| review | athanasopoulos2024review |
| Schäfer–Strimmer | schafer2005shrinkage |
| DM | diebold1995comparing |
| HLN | harvey1997testing |
| MCS | hansen2011model |
| Holm | holm1979simple |
| moving-block bootstrap | kunsch1989jackknife |
| Politis–White | politis2004automatic |
| DLinear | zeng2023transformers |
| PatchTST | nie2023patchtst |
| iTransformer | liu2024itransformer |
| Chronos | ansari2024chronos |
| LightGBM | ke2017lightgbm |
| Nixtla hierarchicalforecast | olivares2022hierarchicalforecast |
| Nixtla statsforecast | garza2022statsforecast |
| Nixtla neuralforecast | olivares2022neuralforecast |
| TimeTrack | meliani2025timetrack |
| Alibaba 2018 | guo2019limits |
| cloud autoscaling survey | loridobotran2014review; recent workload-prediction survey: feng2025application |
| decision-focused learning (SPO) | elmachtoub2022smart |
| hierarchical forecasts evaluated by decisions | omri2026inventory (inventory), wen2026value (energy trading) |
| quantile / VaR non-additivity | artzner1999coherent, embrechts2002correlation, hu2026coherence |

**Self-citations:** none. There are no bibliographic records in the repository, so they are
marked `% AUTHOR-TODO` in `sections/background.tex`.

Notes:
- IEEEtran.bst does not print the `doi` field; the DOIs stay in the `.bib` for checking.
- No bibliographic detail was taken from memory alone.
- The base model used is Chronos-Bolt-small. The TMLR paper describes the Chronos family, not the Bolt
  variant, so the text says "from the Chronos family".

## R. Phase 7 revision

### R1. Added entries

| key | identifier | checked against | result |
|---|---|---|---|
| rangapuram2021endtoend | PMLR vol. 139, pp. 8832–8843 | official PMLR page (proceedings.mlr.press/v139/rangapuram21a.html), citation meta tags | title, 6 authors, pages and venue match |
| hu2026coherence | arXiv 2609.15167 (v1, 2026-09-14) | arXiv API | title and 2 authors match; preprint, not peer reviewed |
| wen2026value | DOI 10.1016/j.ejor.2025.12.011 | Crossref | match (EJOR 332(2), 492–504, 2026); arXiv 2501.16086 is the preprint |
| omri2026inventory | DOI 10.1080/01605682.2025.2566323 | Crossref | match (JORS 77(10), 2868–2894; online 2025-10-06, print 2026) |
| feng2025application | DOI 10.26599/TST.2024.9010024 | Crossref | match (Tsinghua Sci. Technol. 30(1), 34–54, 2025) |

Two websites refused automated access, and I did not try to get around either check: OpenReview
(challenge on API v1 and v2) and dblp (challenge page). PatchTST, iTransformer and Chronos were
verified from the conference and journal sites listed in the main table.

### R2. Literature check: "We are not aware of a study that measures what coherence is worth in reservation cost"

Searches on 2026-12-09:

**Web search**
1. "hierarchical forecast reconciliation evaluated by inventory performance safety stock journal"
2. "forecast reconciliation decision cost capacity reservation cloud hierarchical coherent
   quantile" (extended)
3. "survey workload prediction cloud computing 2023 ACM Computing Surveys OR IEEE"

**Crossref bibliographic queries**
- "hierarchical forecast reconciliation inventory performance decision"
- "impact of hierarchical forecasting on inventory costs service level"
- "cloud workload prediction survey deep learning"
- "survey predictive autoscaling cloud machine learning"

**Close work found and now cited**
- **Hu & Kang (arXiv 2026):** reconciled quantiles need not add up, and rankings reverse under an
  asymmetric inventory loss. This is the closest to our quantile non-additivity argument.
- **Wen & Pinson (EJOR 2026):** value-oriented reconciliation for energy trading.
- **Omri et al. (JORS 2026):** inventory performance of BU / TD / MinT in a vaccine supply chain.

**Not cited**
- Walmart ERM preprint (engrXiv): not peer reviewed; inventory simulation.
- SHARQ (Han et al., AISTATS 2021): reconciled quantile training, evaluated on accuracy.
- A personal GitHub project with a capacity-shortfall metric.

**Result.** None of these measures the reservation cost of coherence across margin policies
(independent, summed, top-down) for hierarchical capacity reservation. The sentence is kept,
hedged and narrowed to "across margin policies". The close works are cited just before it.

### R3. Citation-support audit (every `\cite`)

"Supported" means the cited work states or shows what the sentence attributes to it, judged from
its title, abstract or official description (and, for the classical works, their well-known main
result).

| section | sentence (short) | cited | supported? | note |
|---|---|---|---|---|
| I | forecasts drive reservations, most visibly predictive autoscaling | loridobotran2014review, feng2025application | yes | **Re-cited:** the draft cited [1] for "per rack for capacity and power planning … admission control", which the autoscaling review does not cover. The per-level list is now uncited setup description, and the citations support only the autoscaling clause. |
| I | reconciliation maps base forecasts onto the coherent subspace | hyndman2011optimal, wickramasuriya2019optimal, athanasopoulos2024review | yes | |
| I | quantiles do not add across nodes | artzner1999coherent, embrechts2002correlation | yes | VaR is not additive in general |
| I | reported quantiles need not add up; rankings change under asymmetric inventory loss | hu2026coherence | yes | abstract |
| I | reconciles by decision value | wen2026value | yes | abstract |
| I | evaluates hierarchical forecasts by inventory performance | omri2026inventory | yes | title and abstract |
| II | regression onto the coherent subspace (OLS) | hyndman2011optimal | yes | **Rephrased:** "(OLS, WLS)" became "(OLS)"; WLS is attributed to the MinT paper. |
| II | MinT minimises the trace; WLS as its diagonal case | wickramasuriya2019optimal | yes | |
| II | shrinkage estimate after Schäfer and Strimmer | schafer2005shrinkage | yes | |
| II | ERM drops the unbiasedness constraint | bentaieb2019regularized | yes | title |
| II | probabilistic reconciliation and end-to-end coherent models | panagiotelis2023probabilistic, rangapuram2021endtoend | yes | |
| II | review | athanasopoulos2024review | yes | |
| II | decision-based evaluations in inventory and energy trading | omri2026inventory, wen2026value | yes | |
| II | forecasts drive predictive autoscaling; recent survey | loridobotran2014review, feng2025application | yes | |
| II | public traces with group structure | guo2019limits, meliani2025timetrack | yes | Guo et al. analyse the Alibaba 2018 trace; TimeTrack describes a 7-node cluster dataset |
| II | SPO trains for a downstream cost | elmachtoub2022smart | yes | |
| II | VaR not subadditive in general | artzner1999coherent | yes | |
| II | elliptical: quantile of a sum ≤ sum of quantiles for q > 0.5; equality under perfect correlation | embrechts2002correlation | yes | their result on VaR subadditivity for elliptical distributions |
| II | linear reconciliation cannot preserve non-median quantiles | hu2026coherence | yes | abstract |
| III | MASE | hyndman2006another | yes | |
| IV | TimeTrack data; Alibaba 2018 data | meliani2025timetrack, guo2019limits | yes | |
| IV | ETS and ARIMA (statsforecast) | garza2022statsforecast | yes | software |
| IV | LightGBM | ke2017lightgbm | yes | |
| IV | DLinear, PatchTST, iTransformer | zeng2023transformers, nie2023patchtst, liu2024itransformer | yes | |
| IV | neuralforecast | olivares2022neuralforecast | yes | software |
| IV | Chronos-Bolt-small, from the Chronos family | ansari2024chronos | partly | **Rephrased:** the paper describes Chronos, not the Bolt variant. |
| IV | ERM from hierarchicalforecast | bentaieb2019regularized, olivares2022hierarchicalforecast | yes | |
| IV | DM, HLN, Holm, MCS | diebold1995comparing, harvey1997testing, holm1979simple, hansen2011model | yes | |
| IV | moving-block bootstrap; Politis–White block length | kunsch1989jackknife, politis2004automatic | yes | |
| VI | coherent probabilistic reconciliation not evaluated | panagiotelis2023probabilistic, rangapuram2021endtoend | yes | |

**Result:** every citation supports its sentence. Three phrasings were changed (I first sentence,
II OLS / WLS, IV Chronos-Bolt).

## R4. Positioning against [8]–[10] (revision 2)

Read on 2026-12-09. Reference numbers are those in the PDF.

### [8] Hu & Kang, arXiv 2609.15167v1

Read: abstract, §1–2, §4.4, §5, §7 and §8 of the arXiv HTML.

- **Mostly theory.**
  - When a constraint set fixes a predictive distribution (Prop. 1).
  - Which affine maps preserve marginal quantiles. Theorem 4: non-median quantiles generally
    cannot be preserved in a genuine hierarchy.
  - All-level quantile additivity holds iff the errors are comonotonic (Prop. 7). §4.4 states the
    resulting trade-off: arithmetic consistency of published quantiles against their
    calibration / pinball loss.
  - Constrained decisions under Bregman loss (Cor. 8).
- **One empirical illustration:** Australian quarterly tourism (85 series, national / 8 states /
  76 regions), 28 one-quarter-ahead origins.
  - One base model (ETS) and a fixed Gaussian working distribution with Schäfer–Strimmer
    covariance.
  - BU and MinT-shrink applied as affine maps.
  - The authors say it establishes existence and magnitude, not prevalence.
- **Losses:** a scaled squared error and a scaled newsvendor-type loss (overage 1, underage 4,
  q = 0.8). They compare a mean report against a quantile action and find a ranking reversal,
  which they call descriptive (circular-block bootstrap, no test).
- **Not studied:**
  - margin policies (independent, summed bottom-up, top-down allocation) compared by decision cost;
  - route or model selection, pre-registered tests, cloud or telemetry data, or several datasets.
- **Relation to this paper:** §4.4 is the theoretical counterpart of our coherence–calibration
  trade-off, and their quantile aggregation gap matches our non-additivity mechanism (C4). What we
  add is empirical and decision-cost based: margin policies compared by reservation cost on two
  cloud traces, many base models and reconciliation methods, pre-registered tests, and
  validation-cost route selection.

### [9] Wen & Pinson, EJOR 2026

From the abstract (arXiv 2501.16086, the preprint of the EJOR article).

- Proposes value-oriented reconciliation of point forecasts. Agents have heterogeneous losses; a
  Nash-bargaining game is solved by primal-dual ERM. The application is aggregated wind-energy
  trading with a profit-allocation rule.
- Not studied: safety margins, margin policies, capacity reservation or cloud data.

### [10] Omri et al., JORS 2026

From the publisher's abstract, via a search restricted to the publisher's site; the Cardiff
repository page requires a bot check.

- Evaluates BU, TD and MinT, each with ETS and ARIMA base forecasts, by forecast accuracy and
  inventory performance. Inventory runs under a periodic reorder-point, order-up-to-level policy
  in a four-level childhood vaccine supply chain (one country).
- Finds that BU is accurate and performs well in inventory, while TD sometimes gives better
  inventory efficiency despite lower accuracy.
- Not studied: margin policies as separate objects, route selection, or cloud data.

### Related work surfaced by [8], not cited

Not cited, to stay within 6 pages. Listed so that you can decide.

- **Ho-Nguyen, Alipour, Panagiotelis & Athanasopoulos, "Optimal forecast reconciliation for
  quantiles":** Monash working paper 04/26, not peer reviewed. It reconciles quantiles directly,
  which is close to our margin policies.
- **Kolassa 2023, "Do we want coherent hierarchical forecasts, or minimal MAPEs or MAEs? (We won't
  get both!)":** IJF 39(4), 1512–1517, a commentary. Neither was verified against Crossref here.

## R5. The two works cited by [8] (revision 3, 2026-12-09)

Both verified and cited in Section II, next to [8].

### Kolassa 2023

- **Source:** Crossref record DOI 10.1016/j.ijforecast.2022.11.006.
- **Record:** Stephan Kolassa, "Do we want coherent hierarchical forecasts, or minimal MAPEs or
  MAEs? (We won't get both!)", International Journal of Forecasting 39(4), 1512–1517, published
  October 2023. Type: journal-article. All fields match the bib entry.
- **What the text cites it for:** coherence and minimal absolute or percentage errors cannot both
  be had. This is what the title states; [8] cites it for the same point (quantile non-additivity
  and the elicited functional).

### Ho-Nguyen et al. 2026

- **Source:** RePEc / IDEAS record, handle `RePEc:msh:ebswps:2026-4`.
- **Record:** Nam Ho-Nguyen, Hossein Alipour, Anastasios Panagiotelis, George Athanasopoulos,
  "Optimal Forecast Reconciliation for Quantiles", Monash Econometrics and Business Statistics
  Working Papers 4/26, Monash University, Department of Econometrics and Business Statistics, 2026.
- **Not in Crossref:** expected for a working paper.
- **Monash PDF:** the file URL listed on RePEc returns HTTP 403 to automated requests; not bypassed.
  The record therefore rests on RePEc, which the brief accepts.
- **Abstract (RePEc):** reconciliation that targets a given quantile level by minimising expected
  pinball loss, with sample-based expectations and a smoothed pinball loss.
- **In the text:** labelled "(working paper)", because it is not peer reviewed. No month, pages or
  URL were added beyond the record.
