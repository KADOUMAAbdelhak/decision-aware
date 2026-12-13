# EDAS metadata: AINA 2027

To be entered **by the author** at https://edas.info/N35435. Nothing here has been entered in EDAS.
EDAS deadline shown: register paper and upload review manuscript by **26 December 2026**
(`VENUE_NOTES.md`).

## Track

**T07 Cloud and Services Computing** (main conference; EDAS track 138442).

Why T07:
- The paper's object is cloud capacity reservation: reservations per machine, failure domain and
  cluster, and the cost of over- and under-provisioning.
- Its data are two cloud cluster traces (Alibaba 2018, TimeTrack), and its related work is
  predictive autoscaling.
- Forecasting models are inputs to the study, not its contribution, which is the decision-aware
  evaluation and selection of reservation policies.

Alternatives:
- **T06 Intelligent Networking and Machine Learning:** fits the forecasting and model-selection
  side, but the paper proposes no new learning method, so reviewers there may see the
  contribution as thin.
- **General Track:** acceptable fallback if T07 is closed or the chairs move the paper.
- **Not a workshop track:** not CCPI, not M2EC, nor any other "Workshop-…" entry. The AINA workshop
  proceedings are a separate JUFO channel (level 0).

## Title

When Does Coherence Pay? Decision-Aware Evaluation of Hierarchical Forecasts for Cloud Capacity
Reservation

## Abstract (plain text, 194 words; EDAS accepts 10–1,000 words)

Cloud capacity is reserved at each hierarchy node as a forecast plus a safety margin, yet
reconciliation is judged by accuracy. On TimeTrack (D1) and Alibaba 2018 (D2), a pre-registered
study compares routes (base model, reconciliation method, margin policy) by an asymmetric
reservation cost. In reservation cost, coherence rarely pays by itself. On D2, the margin policy
changes cost more than point reconciliation in 16 of 16 parent cells (1.5–15.7 % against
0.2–1.3 %): summed child margins over-cover parents, and coherent top-down margins cost about as
much as independent ones but move violations to machines. On D1, reconciliation improves accuracy
at the most incoherent node, but not cost. A blend of bottom-up and top-down margins traces a
coherence–calibration trade-off: cheaper than bottom-up margins in 5 of 5 cells, it is not
consistently better calibrated than either. A validation-cost selector beats the accuracy-first
pipeline (c1) in 5 of 5 cells (−13.7 to −7.9 %), but on D2 not the same accuracy-selected model
with independent forecasts and independent margins (c2). This suggests enforcing coherence mainly
where reservations must partition a quota, a constraint our cost does not price. All results are
simulated on two traces.

(Taken from the built PDF, so every number matches the ledger macros. Paste it as one paragraph.)

## Keywords (EDAS: up to 6, optional)

1. Hierarchical forecasting
2. Forecast reconciliation
3. Capacity planning
4. Cloud telemetry
5. Decision-aware evaluation
6. Safety margins

The first five are the paper's keywords; the sixth is EDAS-only.

## Authors (order as in the paper)

| # | Name | Affiliation | Email | Role |
|---|---|---|---|---|
| 1 | Abdelhak Kadouma | School of Technology and Innovations, University of Vaasa, Vaasa, Finland | abdelhak.kadouma@uwasa.fi | **Corresponding author** (marked ✉ in the PDF; to be confirmed) |
| 2 | Wassim Kribaa | School of Technology and Innovations, University of Vaasa, Vaasa, Finland | wassim.kribaa@uwasa.fi | |
| 3 | Amit K. Shukla | (1) School of Technology and Innovations, University of Vaasa, Vaasa, Finland; (2) Department of Computer Science and Engineering, South Asian University, New Delhi, India | amit.shukla@uwasa.fi | |
| 4 | Mohammed Elmusrati | School of Technology and Innovations, University of Vaasa, Vaasa, Finland | moel@uwasa.fi | |

EDAS matches authors by email: each co-author needs an EDAS account under that address, or EDAS
creates one when the author is added.

## Topics to tick

The registration form has no topic field (`VENUE_NOTES.md`). If EDAS asks for topics after
registration, tick these, taken from the CFP examples in the Phase 9 brief. Check each against
the list EDAS shows, since the CFP PDF was not read here:
- Network Control and Management
- Network Performance, Analysis and Evaluation
- Grid, Cluster and Internet Computing
- Autonomic Computing and Communication

If T07 offers cloud-specific topics (e.g. cloud resource management or provisioning), prefer those.

## Files to upload

- Review manuscript: `AINA2027_WhenDoesCoherencePay.pdf` (named; 12 pages; no page numbers,
  headers or footers).
- Do **not** upload `AINA2027_WhenDoesCoherencePay_ANONYMOUS-alternative-not-for-submission.pdf`
  unless the chairs require double-blind review.
