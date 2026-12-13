# Venue search: "When Does Coherence Pay?" (December 2026)

**Date:** 2026-12-13. Research and report only; nothing was submitted, registered or filled in.

**Paper scope** (from `paper-closer/main-anon.pdf` and `docs/paper/CLAIMS.md`)
- Evaluates hierarchical forecasts by the cost of the capacity reservations they produce, not only
  by accuracy.
- Data: two cloud telemetry hierarchies (TimeTrack OAI CI/CD cluster; Alibaba 2018 trace).
- Compares margin policies (independent, bottom-up, top-down) and a partial-coherence blend, and
  tests a validation-only route selector.
- Pre-registered and simulated.
- Fits: cloud resource management and capacity planning; performance engineering; applied
  forecasting for systems; network and service management.

**Existing manuscripts**
- **CLOSER version** (`paper-closer/`): SCITEPRESS, 12 pages, about 42,000 characters, anonymous
  build ready.
- **IEEE version** (`paper/`): IEEEtran conference, 6 pages, about 29,700 characters, anonymous
  build ready.

## How JUFO was checked

- **Sources**
  - Public API: `https://jufo-rest.csc.fi/v1.1/etsi.php?nimi=…` and
    `https://jufo-rest.csc.fi/v1.1/kanava/<Jufo_ID>`, queried 2026-12-13.
  - Portal: https://jfp.csc.fi/jufoportal, opened read-only in the browser.
- **Years**
  - The API's `Jufo_history` runs to **2026**.
  - In the portal, the **"New level" column is empty for every channel checked**, so the 2027
    levels have **not been published yet**.
  - In the tables, "2027" therefore means "not yet published". The 2023–2026 history is shown so
    that stability can be judged.
- **Rule applied:** a conference paper is classified by its conference series if JUFO lists it.
  Otherwise it is classified by the proceedings series, and failing that by the publisher.
- **Publisher channels** used as the fallback:

  | Jufo_ID | Name | Type | Level 2023–2026 |
  |---|---|---|---|
  | 5475 | IEEE | Book publisher | 1 |
  | 5474 | IEEE Computer Society Press | Book publisher | 1 |
  | 5098 | ACM | Book publisher | 1 |
  | 5952 | Springer | Book publisher | 2 |
  | 8695 | SCITEPRESS | Book publisher | **0** (this is why CLOSER is excluded) |

- **Series not listed under any name tried:**
  - IFIP/IEEE IM and IEEE NetSoft;
  - IFIP Networking;
  - ACM/SPEC ICPE and IEEE/ACM CCGrid;
  - Euro-Par, ACM SAC and IEEE IC2E;
  - ACM e-Energy, EuroMLSys and IWQoS.

  For these the publisher (or a listed book series) decides the level. This fallback follows the
  rule given in the brief. **Confirm it with your library or research services** before relying on
  it, because it is an inference and not a JUFO entry for the venue itself.

## Ranked candidates that meet 1a (JUFO ≥ 1) and 1b (scope)

✔ = meets; ✘ = does not; ~ = partly. Criteria:
- **1c:** paper deadline in December or January.
- **1d:** conference held around March–May.
- **1e:** Europe or the Middle East / North Africa.

| Rank | Venue | JUFO (Jufo_ID, level 2026) | Paper deadline | Conference | 1c | 1d | 1e |
|---|---|---|---|---|---|---|---|
| 1 | **IEEE ICFEC 2027** | Series 94224, level 1 | **20 Dec 2026** | 24–27 May 2027, Dallas–Fort Worth, USA | ✔ | ✔ | ✘ |
| 2 | **AINA 2027** | Series 50433, level 1; book series LNDECT 88115, level 1 | **25 Dec 2026 (hard)** | 24–26 Mar 2027, Tirana, Albania | ✔ | ✔ | ✔ |
| 3 | **ICPE 2027 Emerging Research track** | ICPE not listed → ACM 5098, level 1 | 1 Feb 2027 | 24–28 May 2027, Gothenburg, Sweden | ~ | ✔ | ✔ |
| 4 | **HotCloudPerf 2027** (ICPE workshop) | Not listed → ACM 5098, level 1 | Abstract 25 Jan, paper 1 Feb 2027 | 24 or 25 May 2027, Gothenburg | ~ | ✔ | ✔ |
| 5 | **SCALE Cloud 2027** (CCGrid workshop) | Not listed → IEEE 5475, level 1 | 15 Feb 2027 | 24 May 2027, Dallas–Fort Worth | ✘ | ✔ | ✘ |
| 6 | **IEEE ICDCS 2027** | Series 58061, **level 2** | 6 Jan 2027 (aggregator only, **not confirmed**) | July 2027, Melbourne (aggregator) | ✔? | ✘ | ✘ |

AINA is the only candidate that meets all five criteria. ICFEC misses only the location.

### 1. IEEE ICFEC 2027: 11th IEEE International Conference on Fog and Edge Computing

- **CFP:** https://fcrlab.unime.it/icfec2027/, co-located with CCGrid 2027 (https://hpcclab.org/ccgrid27/).
- **JUFO:**
  - Series 94224, "IEEE International conference on fog and edge computing" (ICFEC).
  - Type: journal/series.
  - Level 1 in 2026. The history is empty for 2023–2025, so the channel was newly levelled in
    2026.
  - 2027 level not yet published.
  - Proceedings channel: IEEE Computer Society CPS (publisher 5474, level 1).
- **Dates:**
  - No abstract deadline is listed.
  - Paper: **20 Dec 2026**, 23:59 AoE.
  - Notification: 20 Jan 2027. Camera-ready: 16 Mar 2027.
  - Conference: 24–27 May 2027, Dallas–Fort Worth, Texas, USA. In person: CCGrid requires one
    author to present in person.
- **Format:**
  - IEEE conference template, at most **10 letter-size pages including references**; up to 2 paid
    extra pages in the final version.
  - Papers may be accepted as regular papers or as 4-page poster papers instead.
- **Review:** **double-blind**. Remove project and repository names, acknowledgements and funding;
  cite your own work in the third person.
- **Preprints:** the ICFEC page says nothing. CCGrid 2027, its host, allows arXiv but asks
  authors not to post or update the arXiv version during review.
- **AI policy:** content generated by AI must be disclosed **in the acknowledgements of the
  submitted paper**, naming the system and the sections concerned. Editing and grammar help needs
  no disclosure.
- **Acceptance rate:** not published on the CFP; not found.
- **Scope fit:**
  - Quoted topics: "Resource management, task scheduling, and capacity planning solutions"; "Performance monitoring and metering of infrastructures along the compute continuum".
  - The paper is about capacity reservation from hierarchical forecasts, which fits the
    capacity-planning topic directly. However, the data come from a CI/CD cluster and a
    datacenter, not from edge or fog systems.
- **Risks:**
  - The deadline is **7 days away**.
  - The edge framing is weak; reviewers may see the paper as a cloud paper.
  - It is in the USA, so travel is costly.
  - The JUFO level is new (only 2026 so far).

### 2. AINA 2027: 41st International Conference on Advanced Information Networking and Applications

- **CFP:** https://voyager.ce.fit.ac.jp/conf/aina/2027/; submission rules at
  https://voyager.ce.fit.ac.jp/conf/aina/2027/Papersummit.
- **JUFO:**
  - Series 50433, "International Conference on Advanced Information Networking and Applications"
    (AINA). Type: journal/series. Level 1 in 2023–2026; 2027 not yet published.
  - Proceedings channel: the submission page names Springer's *Lecture Notes in Data Engineering
    and Communications Technologies* (LNDECT), Jufo_ID 88115, book series, level 1 in 2023–2026.
  - The home page says only "Lecture Notes series". Earlier AINA editions appeared in *Lecture
    Notes in Networks and Systems* (87580, level 1), so both possible series are level 1.
  - Note: the separate AINA workshops channel (WAINA, 73652) is **level 0**. Submit to the main
    conference, not a workshop.
- **Dates:**
  - Paper: **25 Dec 2026 (hard deadline)**.
  - Notification: 10 Jan 2027. Author registration and final manuscript: 25 Jan 2027.
  - Conference: 24–26 Mar 2027, Polytechnic University of Tirana, Albania.
- **Format:**
  - Springer Lecture Notes style, at most **12 pages including figures, tables and references**;
    up to 2 extra pages for a fee.
  - Submission through EDAS.
- **Not stated on the official pages:**
  - review model;
  - preprint policy;
  - AI policy;
  - acceptance rate.

  The Springer book policies would apply.
- **Scope fit:**
  - Quoted topics: "Network Control and Management"; "Network Performance, Analysis and Evaluation"; "Grid, Cluster and Internet Computing"; "Autonomic Computing and Communication".
  - Cloud capacity management falls under these topics, but the scope is broad networking.
- **Risks:**
  - The scope is broad, so the audience is less specialised in forecasting or capacity planning.
  - Moving from SCITEPRESS to LNCS-style 12 pages *including references* means cutting about
    a quarter of the text, likely dropping 1–2 figures.
  - There are only 12 days to the deadline, over the holidays.
  - Registration is due 15 days after notification.

### 3. ICPE 2027 Emerging Research track (ACM/SPEC International Conference on Performance Engineering)

- **CFP:**
  - https://icpe2027.spec.org/call-for-contributions/
  - track: https://icpe2027.spec.org/tracks-and-submissions/emerging-research-track/
  - dates: https://icpe2027.spec.org/important-dates/
- **JUFO:**
  - The ICPE series is not listed (portal searches for "Performance Engineering" return no ICPE
    entry).
  - Emerging-track papers appear in the ICPE companion proceedings, published by ACM (publisher
    5098, level 1 in 2023–2026). 2027 not yet published.
- **Dates:**
  - Paper: **1 Feb 2027**. Notification: 5 Mar 2027. Camera-ready: 12 Mar 2027.
  - Conference: 24–28 May 2027, Gothenburg, Sweden. Fully in person.
  - The research track closed on 23 Nov 2026.
- **Format:**
  - ACM two-column, at most **6 pages**; references and anonymised appendices do not count.
  - The title must include "(Work In Progress Paper)" or "(Position Paper)".
- **Review:** **double-anonymised**.
- **AI policy:** AI tools may not be authors; follow the ACM authorship policy on disclosing AI
  use.
- **Open access:** an article processing charge of USD 500 / 750 applies unless the institution
  is in ACM Open.
- **Preprint policy and acceptance rate:** not found on the pages read.
- **Scope fit:**
  - Quoted topics: "workload characterization, workload forecasting, and workload generation"; "virtualization and consolidation, resource scheduling, capacity management, and admission control"; "measuring and evaluating algorithmic attributes such as … decision quality". This is the closest topical match found.
- **Risks:**
  - The track is meant for work in progress or position papers; a finished pre-registered study
    must be reframed as work in progress.
  - Companion proceedings carry less weight than the main track.
  - The deadline is 1 February, just outside the December–January window.

### 4. HotCloudPerf 2027 (10th Workshop on Hot Topics in Cloud Computing Performance, at ICPE)

- **CFP:** https://hotcloudperf.spec.org/2027
- **JUFO:** workshop not listed; ICPE companion published by ACM (5098, level 1). 2027 not yet
  published.
- **Dates:**
  - Abstract: 25 Jan 2027 (the CFP calls it informative and welcomes new submissions after it).
  - Paper: **1 Feb 2027**. Notification: 5 Mar 2027.
  - Workshop: 24 or 25 May 2027, Gothenburg.
- **Format:** ACM format; full paper **5 pages plus 1 page** for references and appendices; short
  paper 3 + 1.
- **Review:** **single-anonymous**, so the anonymised CLOSER build is not needed.
- **AI policy, preprint policy and acceptance rate:** not stated on the CFP.
- **Scope fit:**
  - Quoted topic: "Operational techniques for self-organization, resource management, and scheduling in cloud environments".
  - Cloud capacity planning is in scope.
- **Risks:** 5 pages forces a heavy cut; it is a workshop paper; the deadline is in February.

### 5. SCALE Cloud 2027 (CCGrid 2027 workshop)

- **Source:** https://hpcclab.org/ccgrid-2027-workshops-and-tutorials/
- **JUFO:** not listed → IEEE (5475, level 1), assuming the workshop proceedings appear in IEEE
  Xplore as CCGrid workshops did in 2026 (the Predictscale paper cited in our paper has a DOI under
  `ccgridw…2026`).
- **Dates:** paper 15 Feb 2027; notification 8 Mar 2027; workshop 24 May 2027, Dallas–Fort Worth.
- **Scope fit:** its description names "workload forecasting, predictive autoscaling" and
  "intelligent resource management", a very close match.
- **Not given on the listing:** page limit and review model. A separate workshop website is
  linked, but I did not open it.
- **Risks:** February deadline; USA; it is a workshop.

### 6. IEEE ICDCS 2027 (International Conference on Distributed Computing Systems)

- **JUFO:** series 58061, **level 2** in 2023–2026.
- **Dates:** a third-party aggregator gives a paper deadline of 6 Jan 2027 and a conference in
  Melbourne from 5 Jul 2027 (https://www.myhuiban.com/conference/193). **Estimate, not
  confirmed:** the official CFP was not found.
- **Scope fit:** distributed systems resource management. The paper's systems contribution is
  modest for this venue.
- **Risks:** July and Australia fail 1d and 1e; it is highly selective; the dates are not
  confirmed.

## Top 3 recommendations

1. **IEEE ICFEC 2027: the best timing and quality fit.**
   - **Why:** JUFO level 1 (series 94224); "capacity planning" is a listed topic; the deadline is
     20 Dec 2026; the conference is in May; double-blind review, which suits a pre-registered
     study.
   - **What the manuscript needs:**
     - Start from the **IEEE version** (`paper/`), which is already IEEEtran and anonymised at
       6 pages.
     - The 10-page limit including references leaves room to add the CLOSER material (Table 1,
       the MASE and DM definitions, Figs 4–6).
     - Move the AI disclosure into the acknowledgements of the submitted paper, as ICFEC requires,
       without names or funding.
     - Add one sentence framing the cloud–edge continuum.
     - Remove the repository name and point to an anonymised link (the existing mirror is
       suitable).
   - **Risks:** 7 days left; the edge fit is indirect; travel to the USA; ICFEC's JUFO level 1
     exists only from 2026.
2. **AINA 2027: the only candidate meeting all five criteria.**
   - **Why:** JUFO level 1 for both the series (50433) and LNDECT (88115); Europe (Tirana); March;
     deadline 25 Dec.
   - **What the manuscript needs:**
     - Convert to Springer LNCS style, at most 12 pages including references: cut about 25 %
       of the text and keep Figs 1–3 and 6 plus Table 2.
     - Anonymisation is not required unless the review is double-blind; the official pages don't
       say, so ask the organisers or follow EDAS.
     - Use the IEEE-style AI disclosure in the acknowledgements, or follow Springer's policy on AI
       use.
   - **Risks:** broad networking audience; the holiday deadline; the venue is less selective, so it
     is a solid JUFO-1 publication with less visibility. The AINA *workshops* channel is level 0.
3. **ICPE 2027 Emerging Research track (or HotCloudPerf 2027): the best topical fit, in
   Europe.**
   - **Why:** ICPE explicitly lists workload forecasting, capacity management and decision quality.
     It is in Gothenburg in May, published by ACM (level 1 by publisher).
   - **What the manuscript needs:**
     - ACM two-column format at most 6 pages, references excluded, double-anonymised, with
       "(Work In Progress Paper)" in the title.
     - For HotCloudPerf instead: 5 + 1 pages, single-anonymous.
   - **Risks:**
     - The companion proceedings and the work-in-progress label undersell a finished study.
     - The 1 February deadline is just outside the window.
     - A short version here could limit a later full-length submission elsewhere. Check the
       target venue's rules on prior publication.

## Venues checked and excluded

| Venue | Reason | JUFO checked | Source |
|---|---|---|---|
| CLOSER 2027 (SCITEPRESS) | **JUFO**: SCITEPRESS publisher 8695 is level 0; no CLOSER series entry | API and portal | Brief; JUFO |
| IEEE/ACM CCGrid 2027 (main) | **Timing**: paper deadline 8 Dec 2026 (already extended) has passed | Not listed → IEEE level 1 | https://hpcclab.org/ccgrid27/, https://easychair.org/cfp/ccgrid27 |
| ICPE 2027 research and industry tracks | **Timing**: paper deadline 23 Nov 2026 (extended) has passed | Not listed → ACM level 1 | https://icpe2027.spec.org/important-dates/ |
| IEEE/IFIP NOMS 2027 (now merged with IM) | **Timing**: deadline 9 Nov 2026 passed (Montreal, 10–14 May 2027) | NOMS series 73692, level 1 | https://www.comsoc.org/conferences-events/ieeeifip-network-operations-and-management-symposium-2027 |
| IFIP/IEEE IM 2027 | Merged into NOMS 2027 (above) | No separate series found | As above |
| ICIN 2027 | **Timing**: paper deadline 23 Nov 2026 (firm) passed (Pisa, 15–18 Mar 2027) | Series 72224, level 1 | https://www.icin-conference.org/index.php/call-for-papers/ |
| IEEE INFOCOM 2027 (main) | **Timing**: deadline 31 Jul 2026 passed; Honolulu, May. Workshops (series 92154, level 1) had no published CFPs | Series 57383, level 2 | https://www.comsoc.org/conferences-events/ieee-international-conference-computer-communications-2027 |
| IEEE NetSoft 2027 | **Timing**: CFP not published. Seoul; 2026 edition was 29 Jun–3 Jul with a Feb 2026 extended deadline (estimate, not confirmed); fails 1d and 1e | Not listed → IEEE level 1 | https://www.comsoc.org/conferences-events/ieee-international-conference-network-softwarization-2027 |
| IFIP Networking 2027 | **Timing**: CFP not published; 2026 deadline 28 Feb 2026, conference 24–27 May 2026 in Lugano (estimate, not confirmed); fails 1c | Not listed → IEEE level 1 if published in Xplore | https://networking.ifip.org/2026/index.php/calls/call-for-papers.html |
| EuroMLSys 2027 (at EuroSys, Rabat, April 2027 per aggregators) | **Timing**: CFP not published; 2026 deadline 15→24 Feb 2026 (estimate, not confirmed); single-blind, 6 pages; fails 1c | Not listed → ACM level 1; EuroSys series 55894, level 1 | https://euromlsys.eu |
| ACM e-Energy 2027 | **Timing and scope**: CFP not published; 2026 deadline 22 Jan 2026, conference June (estimate); energy-systems focus | Not listed → ACM level 1 | https://www.myhuiban.com/conference/1637 (aggregator) |
| Euro-Par 2027 | **Timing**: CFP not published; 2026 deadline March, conference August (estimate) | No series; LNCS 62555, level 1 | https://2026.euro-par.org/calls/papers |
| ESOCC 2027 | **Timing**: CFP not published; 2026 deadline 3 Apr, conference 7–8 Sep 2026 (estimate) | No series; LNCS 62555, level 1 | https://conf.researchr.org/home/esocc-2026 |
| CCGrid 2027 workshops QUICK (21 Jan), ContinuumRI, OrbitCompute | **Scope**: urgent analytics, research infrastructures, orbital computing | IEEE level 1 | https://hpcclab.org/ccgrid-2027-workshops-and-tutorials/ |
| IWQoS 2027 | **Timing**: CFP not published; 2026 deadline 16 Feb (extended), conference June (estimate) | Not listed → IEEE/ACM level 1 | https://www.myhuiban.com/conference/302 (aggregator) |
| IEEE CLOUD 2027 | **Timing**: July (SERVICES congress); deadline not in window based on the 2026 pattern (not checked further) | Series 57412, level 1 | https://services.conferences.computer.org/2026/cloud/cloud-call-for-papers/ |
| IEEE EDGE 2027 | **Timing**: July, same congress (not checked further) | Series 91835, level 1 | As above |
| IEEE IC2E | **Timing**: usually September–October (not checked further) | Not listed → IEEE level 1 | — |
| ACM SAC 2027 | **Timing**: SAC deadlines are usually in September–October (not checked further) | Not listed → ACM level 1 | — |
| IEEE WCNC 2027 | **Timing and scope**: deadline Sept 2026 (aggregator); wireless focus; Panama | Series 57592, level 1 | https://www.myhuiban.com/conference/316 |
| PDP 2027 (Euromicro) | **Timing**: deadline 26 Oct 2026 | The Euromicro PDP workshop proceedings channel 87596 is level 0 | https://www.sigarch.org/call-contributions/pdp-2027/ |
| ITISE 2027 | **Timing**: usually July with spring deadlines; proceedings in MDPI *Engineering Proceedings* (91858, **level 0**) or Springer *Contributions to Statistics* (84299, level 1) | As stated | Not checked further |
| IEEE CNSM | **Timing**: October conference | Series 87584, level 1 | — |
| IEEE ICC 2027 | **Timing**: October deadline, June conference; the ICC *workshops* channel 90584 is **level 0** | Series 57414, level 1 | — |

**Not reached or blocked:** no site asked for a CAPTCHA or blocked access.

**Limitation:** some entries say "not checked further". They were excluded on the usual
timing pattern alone, without opening their 2027 CFP.

## Sources

- **JUFO**
  - API: https://jufo-rest.csc.fi/v1.1/etsi.php and https://jufo-rest.csc.fi/v1.1/kanava/<id>.
    IDs used: 94224, 50433, 88115, 87580, 73652, 58061, 73692, 72224, 57383, 92154, 55894, 57412,
    91835, 57414, 90584, 57592, 87584, 62555, 87596, 91858, 84299, 5475, 5474, 5098, 5952, 8695.
  - Portal: https://jfp.csc.fi/jufoportal (searches "Performance Engineering", "Integrated Network
    Management", "Network Softwarization", "IFIP Networking", "Cluster, Cloud and Internet
    Computing", "Internet Computing Workshops", "fog and edge computing", "Applied Computing",
    "Euro-Par").
- **ICFEC 2027:** https://fcrlab.unime.it/icfec2027/
- **CCGrid 2027:**
  - https://hpcclab.org/ccgrid27/
  - https://easychair.org/cfp/ccgrid27
  - https://hpcclab.org/ccgrid-2027-workshops-and-tutorials/
- **AINA 2027:**
  - https://voyager.ce.fit.ac.jp/conf/aina/2027/
  - https://voyager.ce.fit.ac.jp/conf/aina/2027/Papersummit
- **ICPE 2027:**
  - https://icpe2027.spec.org/call-for-contributions/
  - https://icpe2027.spec.org/important-dates/
  - https://icpe2027.spec.org/tracks-and-submissions/emerging-research-track/
  - https://icpe2027.spec.org/workshops/
- **HotCloudPerf 2027:** https://hotcloudperf.spec.org/2027
- **NOMS 2027:** https://www.comsoc.org/conferences-events/ieeeifip-network-operations-and-management-symposium-2027
- **INFOCOM 2027:** https://www.comsoc.org/conferences-events/ieee-international-conference-computer-communications-2027
- **ICIN 2027:**
  - https://www.icin-conference.org/
  - https://www.icin-conference.org/index.php/call-for-papers/
- **EuroMLSys:** https://euromlsys.eu
- **Discovery only** (aggregators and mailing lists, not used for confirmed facts):
  - https://www.myhuiban.com/conference/193
  - https://www.myhuiban.com/conference/302
  - https://www.myhuiban.com/conference/316
  - https://www.myhuiban.com/conference/1637
  - https://networking.ifip.org/2026/index.php/calls/call-for-papers.html
  - https://2026.euro-par.org/calls/papers
  - https://conf.researchr.org/home/esocc-2026
  - https://www.sigarch.org/call-contributions/pdp-2027/
