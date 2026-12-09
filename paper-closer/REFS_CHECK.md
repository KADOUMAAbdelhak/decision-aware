# Reference check: CLOSER regular paper (Phase 8)

`paper-closer/refs.bib` holds 37 entries: the 34 verified entries of the IEEE version (see
`paper/REFS_CHECK.md`, sections R1–R5) and 3 Phase 8 additions. No entry carries `% VERIFY`.

**Rendering**
- Style: `apalike` author–year, from the SCITEPRESS template, cited with `\cite` only; the template
  has no natbib.
- Checked in the built PDF:
  - software entries: StatsForecast, NeuralForecast and HierarchicalForecast, with their GitHub URLs;
  - the arXiv entry, Hu & Kang: "arXiv:2609.15167";
  - the working paper, Ho-Nguyen et al.: "Working Paper 4/26, Monash University …";
  - the AI-system entry: "Anthropic (2026). Claude. https://www.anthropic.com/claude".
- No undefined citations in either mode.

## R6. New entries (verified 2026-12-09)

| Key | Record | Verified against | Fields checked |
|---|---|---|---|
| `rzadca2020autopilot` | Rzadca, Findeisen, Swiderski, Zych, Broniek, Kusmierek, Nowak, Strack, Witusowski, Hand, Wilkes. "Autopilot: Workload Autoscaling at Google". Proc. 15th European Conference on Computer Systems (EuroSys '20), ACM, pp. 1–16, 2020. | Crossref, DOI 10.1145/3342195.3387524 (title "Autopilot", subtitle "workload autoscaling at Google") | Authors (11), title and subtitle, proceedings, pages, year, publisher |
| `kumar2026predictscale` | Kumar, Verma, Verma, Buyya. "Predictscale: Proactive Autoscaling via Workload Forecasting for Edge Microservices Application". 2026 IEEE 26th Int. Symp. on Cluster, Cloud and Internet Computing Workshops (CCGridW), IEEE, pp. 95–102, 2026. | Crossref, DOI 10.1109/ccgridw69005.2026.00037 | Authors, title, proceedings, pages, year, publisher |
| `anthropic2026claude` | Anthropic. "Claude". https://www.anthropic.com/claude, 2026. Note: "model and version: AUTHOR-TODO". | Official page URL as given in the brief | **AUTHOR-TODO**: the model and version used. The placeholder is visible in the PDF until it is filled in. |

## R7. Citation support for every new `\cite` in paper-closer/

These are the citations, or citation places, not present in the IEEE text. Citations carried over
unchanged from the IEEE text are covered by `paper/REFS_CHECK.md`, section R3.

| § | Claim in the text (shortened) | Cited | Support |
|---|---|---|---|
| 1 | Workload forecasts drive reservations, most visibly in predictive autoscaling | loridobotran2014review, **rzadca2020autopilot**, feng2025application | Autopilot is a production autoscaler that sets resource limits from past usage (title and abstract level) |
| 1 | The manuscript text was drafted with AI assistance | **anthropic2026claude** | The system named in the declaration (CLOSER rule: sections with AI-generated text cite the AI system) |
| 2.1 | BU sums bottom forecasts; TD splits by historical or forecast proportions | (none; textbook definitions) | — |
| 2.1 | ERM "learns the reconciliation matrix by regularised empirical risk minimisation" | bentaieb2019regularized | Title: "Regularized regression for hierarchical forecasting without unbiasedness conditions" (KDD 2019) |
| 2.1 | Probabilistic reconciliation "scores them with proper scores" | panagiotelis2023probabilistic | Title: "Probabilistic forecast reconciliation: Properties, evaluation and score optimisation" |
| 2.2 | Omri et al. compare bottom-up, top-down and MinT forecasts by inventory performance | omri2026inventory | Publisher abstract (`paper/REFS_CHECK.md` R4) |
| 2.2 | A coherent joint distribution's reported marginal quantiles still need not add up | hu2026coherence | Abstract and §4.3–4.4 (R4 bullets: the quantile aggregation gap) |
| 2.3 | Production autoscalers set resource limits automatically from historical usage | **rzadca2020autopilot** | Title and subtitle; Autopilot's recommenders use historical usage |
| 2.3 | Proactive autoscaling from workload forecasts extended to edge microservices | **kumar2026predictscale** | Title |
| 2.3 | "These systems … do not address coherence across levels of a hierarchy" | (reading of the two works) | Hedged statement about the two cited systems only |
| 3.4 | MASE definition | hyndman2006another | "Another look at measures of forecast accuracy" defines MASE |
| 4.6 | Diebold–Mariano statistic: mean differential over a long-run standard error; asymptotically normal | diebold1995comparing | Standard description of the DM test |
| 7 | Probabilistic reconciliation is not evaluated | panagiotelis2023probabilistic, rangapuram2021endtoend | As in the IEEE limitations |

## Not added

- **Further 2023–2025 cloud-forecasting works:** the Crossref search also returned AWS
  practitioner and *Scientific Reports* 2026 autoscaling papers. They were not added, so the list
  stays at two verified works beyond the two surveys, as the brief asks for 1–2.
- **No `% VERIFY` entries.**
