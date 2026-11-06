# Teramina development plan

Updated 2026-11-06. The project owner is the sole intended user. The immediate development objective is to understand their aquaculture records and make better informed decisions; multiuser onboarding, farmer adoption and commercial validation are outside this plan. Excel and Google Sheets remain the inputs; the existing React, Django, MongoDB and Celery application supplies the foundation. This plan sequences the personal-use workflow within the [research strategy](TERAMINA_RESEARCH_STRATEGY.md). Agent improvement becomes a later response to demonstrated limitations of that workflow.

## Development sequence

| Stage | Deliverable | Acceptance and continuation gate | Status |
|---|---|---|---|
| 0 Establish the baseline | Reproducible descriptive reviews of the existing A6/A8 records, with independently checked arithmetic and preserved source references | Record what is answerable and what remains unknown; keep observed benefit and review effort separate from software correctness | Complete for descriptive arithmetic; human effort remains unmeasured |
| 1 Understand one cycle | Measurement-status mapping, explicit feed semantics, source-linked growth and feed calculations, date-range selection, saved cycle reviews and exports | Verified calculations and source references; missing values and unknown provenance remain visible; saved results remain tied to their original dataset | Implemented and software verified; owner usefulness pending |
| 2 Compare and reuse | Compatible culture-day comparisons, saved comparison settings, scoped corrections and reruns on new dataset versions | Owner-authorized agent reviews and independent source checks establish the bounded descriptive requirements; verify matching contributing days, preserved history and explicit evidence limits | Implemented and verified after agent review; personal usefulness unassessed |
| 3 Support a bounded decision | A selected planning question, explicit forecast/scenario assumptions, sensitivity analysis and a decision/outcome record | The analysis informs a specific choice or identifies necessary observations; prediction claims require identifiable measured targets | Pending usefulness and data gates |
| 4 Automate proven work | An assistant chooses verified analysis tools and retrieves relevant prior findings; targeted improvements compete against the unchanged workflow | Lower total effort without losing numerical accuracy, grounding or appropriate uncertainty, assessed on fresh tasks | Pending demonstrated workflow |

The first release delivered Stage 1. On 18 October the owner clarified sole personal use and explicitly authorized agents to perform the real-data review and assessment, then proceed to Stage 2. This replaces the earlier manual owner-review prerequisite for Stage 2 with a technical evidence gate; it does not declare personal usefulness proven. Stages 3–4 retain their question, data and evaluation gates. Completing tests, running synthetic experiments or generating reports does not establish owner usefulness or biological validity.

## First release work

- [x] Establish baseline checks on the existing owner-confirmed A6/A8 files without modifying them or inferring unknown measurement history.
- [x] Extend import mappings with measured, estimated, interpolated, calculated and unknown status, including mixed status within a column. Formula results remain calculated.
- [x] Declare feed entries daily, cumulative or unknown. Sum daily entries only when that meaning is explicit; describe partial coverage and unsupported totals.
- [x] Compute recorded weight changes and changes per elapsed culture day, retaining the contributing records and source cells. Support descriptive analysis with unknown provenance and a measured-only filter.
- [x] Save and reopen reviews with their request, immutable dataset version, implementation provenance and results. Corrected inputs create new reviews.
- [x] Add a cycle review view and report export to the existing research workspace.
- [x] Verify numerical behavior, import status handling, owner boundaries, historical results, frontend interactions and the local browser workflow.
- [x] Record delivered capability, verification evidence and outstanding owner-use gates here and in the workspace runbook.

## Initial questions

1. What does the recorded series show about weight change over the selected period?
2. How much daily feed is recorded, and how complete and interpretable are those entries?
3. Which missing or uncertain values limit the review?

The A6/A8 files support descriptive checks. Their measured versus interpolated weight rows are unknown. They cannot establish forecast accuracy against independent biological measurements, feed efficacy or causal effects. Unknown provenance does not block descriptive review; it remains an explicit limitation.

## Usefulness record

For each real session, record the question, dataset/review IDs, baseline method, preparation and correction time, platform review time, calculation/source errors, finding, consequence and follow-up observation if applicable. Include maintenance work when assessing total effort. Do not invent historical timings or count a generated finding as an improved farm outcome.

Track personal usefulness during ordinary use alongside the authorized Stage 2 implementation. Keep numerical/source correctness as a requirement and assess useful findings, total effort and maintenance separately. Changes that trade additional analysis effort for fewer consequential errors need a declared comparison rule and fresh cases. Agent runtime is not a substitute for owner preparation, review or maintenance time.

## Current execution sequence

The November assessment identified three correctness gaps to resolve before extending this sequence: forecast scores dropped measurement status, plain assistant answers bypassed numerical evidence validation, and memory retrieval mixed embedding models and dimensions. The owner authorized proceeding with that foundation work. Baseline commit `49ac0a3` preserves the existing research and desktop implementation and its evidence.

1. **Personal operation:** verify the owner’s existing login, research route, imports and durable storage when running against their deployment. Keep authentication and private-data boundaries; do not add invitations, roles, beta recruitment or adoption work. Local isolated browser checks cover software behavior, while actual credentials and live persistence remain a separate operational check.
2. **Agent review — complete:** an agent reviewed the original A6/A8 files over full and shared culture-day ranges, retaining literal source cells and unknown measurement history.
3. **Independent agent assessment — complete:** a second agent fixed ten descriptive tasks, independently calculated CSV/Decimal references, checked source references and cross-reviewed the first artifact. All tasks pass; human usefulness and farm outcomes remain unassessed.
4. **Compare and reuse — complete:** save comparisons over one shared culture-day window; compare weight changes only across matching included endpoint days; withhold feed differences without complete daily coverage. Reopen/export saved results and select a new frozen version to rerun without changing history.

The [agent reviews](research_examples/agent_cycle_reviews.json) and [independent assessment](research_examples/agent_cycle_review_evaluation.json) preserve the questions, creation-time implementation/source hashes, calculations, checks and limitations. Separate agents share this repository and task context; this is not a blinded or externally governed evaluation.

## Execution evidence

The [descriptive baseline](research_examples/cycle_review_baseline.json) contains 32 A6 and 36 A8 recorded weights. Independent Decimal arithmetic confirms changes of 2.085005952 g over 31 elapsed days and 2.588053704 g over 35 elapsed days respectively. These periods differ and measurement history is unknown; the figures do not rank biological performance. All ten baseline checks pass; source and implementation hashes identify the creation-time revision. Feed is omitted from this baseline because its units and daily/cumulative meaning are unconfirmed in the existing manifest.

The [browser verification](research_examples/cycle_review_browser_verification.json) exercises the real research feature and HTTP API in an isolated local shell with test authentication and an in-memory database. A labelled synthetic fixture verifies upload, mapping, freeze, recorded changes, partial feed sums, measured-only filtering, status corrections, saved history and JSON export. Its 1440-pixel desktop and 390-pixel mobile views have no page exceptions or global horizontal overflow. [Desktop](research_examples/cycle_review_desktop.png) and [mobile](research_examples/cycle_review_mobile.png) screenshots preserve the inspected layouts. This does not assess production login, a live MongoDB deployment or Google credentials.

The Stage 1 revision passed full backend verification with **743 tests** and **68.97% coverage** against the 57% requirement. Focused verification passes 60 checks across cycle reviews and existing research behavior. All **242 frontend tests** pass with the configured coverage thresholds; the 16 research UI tests pass again after the final visual adjustment. Type checking, lint, production build, bundle limits and Django system checks under the isolated test configuration pass. The JavaScript bundle totals 3,158,703 bytes and its largest chunk is 464,628 bytes, within the existing limits.

Owner usefulness, preparation/review time, repeated voluntary use and downstream farm outcomes remain pending observation. The owner authorized Stage 2 after agent technical review; this authorization does not establish those benefits. Stages 3–4 await their remaining gates.

## Comparison release evidence

The [independent comparison baseline](research_examples/cycle_comparison_baseline.json) checks three cases against original CSV text and Decimal arithmetic: shared days 1–32, interior days 8–21 and measured-only insufficiency. All 564 checks pass. For days 1–32, recorded weight changes are 2.085005952 g for A6 and 2.168133333 g for A8; right-minus-left difference is 0.083127381 g. Actual contributing days match. All weight histories remain unknown, and feed comparisons are withheld because units and meaning are unconfirmed. Neither this difference nor matching culture days establishes relative biological performance. Original files remain byte-identical.

The comparison API and UI save the resolved window and source-linked paired values, reopen/export stored results, and support the same cycle across corrected dataset versions. Changes require two common included weight days. Feed differences require complete included daily coverage on both sides. The scoped backend suite passes **87 tests**, including **27 comparison cases**; the frontend research suites pass **25 tests**, including **9 comparison cases**. Type checking, lint, production build, bundle limits and Django checks in the isolated test configuration pass. The JavaScript bundle totals 3,170,397 bytes, with a largest chunk of 464,628 bytes, within the existing limits. The earlier full-suite counts above belong to Stage 1; full unrelated suites were not rerun for this additive release.

The [comparison browser verification](research_examples/cycle_comparison_browser_verification.json) covers the actual feature and HTTP API with A6/A8 records and separately labelled synthetic corrections. Nine workflow checks pass, including idempotence, filtering, unchanged historical results and exact downloaded JSON. Inspected [desktop](research_examples/cycle_comparison_desktop.png) and [390-pixel mobile](research_examples/cycle_comparison_mobile.png) views have no page exceptions or global horizontal overflow; wide data tables scroll within their panels. The browser used test authentication and in-memory storage. Real owner login, live database persistence and Google credentials remain operational checks. Temporary servers and isolated Chrome were stopped; temporary frontend test entry files were removed.

## November foundation work

Forecast and configuration-RSI results now preserve target measurement status and distinguish recorded-series agreement from evaluation restricted to labelled measurements. The measured-only filter applies to both history and targets, including formula overrides, and survives saved-run execution and holdout-exposure checks. Historical results retain their original payloads and receive an explicit missing-metadata warning in the interface. Neither evaluation mode establishes biological validity.

Mnemon applies the same fresh source/value checks to numerical prose answers and recommendation cards, including follow-up, success-signal and assumption fields. Unsupported numerical answers are rejected before returning or storing either normal or streamed responses. These checks match numeric values and sources; they do not prove that the surrounding interpretation, units, proposed action or causal claim is correct. Non-numerical prose still needs evaluation on real tasks.

New memory embeddings record the actual provider model. Retrieval compares only matching models and dimensions and falls back to lexical search when it has no positive compatible match. Existing incorrectly labelled vectors remain usable through lexical fallback until reindexed; no bulk rewrite of owner memory was performed. This corrects compatibility and fallback behavior without claiming that the local hash embedding has validated semantic relevance.

Runtime and development dependency locks pin versions and hashes for Python 3.11 on macOS/Linux. CI installs the development lock, checks dependencies and runs frontend type checking; Docker uses Python 3.11 and the runtime lock. The [local development guide](LOCAL_DEVELOPMENT.md) records lock regeneration and clean-environment verification. Coverage output is excluded from Git.

Verification completed on 3 November and checked again against the unchanged source on 6 November:

- A fresh Python 3.11.13 environment installed `requirements-dev.lock` with hash verification, and `pip check` reported no broken requirements. All **797 backend tests** passed with **69.44% coverage**, exceeding the 57% requirement. The final affected agent checks also passed all 87 cases.
- All **252 frontend tests** across 41 files passed. Coverage was **42.21% statements/lines, 67.80% branches and 51.65% functions**, meeting the configured thresholds. Type checking, lint, production build and bundle limits passed: 79 JavaScript files, 3,172,478 bytes total and 464,628 bytes in the largest chunk.
- All **4 desktop runtime tests** passed. Real numerical/AI-library imports and Django `check --deploy` passed in the fresh environment without loading local credentials; the latter reported no issues.
- The locked dependency set resolved for Linux x86-64. A Docker image was not built because Docker was unavailable. Live Google Sheets, paid-model calls, deployment and an installed desktop-app update were not exercised. The [desktop rebuild guide](desktop/README.md) explains how to adopt the lock and repository changes in the installed app.

The next substantive step remains a real spreadsheet review using the existing cycle-review and comparison workflow. Record the question, source version, corrections, owner preparation/review time and the consequence of the finding. Keep A6/A8 weight history unknown until there is source evidence to classify it; do not convert unknown entries into measured observations to unlock forecasting. A bounded decision needs an explicit question and suitable data before Stage 3, and further agent automation needs evidence of reduced total effort before Stage 4.
