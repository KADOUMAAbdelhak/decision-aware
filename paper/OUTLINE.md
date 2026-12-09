# Manuscript outline and page budget (Phase 7, Part B)

Written before the prose. Every quantitative statement uses a macro from `paper/numbers.tex`
(`da paper macros`); the macro names are listed per paragraph. Claim IDs refer to
`docs/paper/CLAIMS.md` (C1–C11, L1–L11).

## Title

**Working title:** *When Does Coherence Pay? Decision-Aware Evaluation of Hierarchical Forecasts
for Cloud Capacity Reservation*

Alternatives:
1. *Coherent Forecasts, Incoherent Costs: What Reconciliation Is Worth for Hierarchical Cloud
   Capacity Reservation*
2. *Beyond Forecast Accuracy: Margin Policies, Reconciliation and Route Selection for
   Hierarchical Cloud Capacity Reservation*

## Page budget (6 pages including references; IEEEtran conference, two columns)

| § | Content | Budget | Claims |
|---|---|---|---|
| Abstract | problem, approach, four findings with key numbers, scope sentence | ≤ 190 words | C3, C5, C6, C8 |
| I Introduction | per-node reservation; accuracy vs decisions; gap; four contributions; pre-registered, reproducible | 0.75 p | — (previews C3, C5, C6, C8 without new numbers) |
| II Background and related work | reconciliation; cloud forecasting / autoscaling; decision-focused learning; quantile non-additivity | 0.5 p | — |
| III Problem and methods | S, routes, R = ŷ + m, M-IND / M-BU / M-TD, PCR(λ), cost and normalisation, selector and comparators | 0.9 p | — |
| IV Experimental protocol | D1 / D2, leads, base models, folds, cross-fitting, calibration, scenarios, statistics, pre-registration, artifact | 0.8 p | — |
| V Results A–F | accuracy; policy vs reconciliation; mechanism; PCR; selector; dynamic vs static | 2.0 p | C1–C10 |
| VI Discussion and limitations | conditional operator guidance (policy families); limitations L1–L11 condensed | 0.35 p | C10, C11, L* |
| VII Conclusion | three sentences | 0.1 p | — |
| Acknowledgement / declarations | camera-ready only (funding, AI use, data and code) | ≈ 0.05 p | — |
| References | 26 entries, IEEEtran style | ≤ 0.7 p | — |

Floats (four): Fig. A (policy vs reconciliation), Fig. B (non-additivity), Fig. C (PCR
frontier), Table A (confirmatory outcomes and selector decomposition). Each ≈ 0.12–0.25 page
of one column; ≈ 0.7 page in total, included in the section budgets of V.

## Floats

- **Fig. A** = `fig3_policy_vs_recon_compact` (single column, 2.05 in). Per parent cell:
  margin-policy effect vs point-reconciliation effect, with the diagonal. Supports C3 (D2 above
  the diagonal, D1 mostly below).
- **Fig. B** = `fig4_nonadditivity_compact` (single column, 1.95 in). Both panels are kept:
  (a) Σ child / parent margin at q = 0.95, labelled exploratory; (b) M-BU vs M-IND test
  violation at parents. Panel (b) is the observable consequence (C4) and costs no extra
  height, because both panels share one row.
- **Fig. C** = `fig5_pcr_frontier_compact` (single column, 2 × 2). Two cells:
  - **D2 cpu domain:** the widest frontier, where PCR spans the most violation and cost.
    The M-TD end violates the 5 % target and the M-BU end over-covers, so the trade-off is
    visible in full (\FrontDTwoCpuDom…).
  - **D1 cpu cluster:** the contrasting case, a nearly flat frontier with cost unchanged
    across λ. D1 is the dataset where λ* = 1 is chosen most often (\LambdaOneShareDOne).
  - The D2 mem domain is omitted because it repeats the D2 cpu shape (full Fig. 5 in the
    archive).
- **Table A** = `t_paper_a` (single column). (a) H1–H5 and F-DEC1–3: Holm counts, the
  ≥ 75 % rule and \cmark / (\cmark) / \xmark for the directional hypotheses. (b) Selector
  decomposition (gain, policy part, selection part) and selector vs c2 with the rule.
- **Not in the paper** (repository and archive only): study design (Fig. 1), accuracy dot plot
  (Fig. 2), full selector figure (Fig. 6), full Pareto plot (Fig. 7), T-main-A and the
  appendix tables.

## Paragraph plan

### Abstract (≤ 190 words)
1. Problem: reservations per node of a hierarchy, and accuracy-only evaluation of reconciliation.
2. Approach: pre-registered evaluation on TimeTrack (D1) and Alibaba 2018 (D2); routes = base
   model × reconciliation × margin policy; normalised asymmetric cost; validation-only selector.
3. Findings:
   - C3: on D2 the policy matters more than reconciliation. Macros \PolicyLargerDTwo,
     \ParentCellsDTwo, \PolicyEffectDTwo, \ReconEffectDTwo; not on D1.
   - C5: PCR traces a trade-off and H1 is not supported. Macros \HTwoBUPct; H1 stated in words.
   - C6: the selector beats c1. Macros \HThreeHolds, \HCells, \HThreePct; on D2 it does not
     beat c2.
   - C8: dynamic beats static. Macros \HFiveHolds, \HCells, \HFivePct; fails on D1 cpu.
4. Scope sentence: simulation on two traces; claims conditional.

### I Introduction (0.75 p)
1. Capacity is reserved per node (machine → failure domain → cluster). Forecasts are made per
   level, and the reservation is point plus safety margin. Incoherence and reservation conflicts.
2. Reconciliation is evaluated on accuracy, but the operator acts on reservations. The margin
   is a quantile, and quantiles do not add up. Gap: no study measures what coherence is worth
   in reservation cost.
3. The question: when does coherence pay, and through which lever (point reconciliation or
   margin policy)?
4. Four contributions (bullets):
   - (i) a decision-aware evaluation protocol: routes, normalised asymmetric cost, 12
     scenarios, pre-registered (\NScenarios);
   - (ii) the finding that the margin policy, not point reconciliation, drives cost on the
     larger hierarchy (C3, scoped to D2), with a quantile non-additivity mechanism (C4,
     exploratory);
   - (iii) PCR, a one-parameter family that traces the coherence–calibration trade-off, with
     an honest negative result (C5);
   - (iv) a validation-only route selector, with a decomposition of its gain (C6, C8).
5. Pre-registration v1.0 and amendments v1.1–v1.3 (git tags); deviation log; archive with
   hashes (`results-v1.0`).

### II Background and related work (0.5 p)
1. Reconciliation: BU / TD, OLS and WLS [Hyndman 2011], MinT [Wickramasuriya 2019], ERM
   [Ben Taieb & Koo 2019], geometry and probabilistic coherence [Panagiotelis 2021, 2023],
   review [Athanasopoulos 2024]. Evaluation is overwhelmingly on accuracy.
2. Cloud workload forecasting and predictive autoscaling [Lorido-Botran 2014; Masdari 2020]
   and the cluster traces [Alibaba v2018; TimeTrack]. Reservations are usually per level.
3. Decision-focused forecasting [Elmachtoub & Grigas 2022] and the newsvendor quantile view.
   Our cost model is the asymmetric newsvendor cost.
4. Quantiles and VaR are not additive (coherent risk measures [Artzner 1999]). The
   elliptical-error argument and its condition.
5. Position: decision-aware *evaluation* and selection over existing routes, rather than a new
   forecaster.

### III Problem and methods (0.9 p)
1. Hierarchy and summing matrix S; nodes n = m bottom + aggregates; D2 sizes (\NMachDTwo,
   \NDomDTwo, \NNodesDTwo).
2. Route = (base model, reconciliation method, margin policy). Point forecast ŷ, residuals,
   margin m = q_{1−τ}(e) (type-7) on validation; reservation R = ŷ + m.
3. Policies (equations): M-IND; M-BU (R = S·R_b); M-TD with the positive-part allocation
   (amended, D-036; the registered rule is a sensitivity analysis).
4. PCR: m_b(λ) = λ m_b + (1 − λ) a_b; R(λ) = S(ŷ_b + m_b(λ)); λ ∈ {0, \LambdaStep, …, 1}
   (\NLambda values). One λ per hierarchy, chosen on validation; ties go to the larger λ.
   Endpoints: M-BU and M-TD. Honesty note in one sentence.
5. Cost: max(R − y, 0) + r·max(y − R, 0); normalised to the reactive reference (persistence +
   independent + M-IND), per node, level-mean, equal weight across levels.
6. Selector: one route per dataset × metric × lead, chosen on validation cost, per fold, over
   policies {M-IND, M-BU, M-TD, PCR} and the static profiles. Comparators: c1 (most accurate
   model on validation MASE + MinT-shrink + M-BU), c2 (same model + independent + M-IND),
   static, c5 (without PCR). The decomposition: c1 − c2 (policy) + c2 − selector (selection).

### IV Experimental protocol (0.8 p)
1. Datasets:
   - D1: \NMachDOne machines, 2 levels, measured mem / disk clusters and a constructed cpu
     cluster.
   - D2: \NMachDTwo / \NDomDTwo / 1 nodes, constructed aggregates, \DTwoDays days; cpu
     primary, mem secondary.
   - Leads: \LeadsDOne min (D1) and \LeadsDTwo min (D2).
2. Base models: persistence, seasonal naive (D2 cpu), ETS, ARIMA, Ridge, LightGBM local and
   global, DLinear, PatchTST, iTransformer, Chronos-Bolt-small; \NModelsDOne / \NModelsDTwo
   per dataset. Software: statsforecast, neuralforecast; \NSeeds seeds for neural models.
3. Folds and splits:
   - rolling-origin outer folds (\NFoldsDOne / \NFoldsDTwo), 1-day validation and test,
     \EmbargoMin-min embargo, common origin set (\ContextSteps-step context);
   - validation is cross-fitted for reconciliation (V1 / V2 halves) and for margins.
4. Reconciliation methods (\NMethods, including the independent route and NN variants).
   MinT-shrink uses the Schäfer–Strimmer estimator; ERM comes from hierarchicalforecast.
5. Scenarios: SLA τ ∈ {\TauLow, \TauPrimary} × r ∈ {\RatioList} (\NSlaScen), plus
   cost-matched quantiles (\NRatios); \NScenarios in total. Primary: SLA \TauPrimary,
   r = \RPrimary.
6. Statistics:
   - DM with the HLN correction on per-origin cost differentials, Holm within pre-declared
     families;
   - MCS at \McsPct; moving-block bootstrap with Politis–White block length;
   - practical relevance \PracticalPct; the ≥ \RulePct scenario rule (≥ \RuleMinScen of
     \NScenarios).
7. Pre-registration tags v1.0–v1.3 and the deviation log. Single machine (L11). Artifact:
   `results-v1.0`, archive manifest, `da reproduce`, smoke reproduction.

### V Results (2.0 p)
- **A. Accuracy (C1, C2; confirmatory F-REC, descriptive MCS).**
  - Gains are modest and at the incoherent top: \MaseGainBU … \MaseGainNNMinT at the D1 cpu
    cluster (incoherence \IncohDOneCpuCluster vs ≤ \IncohElsewhereMax elsewhere), better by
    > \PracticalPct in \MaseBetterBU / \MaseBetterMinT / \MaseBetterWLS / \MaseBetterNNMinT
    of \MaseCellsDOneCpu.
  - D1 / D2 mem: \MaseRelDOneMem, \MaseRelDTwoMem. Machine level: no cell.
  - BU ≈ MinT: BU share \BUShareDOneCpu / \BUShareDOneMem at D1 and \BUShareDTwo at D2
    parents.
  - ERM: \ErmWorse of \ErmCells worse.
  - Base model first: \MCSCellsModelSmaller of \MCSCells.
- **B. Policy vs reconciliation (C3; confirmatory, D2 only)** with Fig. A.
  - D2: \PolicyLargerDTwo of \ParentCellsDTwo; policy \PolicyEffectDTwo vs reconciliation
    \ReconEffectDTwo.
  - D1, the opposite: \ReconLargerDOne of \ParentCellsDOne; \PolicyEffectDOne vs
    \ReconEffectDOne.
  - C7: the best-MASE route is not the cheapest in \BestDiffersPrimary of lead cells.
  - C6 τ-b: \TauIndTd, \TauBU.
- **C. Mechanism (C4; confirmatory over-coverage, exploratory mechanism)** with Fig. B.
  - M-BU violates \ViolMBUParentsDTwo at D2 parents (target \TauPrimary) and costs
    \CostMBUvsINDParents more than M-IND.
  - Rule \RuleMBUHolds of \RuleMBUCells; F-DEC1 \FDecOneWorsePct worse vs \FDecOneBetterPct
    better of \FDecOneCells.
  - Mechanism (exploratory): ratio \NonAddRatio, coverage \NonAddCovSum vs \NonAddCovOwn,
    correlation \NonAddCorr. Condition stated.
- **D. PCR (C5; confirmatory H1, H2, H4)** with Fig. C.
  - Frontier endpoints \FrontDTwoCpuDom….
  - H1 not supported (\HOneBUHolds of \HCells vs M-BU; opposite in \HOneBUOpposite; vs M-TD
    primary \HOneTDPrimary of \HCells, rule \HOneTDHolds).
  - H2 against M-BU only (\HTwoBUHolds of \HCells, \HTwoBUPct; vs M-TD \HTwoTDHolds, vs M-IND
    \HTwoINDHolds).
  - H4 \HFourHolds of \HCells (\HFourZero zero).
  - λ* = 0 in \LambdaZeroShare; D1 λ* = 1 in \LambdaOneShareDOne.
  - Under-coverage remains: \ViolMachPCRDTwoCpu vs \ViolMachTDDTwoCpu, and
    \ViolMachPCRDTwoMem vs \ViolMachTDDTwoMem.
- **E. Selector (C6; confirmatory H3, decomposition descriptive)** with Table A.
  - H3 \HThreeHolds of \HCells, \HThreePct.
  - Decomposition D2: \GainDTwoCpu = \PolDTwoCpu + \SelDTwoCpu; D1 cpu: \GainDOneCpu,
    \PolDOneCpu, \SelDOneCpu.
  - vs c2: D2 \VsCTwoDTwoCpu / \VsCTwoDTwoMem, rule fails; D1 \VsCTwoDOneRange.
- **F. Dynamic vs static (C8; confirmatory H5, F-DEC2), one paragraph.**
  - H5 \HFiveHolds of \HCells (\HFivePct); fails on D1 cpu (\HFiveShareDOneCpu of scenarios;
    static chosen in \StaticShareSlaOne of sla1 selections).
  - F-DEC2 \FDecTwoTDPct (median \FDecTwoTDMedian) of \FDecTwoCells.
  - C9 calibration under shift, one sentence: \ViolIndFive; fold-5 shift \ViolFoldFive.

### VI Discussion and limitations (0.35 p)
1. Operator guidance, conditional and evidence-scoped:
   - on a deep hierarchy with constructed aggregates (D2-like), choose the margin policy first;
     coherent policies, either M-BU-like or M-TD-like by cost asymmetry;
   - on a shallow hierarchy with an incoherent constructed top (D1-like), reconciliation and
     route selection matter more;
   - rules are stable at the family level, not the route level (C10: \ModalFamily vs
     \ModalRoute; \NonModalWithinFive within \PracticalPct).
2. C11 (exploratory): incoherence and gain, ρ \RhoBU / \RhoMinT over \RhoCells cells, driven by
   D1.
3. Limitations, condensed:
   - L1 constructed aggregates; L2 short D2 (\NFoldsDTwo folds);
   - L3 / L4 PatchTST and grid edges; L5 MinT-sample \MintSampleNE of \MintSampleCells;
   - L6 ERM; L7 unclipped reservations;
   - L8 q = \QMedian conditioning; L9 PCR post hoc; L10 the M-TD amendment; L11 one machine.

### VII Conclusion (3 sentences)
Coherence pays through the margin policy on deep hierarchies (D2) and through route selection
on shallow ones (D1). PCR traces the trade-off but does not remove it. Decision-aware
selection beats accuracy-aware selection on both datasets, but not the strongest coherent
policy on D2.

## Revision note (Phase 7 revision)

- The answer to the title is now "in reservation cost, coherence rarely pays by itself" (Abstract,
  end of I, VI opening, VII).
- New C12 paragraph "The price of coherence" in V-C.
- c1 is justified in III.
- The operator diagnostic in VI is the validation ratio Σ child margins / parent margin
  (exploratory).
- The new references are in II.
- Table I: short caption with a note below the table.
- See PHASE7_REPORT §13.
