# Teramina Platform Assessment

**Core judgment.** Teramina has the foundations of a shrimp-farm operating intelligence business. Its strongest opportunity is to help a farm repeatedly turn observations into decisions, carry out those decisions, check what happened, and retain useful knowledge across crops. The next business milestone is to demonstrate that a narrowly defined customer pays for that process and continues using it at a sustainable delivery cost.

The repository contains much of the software needed to test this proposition: farm records, ingestion, operational analysis, experimental feeding and harvest scenarios, an assistant with memory, action follow-ups, commercial content, advisory cases, reports, and manual billing. The inspected evidence does not establish paying-customer traction, renewal, reliable live operation, calibrated biological predictions, or improved crop profitability. Those distinctions determine the recommendations throughout this assessment.[^R1][^R2][^R3]

**Scope and evidence.** This assessment considers the local repository as available on September 10, 2026, supplemented by public industry and competitor sources. It assumes Indonesian commercial shrimp farms are the initial market and takes a founder/operator perspective. Repository findings describe implementation; public product pages describe suppliers' advertised capabilities; business recommendations are analytical judgments. No production database, customer interviews, contracts, financial ledger, authenticated live journey, or field dataset was inspected. The focused local verification passed 64 tests across five files; mocked dependencies limit what those tests prove. Earlier test totals and staging observations are historical records, not newly verified operating results.[^R1][^R4]

**The fundamental problem**

A shrimp farmer commits money before knowing how much saleable shrimp the crop will produce. Feed, seed, energy, labor, and other operating inputs accumulate while growth, survival, water conditions, and sale prices remain uncertain. Information has economic value when it changes a feasible decision early enough to matter. A farmer also needs to know when available observations are insufficient to justify a change.

A useful simplified economic relationship is:

`Crop operating contribution = realized harvest revenue − attributable crop operating costs`

Across partial and final harvests, realized revenue is the sum of kilograms sold multiplied by the corresponding realized price. At a decision point, the farmer must compare future alternatives using incremental revenue, incremental costs, downside exposure, and constraints. Costs already incurred matter for total crop performance and cash pressure, but cannot by themselves justify continuing a deteriorating crop. Financing, overhead, capital replacement, and taxes need separate treatment before calling an operating contribution full business profit.

Feed is a particularly relevant entry point because it is a recurring management decision and a major operating expense. FAO's shrimp-culture guidance identifies feed utilization as economically important; its older technical guidance is used here for that underlying principle, not for current prices or dosing recommendations.[^W1]

The fundamental difficulty is partial observation. A farmer samples shrimp weight and records water measurements, but does not continuously observe every animal, the true population, or every developing disturbance. Teramina therefore needs to preserve the difference between a measurement, an estimate, a scenario assumption, and a verified outcome. Adding a more sophisticated model cannot compensate for confusing these categories.

Teramina's product framework already expresses this through state, trajectory, control margin, uncertainty, and feedback. The most useful translation into everyday language is: **what needs attention, what supports that conclusion, what should the responsible person do, and when will the farm check again?**[^R2]

**The product as a connected operating process**

The core loop is:

`Record → establish current conditions → review options → confirm an action → recheck → record the outcome → improve the next decision`

| Layer | Existing foundation | Economic purpose | Evidence still needed |
|---|---|---|---|
| Farm record | Farm, pond, cycle, observations, feed, harvest, and costs | Reduce fragmentation and establish a shared crop history | Completeness and reconciliation against real records |
| Data intake | Google Sheets connection, preview, validation, row identity, updates, deletion markers, feedback | Fit existing recording practices and reduce repeated entry | Reliable operation through real edits, permission changes, and failed syncs |
| Current conditions | Dated shared cycle state, trends, data-quality flags, Today view | Direct attention and identify missing measurements | Agreement between displayed conditions and farm reality |
| Decision support | Feeding scenarios, forecasting, harvest simulation, economic reports | Compare operational and economic choices | Domain review, unseen-cycle performance, and field benefit |
| Execution and learning | Confirmed actions, follow-ups, outcome records, timeline, memory | Reduce forgotten work and preserve operational knowledge | Routine use, useful follow-up, and accurate outcome interpretation |
| Commercial delivery | Content access, advisory cases, reviewed reports, retainers, invoices | Package expertise into a service that can be sold repeatedly | Payment, renewal, support cost, and repeatability |

These layers are represented in registered APIs and frontend routes. Today is the default dashboard destination, which is consistent with an operational product centered on the next action. The Sheets service provides the ingestion mechanisms described above; its manual QA checklist defines the remaining real-service checks.[^R5][^R23]

The most important unit of value is a **useful decision with evidence and a follow-up**, associated with an actual pond and crop. A chart, assistant answer, or downloaded report becomes valuable when it supports that unit. This suggests a practical product test: take one real farm from a data update to a reviewed action and a recorded response without requiring the founder to repair the process behind the scenes.

**What the architecture supports**

The main structure is a React/Vite application communicating with a Django Ninja backend. MongoEngine models persist farm and commercial records in MongoDB. Celery/Redis support scheduled and background work. Firebase participates in authentication; Google Sheets and storage support ingestion and delivery; model providers support assistant functions. The frontend uses TanStack Query for server state and Zustand for client state.[^R5][^R6]

The basic domain hierarchy is straightforward: a user owns farms; farms contain ponds; ponds contain crop cycles; observations, feeding, harvests, costs, and recommendations refer to those cycles. Ownership checks traverse that hierarchy. It gives the platform a clear organizing unit, but also exposes an important commercial limitation: the inspected core authorization path is based on a single farm owner's user ID. It does not establish a farm-team membership model with separate owner, manager, technician, and advisor permissions.[^R7]

The shared cycle-state service is a useful architectural improvement. It separates missing values from zero, rejects conflicting dates, identifies stale data, retains source references, and computes limited trends. Its current shared metric set covers average body weight, population, biomass, dissolved oxygen, ammonia, temperature, and feed. Broader water-quality modules exist, but this particular shared state object is not yet the complete pond-state model described in the product vision. Its day-based freshness rules are explicitly provisional.[^R8]

Cycle observations and results are stored in list fields, while follow-ups, memories, advisory records, and invoices have dedicated documents. This is adequate to investigate product demand. At higher usage, edits, correction history, cross-farm queries, concurrency, and regeneration of derived results deserve measurement. The strategic priority is consistent meaning and traceable changes across these records. A database migration should follow a demonstrated operational requirement; the existing architecture decision sensibly defers a broad platform replacement.[^R6][^R8]

The application includes a service worker that caches assets. The inspected configuration does not implement a complete offline write queue with retry and conflict resolution for farm records. Consequently, installing or reopening the app with cached files should not be described as full offline farm operation. This distinction matters before choosing customers who must record data at ponds with unreliable connectivity.[^R9]

**Decision science and AI maturity**

The feeding service requires usable average body weight, population, dissolved oxygen, and ammonia inputs, or explicitly provided scenario assumptions. It labels results experimental, retains input snapshots and fingerprints, and presents ML output as a separate comparison. Its environmental adjustments remain uncalibrated heuristics. This is useful experimental decision-support infrastructure, with an explicit boundary around what the numbers mean.[^R10]

A central scientific distinction is that predicting historical feeding behavior is different from identifying a better feeding decision. Historical behavior can include both good practice and mistakes. A model that reproduces it accurately has not demonstrated improved growth, survival, or contribution margin. The code and latest validation record acknowledge that distinction.[^R1][^R10]

The inspected harvest optimizer searches a restricted management space, including a fixed 25% partial-harvest fraction and seven-day decision spacing. The active growth path in that file uses an ADG-based implementation; Kalman-related growth calls there are commented out. Describing the production decision logic simply as a sophisticated Kalman optimizer would therefore obscure the actual implementation. A numerical maximum among these modeled candidates remains conditional on the inputs, biological assumptions, prices, costs, and allowed actions.[^R11]

The scientific-validation scaffolding includes completed-cycle exports and retrospective growth, survival, and biomass baselines. The repository's remaining gates include actual farm-level evaluation, calibrated uncertainty, domain-approved thresholds, shadow operation, and prospective decision validation. Software tests establish selected calculation and workflow properties; they cannot establish agronomic safety or profitability.[^R3][^R12]

Mnemon's recommendation-card validator checks structured fields and requires cited numerical evidence to match fresh tool results. That is a useful provenance check. It does not establish that the proposed action is agronomically correct, and general-response handling remains a separate path. Treat it as one control in an expert-reviewed decision process rather than a universal guarantee about assistant output.[^R13]

Action/outcome records are particularly valuable. They can preserve the source snapshot, chosen action, reason, tradeoff, next check, and reported response. The implementation keeps unknown outcomes unresolved and labels farmer-reported outcome memories as unverified causation. That distinction should survive in benchmarks and training datasets: improvement after an action does not establish that the action caused it.[^R14]

**The business from above**

Teramina sits between farm operations and the economic decisions of owners and their advisors. Its immediate opportunity is a business-to-business service with software supporting repeatable delivery. A broader ecosystem could develop once trusted records, recurring use, and repeatable commercial demand exist.

| Participant | Main job or concern | Plausible relationship to Teramina | Initial priority |
|---|---|---|---|
| Farm owner or operating company | Control costs, protect crop value, compare performance | Economic buyer | Primary |
| Farm manager or technician | Make daily work clearer and avoid repeated reporting | Daily user and adoption gatekeeper | Primary |
| Aquaculture advisor | Understand evidence, prioritize cases, follow up consistently | Service provider and distribution partner | Primary supporting role |
| Hatchery operator | Track production and quality across a different biological workflow | Adjacent advisory customer | Selective |
| Investor or project entrant | Evaluate technical assumptions and operating evidence | Buyer of scoped due diligence | Selective |
| Input supplier, laboratory, processor, or buyer | Serve farms and coordinate upstream/downstream activity | Potential referral or integration partner | Later, where a specific workflow justifies it |
| Lender or insurer | Assess risk using trustworthy operating records | Potential future institutional customer | After evidence and commercial requirements are established |

The commercial module already reflects several of these segments. It includes service packages, cases, reports, expert reviews, retainer cadence, manual invoices, and consent records. It also contains hatchery profiles and operational records and investor assessment objects. Some older plan exclusions therefore no longer describe all of the code. Their existence establishes breadth of implementation, not demonstrated adoption in each market.[^R15]

The first commercial focus should be a reachable group of commercial grow-out operators who already collect usable records, have a named manager, and feel the cost of weak coordination or late decisions. Begin in a geographical area the team can support economically. A proposed first cohort is five to ten farms; that is an operational learning cohort, not a statistically sufficient efficacy trial.

Avoid treating “all shrimp farmers” as one buyer segment. A small owner-operator, a multi-site company, and an investor preparing a new project have different workflows, budgets, and reasons to purchase. Serving them through one generic promise makes acquisition, onboarding, and evaluation harder.

**Market context and competitive reality**

Indonesia's KKP reported approximately US$1.87 billion in shrimp exports in 2025, representing 29.8% of the country's fishery export value. This supports the economic significance of the sector. It does not measure farm-software spending or Teramina's addressable revenue.[^W2]

Market sizing should start with a reachable customer list:

`Potential annual revenue = reachable qualified farm accounts × paid conversion × annual revenue per account`

For a larger market estimate, add credible counts of eligible operators and their demonstrated budgets. Do not calculate a software market by applying an arbitrary percentage to shrimp export value. Farm count, system type, geography, customer access, willingness to pay, and service capacity remain unresolved inputs.

Competition already covers much of the broad feature story. JALA advertises free farm recording, offline mobile input, team access, estimates, and paid management features. Its published plan guide distinguishes account-based Plus access from per-pond Pro Cycle access. These are supplier descriptions, not independently verified outcome claims.[^W3][^W4]

AquaExchange advertises an integrated offering spanning farm monitoring, feeding/aeration automation, financing, insurance, and market connections. Its positioning illustrates the breadth of ecosystem competition; this assessment does not validate its performance claims or the local availability of each service.[^W5]

The practical alternative to Teramina may also be a farm's existing spreadsheet, messaging group, notebook, and trusted advisor. This is a customer-discovery hypothesis to test directly. A solution can compete successfully with software and still lose to an established habit that requires no onboarding.

Teramina's candidate distinction is **farm-specific evidence, expert interpretation, and accountable follow-up connected to economics**. That is a hypothesis about where it could excel. The competitor review does not establish that this territory is unoccupied. The product must demonstrate faster or better decisions, less reporting burden, or more useful continuity than the alternatives customers already use.

**A focused commercial offer**

The most credible starting offer is a scoped farm diagnostic followed by a crop decision-support service. Its deliverable is a working management routine: reliable inputs, a prioritized review, confirmed actions, scheduled rechecks, and an economic review. Software makes that routine visible and repeatable.

| Offer | Deliverable | Charging approach to test | Condition for expansion |
|---|---|---|---|
| Farm diagnostic | Evidence review, data gaps, prioritized issues, agreed monitoring plan | Fixed project fee | Clients act on findings and request continued support |
| Crop support | Routine operational review, follow-up, and crop reporting | Farm/crop package or recurring fee with a defined service scope | Renewal and acceptable support cost |
| Expert escalation | Specialized review of a difficult case | Separate case fee or clearly limited retainer inclusion | Predictable delivery effort and reviewer availability |
| Knowledge products | Reusable SOPs, templates, and practical guides | Selected free resources and paid specialist material | Repeat demand without excessive editorial effort |

Actual prices should be tested with qualified customers. Existing IDR price fields and invoice records make manual commercial experiments possible. The billing implementation supports manual transfer submission and administrator verification; a subscription invoice type does not establish automatic recurring payment collection or a complete software entitlement engine.[^R16]

Avoid making every employee seat a separate charge during the first adoption experiments. The owner receives economic value, while managers and technicians supply the recurring work that makes it possible. Consider a base farm fee with an active-pond band and a clearly defined amount of advisory time. Compare that with a crop package using real customer preferences and delivery costs. These are proposed pricing structures, not established market prices.

Measure the cost of serving each account as carefully as revenue:

`Account contribution = collected fees − advisor delivery cost − onboarding/support cost − variable platform cost`

Include founder time at an explicit internal cost. Separate one-time onboarding from recurring support. A retainer can look attractive until unlimited questions, data repair, and custom reporting consume its entire margin. Track software and expert-service economics separately even when the customer buys one bundle.

A hypothetical value illustration shows the logic without implying a forecast: if crop revenue were IDR500 million, operating costs IDR450 million, and feed IDR200 million, operating contribution would be IDR50 million. Reducing feed cost by 5%, with revenue and every other cost unchanged, would add IDR10 million and increase contribution to IDR60 million. A fee below that gain could be economically attractive. However, these inputs are invented for illustration; feed reductions can change crop outcomes, and no such Teramina benefit has been established.

**Distribution and adoption**

The initial sales motion should let prospective buyers experience an assessment of their own crop. A demo explains the application; a review of real records reveals whether the service solves a problem worth paying for. The existing demo experience and real-data activation checks are helpful foundations, but a dashboard becoming populated is earlier than a customer receiving operating value.[^R17]

Use a narrow sequence: introduction through an existing relationship or qualified technical content; scoped diagnostic; agreement on the next management decision; short supervised use; payment and renewal conversation. Record the reason at every drop-off. A customer who cannot supply data has a different problem from one who receives a useful report but will not pay.

Trusted advisors, farm clusters, and laboratories are plausible initial channels because they can connect specific problems to technical support. Test access and incentives before assuming a partnership creates distribution. If a supplier sponsors an engagement, make commercial relationships visible and preserve the farmer's control over confidential records. Recommendations must remain credible to the person bearing the crop risk.

Daily adoption must pay back the technician's effort. Record once where possible; reuse that record in the owner's report, the advisor's review, and the follow-up. Measure minutes spent maintaining Teramina and the work it replaces. If the application creates a second reporting obligation, high owner interest may still produce weak daily use.

**What could become a durable advantage**

The most valuable data asset would be a sequence containing crop context, trustworthy observations, a decision and its rationale, the action actually taken, the follow-up, and the resulting operational and economic evidence. Generic chat history or a large collection of unverified numbers is much less useful.

There are three distinct advantages to build. First, useful farm history can make the product more valuable to that farm across crops. Second, standardized advisory delivery can improve quality and reduce delivery cost. Third, enough comparable, consented, well-measured crop histories could improve benchmarks and model evaluation. The third effect is conditional; more customers do not automatically improve predictions for every other customer.

The benchmark service already includes opt-in/out behavior and suppresses cohorts below five distinct farms. This is a useful protection, but five farms is not a scientific threshold for robust prediction and does not eliminate every re-identification concern. Cohort comparability, regional context, production system, measurement consistency, and consent remain essential.[^R18]

A broader platform becomes plausible when another participant can repeatedly deliver value through these trusted workflows—for example, an advisor reviewing farm evidence or a laboratory returning a result linked to the relevant crop. Marketplace features should follow demonstrated repeated exchanges. An advisory business with software can be commercially successful before that happens; it should not rely on assumed network effects to justify its economics.

**The gaps with the largest business consequences**

| Priority | Finding | Why it matters | Concrete next proof |
|---|---|---|---|
| 1 | Field value and willingness to pay are not established by the inspected material | Product breadth can conceal weak demand | Paid use of a defined offer and a subsequent renewal decision |
| 2 | Latest validation documentation still lists live integration and operating gates | Broken intake, reports, or follow-ups can undermine the entire service | Authenticated farm journey, real Sheets change, delivered report, payment/access check, and recovery drill |
| 3 | Core farm ownership centers on an individual user | Real farms distribute work across people | Observe a team's workflow and validate the minimum required member roles |
| 4 | Full offline recording is not established | Missing field records weaken every downstream decision | Test at actual farm connectivity and quantify missed/duplicated work |
| 5 | Numerical decision support is explicitly experimental | Accuracy or persuasive explanations may be mistaken for demonstrated benefit | Domain-reviewed shadow decisions, complete-cycle holdout evaluation, and calibrated uncertainty |
| 6 | Active-cycle P&L combines realized revenue with projected remaining value | Owners may confuse projected performance with realized earnings | Reconcile a completed crop and verify labels and cost completeness with the buyer |
| 7 | Multiple commercial audiences are represented | Each audience adds sales and delivery complexity | Show repeat demand in one segment before widening the offer |
| 8 | Existing activation and workflow counts do not establish retention or economic impact | Easy-to-count activity can obscure customer value | Account-level paid cohorts, closed-loop usefulness, delivery cost, and crop-to-crop renewal |

The P&L observation is specific: the service exposes realized and projected components separately, but includes both in active-cycle total revenue and derived profit. It also treats missing cost columns as zero in component calculations. This can support a forecast report, provided the interface communicates its basis and incompleteness. It does not establish reconciled cash earnings or full accounting profit.[^R19]

The latest implementation record, dated September 8, explicitly leaves real Firebase, Sheets, storage/payment, recovery, and prospective-farm checks open. A July staging record describes earlier credential and scheduler issues, but those historical observations should not be presented as current outages without live verification.[^R1][^R20]

Reliability requirements should match the promise. The documented beta API availability target is 99.5%, and the recovery-point objective is up to 24 hours. Those are objectives, not achieved performance. A routine management service and an emergency pond-protection service have materially different delivery needs; any emergency promise would need appropriate monitoring and fallback evidence.[^R21]

**A measurable plan for the next 90 days**

The purpose of 90 days is to validate an operating and commercial process. It may not cover a complete crop, and cannot substitute for a sufficiently designed prospective outcome evaluation.

| Period | Work | Decision gate |
|---|---|---|
| Days 1–15 | Select one customer profile and support area; recruit five to ten reachable farms; map owner and technician jobs; collect baseline recording and reporting effort; define a paid diagnostic offer | A named buyer, a recurring problem, accessible evidence, and an agreed service scope exist |
| Days 16–30 | Complete live integration and delivery checks; reconcile historical records for initial farms; deliver diagnostics; invoice and verify payment through the existing workflow | The team can deliver a useful paid result with recorded delivery effort |
| Days 31–60 | Establish the daily review/action/recheck routine; run numerical suggestions in supervised shadow mode; conduct weekly economic reviews; record disagreement and missing data | Farms use the routine repeatedly and identify useful decisions or saved effort |
| Days 61–90 | Review continued-payment decisions, unresolved loops, support burden, and data quality; standardize repeated deliverables; address the most common adoption barrier | Renew or expand only where customer value and delivery economics justify it |

Pre-agree commercial experiment criteria, such as how many diagnostic clients must choose continued paid support. Report numerator and denominator rather than treating a percentage from a tiny cohort as a reliable market estimate. Do not keep extending free pilots without a clear reason and a defined commercial decision.

Run scientific validation on a separate evidence track. Use whole held-out farms or crop cycles as appropriate, measure predictions at predefined horizons, and preserve the operator's intended decision before showing a model suggestion. Record other interventions, weather, seed and production context where feasible. A qualified domain owner should approve the evaluation criteria before the team inspects outcomes. Causal claims about crop benefit require an appropriate prospective design and potentially more time and farms than the commercial cohort.[^R3][^R12]

**The success scorecard**

| Measure | Operational definition | Interpretation |
|---|---|---|
| Time to first useful result | Time from receiving usable farm records to an owner/manager-confirmed useful review | Onboarding effectiveness |
| Recording burden | Staff minutes spent on the workflow, with the previous process measured separately | Whether adoption is sustainable |
| Data completeness and timeliness | Required observations recorded within an agreed farm protocol; demo records excluded | Whether decision support has usable inputs |
| Follow-up completion | Rechecks due in a period that receive an observation and a meaningful outcome record | Whether the process closes the loop |
| Decision usefulness | Reviewed decisions rated useful by the operator, with reasons and disagreements retained | Whether engagement represents value |
| Paid conversion | Eligible delivered diagnostics that convert to continued paid support | Early demand |
| Crop-to-crop renewal | Eligible customer farms beginning another crop that renew | Recurring value, adjusted for farming cycles |
| Account contribution | Collected revenue less explicit variable service and delivery cost | Whether growth can be sustainable |
| Crop operating performance | Reconciled realized revenue and attributable costs, compared using a documented evaluation design | Economic outcome; causal attribution requires further evidence |

The existing operational-evidence command counts loops, overdue work, advisory turnaround, and invoice statuses. Those are helpful starting signals, but its invoice-paid fraction is not a subscription renewal measure, and its closed-loop count is not evidence of crop improvement. For business reporting, separate demonstrations, test records, free work, cancellations, and paid customer cohorts.[^R22]

Use **paying farms that repeatedly complete useful operating reviews and renew** as the early management focus. Pair it with service contribution and data quality. Economic improvement remains the longer-term outcome to demonstrate; sign-ups, chatbot activity, and the number of generated reports should not become substitutes for it.

**Decisions to preserve and decisions to defer**

Preserve the current stack, the explicit experimental labels, provenance records, farmer judgment, and the connection between advisory work and farm evidence. Concentrate product work on obstacles observed in the paid operating workflow. Team permissions, offline capture, or richer shared state may become urgent, but their order should come from the selected customers and their actual failures.

Defer a broad database rewrite, generalized autonomous intervention, a public marketplace, balance-sheet lending, and simultaneous expansion into every commercial segment. These introduce different operational burdens before the main business proposition has been demonstrated. Where a specific adjacent case pays and fits existing expertise, it can be delivered as a scoped service without committing the whole product to another market.

The strongest positioning to test is: **“Teramina helps shrimp farm owners and managers turn farm records into timely decisions, accountable follow-up, and clearer crop economics.”** Success means customers can explain the recurring benefit in their own terms, demonstrate it with their records, and choose to pay again while Teramina serves them at an acceptable cost.

**Sources and verification record**

The local verification command was `.venv/bin/python -m pytest -q tests/test_cycle_state.py tests/test_recommendation_contract.py tests/test_operational_integrity.py tests/test_scientific_validation.py tests/test_commercial_layer.py --disable-warnings -p no:cacheprovider`, executed from the backend project. Result: **64 passed, one warning, 2.73 seconds**. This was a focused check, not the full suite, production verification, or field evaluation. The assessment adds this document; application source was not changed.

[^R1]: Teramina, [Trustworthy operations implementation](IMPLEMENTATION_VALIDATION.md), updated September 8, 2026. Local implementation results and remaining external gates.
[^R2]: Teramina, [Cybernetic Product Framework](CYBERNETIC_PRODUCT_FRAMEWORK.md). Product thesis and decision contract; aspirational requirements are distinguished from implementation above.
[^R3]: Teramina, [Scientific Validation Todo](SCIENTIFIC_VALIDATION_TODO.md). Calculation, retrospective, uncertainty, and prospective release gates.
[^R4]: Teramina, [test fixtures](core-be-teramina-main/tests/conftest.py) and the five test files named in the verification record. MongoDB and external dependencies are mocked or stubbed.
[^R5]: Teramina, [backend API registration](core-be-teramina-main/teramina/api.py) and [frontend routes](fe-teramina-main/src/routes/index.jsx). Evidence of product surfaces and default Today route.
[^R6]: Teramina, [frontend package manifest](fe-teramina-main/package.json), [README](README.md), and [Second Brain Architecture Decision](SECOND_BRAIN_ARCHITECTURE_DECISION.md). Stack and migration boundary.
[^R7]: Teramina, [Farm model](core-be-teramina-main/teramina/farm/models/farm_model.py) and [ownership helpers](core-be-teramina-main/teramina/helpers/ownership.py). User ownership and traversal through pond/cycle.
[^R8]: Teramina, [shared cycle state](core-be-teramina-main/teramina/cycle_data/services/cycle_state.py) and [cycle-data models](core-be-teramina-main/teramina/cycle_data/models/cycle_data_model.py). Metrics, provenance, freshness, and persistence shape.
[^R9]: Teramina, [Vite/PWA configuration](fe-teramina-main/vite.config.js) and [Second Brain Architecture Decision](SECOND_BRAIN_ARCHITECTURE_DECISION.md). Asset caching and deferred offline workflow.
[^R10]: Teramina, [feeding recommendation service](core-be-teramina-main/teramina/feeding/services/feeding_recommendation_service.py) and [feeding ML service](core-be-teramina-main/teramina/feeding/services/feeding_ml_service.py). Input requirements, snapshots, heuristics, and ML comparison.
[^R11]: Teramina, [harvest optimizer](core-be-teramina-main/teramina/formulas/harvest_optimization_formula.py) and [scenario service](core-be-teramina-main/teramina/harvest/services/harvest_scenario_service.py). Restricted action grid, active growth implementation, and experimental status.
[^R12]: Teramina, [scientific backtesting](core-be-teramina-main/teramina/scientific_validation/backtesting.py) and [scientific validation services](core-be-teramina-main/teramina/scientific_validation/services.py). Baselines and export/validation scaffolding.
[^R13]: Teramina, [recommendation contract](core-be-teramina-main/teramina/agent/services/recommendation_contract.py). Structured-card and evidence matching; general-response branch.
[^R14]: Teramina, [agent models](core-be-teramina-main/teramina/agent/models/agent_model.py) and [agent service](core-be-teramina-main/teramina/agent/services/agent_service.py). Control-loop records, follow-ups, and farmer-reported outcomes.
[^R15]: Teramina, [advisory models](core-be-teramina-main/teramina/advisory/models/advisory_model.py), [advisory service](core-be-teramina-main/teramina/advisory/services/advisory_service.py), and [Commercial Layer Development Plan](TERAMINA_COMMERCIAL_LAYER_DEV_PLAN.md). Current objects and older scope statements.
[^R16]: Teramina, [billing model](core-be-teramina-main/teramina/billing/models/billing_model.py) and [billing service](core-be-teramina-main/teramina/billing/services/billing_service.py). Manual payment, verification, and content access grants.
[^R17]: Teramina, [demo/activation service](core-be-teramina-main/teramina/user/services/demo_experience_service.py) and [demo analytics](fe-teramina-main/src/features/demo-experience/analytics.ts). Demo events and real-data activation checks.
[^R18]: Teramina, [benchmark service](core-be-teramina-main/teramina/benchmark/services/benchmark_service.py). Consent actions, cohort construction, and five-farm suppression.
[^R19]: Teramina, [P&L service](core-be-teramina-main/teramina/pl_report/services/pl_report_service.py). Realized/projected revenue and cost component calculations.
[^R20]: Teramina, [P1 Validation Record](P1_VALIDATION_RECORD.md), updated July 13, 2026. Historical staging observations only.
[^R21]: Teramina, [Service Level Objectives](SERVICE_LEVEL_OBJECTIVES.md). Initial beta targets, not measured attainment.
[^R22]: Teramina, [operational evidence report command](core-be-teramina-main/teramina/helpers/management/commands/operational_evidence_report.py). Workflow and billing counts with explicit causal limitations.
[^R23]: Teramina, [Google Sheets service](core-be-teramina-main/teramina/google_sheets/services/sheet_service.py) and [manual QA checklist](GOOGLE_SHEETS_MANUAL_QA.md). Ingestion and real-service validation requirements; supports the data-intake layer in the capability table.
[^W1]: FAO, [Shrimp Culture: Pond Design, Operation and Management, chapter 10, Feeds and Feeding](https://www.fao.org/4/AC210E/AC210E10.htm), historical technical manual; publication date not displayed on the inspected chapter. Accessed September 10, 2026. Used only for the durable feed-cost/management principle.
[^W2]: Indonesia Ministry of Marine Affairs and Fisheries (KKP), [Ekspor Perikanan Tembus USD 6,27 Miliar di 2025](https://kkp.go.id/news/news-detail/ekspor-perikanan-tembus-usd-627-miliar-di-2025-kkp-komoditas-indonesia-makin-bernilai-di-pasar-global-krB5.html), February 18, 2026. Reports full-year 2025 export values. Accessed September 10, 2026.
[^W3]: JALA, [JALA App](https://jala.tech/app), current supplier product page, accessed September 10, 2026. Advertised features; outcome claims not independently assessed.
[^W4]: JALA, [Guide to Understanding JALA App Plus and Pro Cycle for Shrimp Farming](https://jala.tech/blog/product-updates/guide-to-understanding-jala-app-plus-and-pro-cycle-for-shrimp-farming), accessed September 10, 2026. Plan structure only; no exact pricing is relied upon.
[^W5]: AquaExchange, [company and product overview](https://aquaexchange.com/), current supplier page, accessed September 10, 2026. Advertised offering and positioning only.
