**Teramina technical review — September 27, 2026**

Teramina has a substantial implementation of a farm operating workflow: recording observations, reviewing pond conditions, comparing decisions, confirming actions, scheduling rechecks, preserving outcomes, and delivering advisory services. The current stack supports that workflow. The most urgent engineering work is to make its evidence, authorization, and update rules consistent across all entry points.

The existing test and build gates pass. However, a reproduced authorization defect permits editing another user's feeding record. Other independently reproduced defects allow stale or altered inputs to reach decisions, interrupt session renewal, or leave different views of the same crop inconsistent. The feeding-edit authorization boundary should be corrected first, followed by the remaining defects before expanding numerical decision support or broadening the beta.

**Scope and evidence**

This review covers the local checkout at commit `6800b31`, with targeted inspection of frontend infrastructure, domain models, API controllers, ingestion, formulas, recommendations, assistant tools, commercial workflows, tests, CI, and deployment. It is a review of representative paths through roughly 60,000 source lines, not a line-by-line audit of every file. Existing project documents supplied context; conclusions below distinguish new local verification from those documents' historical claims.

Application source was not modified. Existing untracked assessment and coverage artifacts were preserved. New test output and isolated reproductions are in [the evidence directory](/private/tmp/teramina-deep-dive-2026-09-27). Reproductions use synthetic records, in-memory MongoDB, and mocked external integrations. No production database, live credentials, paid APIs, deployments, or authenticated browser journey were exercised.

“Reproduced” means the stated behavior occurred locally. “Code finding” means the configuration or implementation contains the defect, with its triggering condition identified. It does not claim an observed production incident.

**Project shape**

| Measure | Local inventory |
|---|---:|
| Backend Python files / physical lines | 299 / 32,240 |
| Frontend application source files / physical lines | 262 / 28,399 |
| Frontend feature directories | 21 |
| Backend router decorators | 196 |
| Frontend JS/JSX files | 223 |
| Frontend TS/TSX files | 39 |

Counts include backend management commands and empty module files, exclude frontend tests, and count physical lines rather than executable statements. They indicate maintenance breadth, not product completeness.

The frontend is a React/Vite application with MUI, Firebase, TanStack Query, and Zustand. Django Ninja exposes the backend API, MongoEngine stores application records in MongoDB, and Celery/Redis execute background and scheduled work. Django's relational database is not the application's configured data store; the current Beat scheduler is the persistent file scheduler. Google Sheets, Google Cloud Storage, Firebase, model providers, and vector helpers form the integration boundary.

```mermaid
flowchart LR
  UI[React frontend] --> API[Django Ninja API]
  FB[Firebase sign-in] --> API
  API --> DB[(MongoDB)]
  API --> Q[Redis / Celery]
  SHEET[Google Sheets] --> SYNC[Sync worker]
  Q --> SYNC
  SYNC --> DB
  DB --> STATE[Dated cycle state]
  DB --> DERIVED[Historical results and forecasts]
  STATE --> TODAY[Today and feeding scenarios]
  DERIVED --> DASH[Dashboards and financial reports]
  API --> AI[Mnemon and AI insights]
  AI --> STATE
  AI --> DB
  TODAY --> ACTION[Confirmed action and recheck]
  ACTION --> MEMORY[Outcome and durable memory]
  API --> COMM[Content, advisory and manual billing]
```

The split between dated cycle state and stored historical results is a useful organizing fact. It is also where several inconsistencies arise.

**Main data flows**

| Flow | Implementation | Assessment |
|---|---|---|
| Authentication | Firebase identity verification produces application access and refresh JWTs; bearer authentication resolves a MongoDB user | Works in local tests; renewal and token-purpose enforcement need correction |
| Farm hierarchy | User → farm → pond → cycle, with ownership helpers, archive/restore, and selected active cycle | Clear domain organization; ownership is primarily one farm owner, without a general farm-team membership model |
| File ingestion | Parse CSV/XLSX → complete/impute → validate → compute historical/forecast results → persist → index | Existing mathematical pipeline is connected, but imputation overwrites observation history and writes span multiple systems |
| Sheets ingestion | Read tabs → validate/upsert observations, feed, cost and harvest records → write feedback/logs | Rich operational controls; zero handling, UUID persistence and derived-data refresh are incomplete |
| Feeding decisions | New service reads dated state, requires inputs, records fingerprints and optional assumptions | Stronger contract than the legacy dashboard service, which remains reachable |
| Mnemon | Owned context → scoped memories/tools → validated recommendation card → confirmed action → scheduled recheck/outcome | Useful implementation of the product loop; other AI surfaces do not enforce the same contract |
| Commercial delivery | Content/revisions/access → advisory cases and reports → manual invoice/payment verification | Enough structure for supervised service delivery; implementation does not establish customer adoption or recurring-payment automation |

Relevant starting points: [API registration](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/api.py), [frontend routes](/Users/macbook/Documents/teramina/fe-teramina-main/src/routes/index.jsx), [ownership helpers](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/helpers/ownership.py), and [cycle state](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/cycle_data/services/cycle_state.py).

**What is working well**

- The feature-owned frontend structure, route-level lazy loading, shared Query client, and Zustand stores provide a coherent foundation. Existing mutation hooks generally invalidate relevant server-state queries.
- Ownership checks traverse the domain hierarchy, and tests cover several cross-user controller and tool cases. Commercial admin checks and private case/file access are enforced in services.
- The shared state service preserves zero, detects conflicting dates and duplicate measurements, tracks age and source, and separates missing values from observations. The remaining ingestion defects are particularly important because they undermine this foundation upstream.
- New feeding results retain input snapshots and fingerprints. Explicit assumptions produce separate scenarios. ML comparisons remain experimental and do not automatically replace rule suggestions.
- Feeding ML training holds out entire farms or cycles and requires explicit operator selection of an artifact. The code labels the task as imitation of historical feeding behavior rather than evidence of improved decisions.
- Action records support retry identifiers, source snapshots, rechecks, rescheduling, and reported outcomes. Advisory report actions can feed into the same follow-up workflow.
- Sheets has preview fingerprints, strict/partial import modes, locking, error categories, row identities, deletion markers, and feedback. These are useful mechanisms once the remaining defects are resolved.
- Benchmark aggregation uses consent and suppresses cohorts with fewer than five distinct farms. Production settings validate required environment variables, and the containers run application processes as non-root users.

These are implementation strengths. They do not substitute for live integration checks or agricultural validation.

**New local verification**

| Check | Result |
|---|---|
| Backend suite | 429 passed; 29 warnings |
| Backend statement coverage | 60.17%; 57% floor passed |
| Frontend suite | 193 passed across 36 files |
| Frontend coverage | 39.96% statements/lines; 63.96% branches; 48.88% functions |
| Frontend lint | Passed |
| Frontend TypeScript check | Passed |
| Production frontend build | Passed |
| Bundle budget | Passed: 78 JS files; 3,115,416 bytes total; 464,628-byte largest file |
| Django deployment check | No system-check issues under explicit local production-style environment values |

The bundle is only 30,312 bytes below its 3 MiB total JavaScript ceiling. The build reports an old Browserslist dataset. The deployment-check import also reports unavailable optional Plotly support; Django checks still pass.

Backend fixtures replace external clients and several ML libraries with mocks and use mongomock. Frontend tests use component and request mocks. Coverage demonstrates execution of tested branches, not functioning credentials, real MongoDB codecs, model fitting, worker delivery, or browser login continuity. In particular, the Axios test mocks the client and tests the response interceptor without exercising its request interceptor; that misses finding 2.

**Prioritized defects**

Priority P1 means fix before broadening beta use of the affected workflow. P2 means fix as part of consistency and maintainability work. Priorities describe impact and scope, not evidence of exploitation or production failure.

| ID | Priority | Finding | Evidence |
|---|---|---|---|
| 1 | P1, first | Feeding edits can change another user's record | Reproduced through controller with real ownership helpers and two synthetic owners |
| 2 | P1 | Refresh requests send the expired access token | Reproduced with actual Axios interceptors and a local adapter |
| 3 | P1 | Access and refresh JWTs are interchangeable | Reproduced with synthetic tokens and MongoDB user |
| 4 | P1 | Legacy feeding path bypasses dated-input checks | Reproduced with a current request and an old stored result |
| 5 | P1 | File ingestion makes old sensor data appear fresh | Reproduced through completion and cycle-state code |
| 6 | P1 | Sheets changes explicit zero observations and leaves stale feed records | Reproduced through Sheets sync |
| 7 | P1 | Sheets sync leaves historical results and forecasts unchanged | Code path traced; existing result unchanged in sync reproduction |
| 8 | P1 | UUID fields fail under the default MongoDB codec | Reproduced BSON encoding failure and missing sync log |
| 9 | P1 | Beat has configured credential paths but no credential mount | Code/configuration finding |
| 10 | P1 | Backend deployment uses latest main instead of the triggering ref | Code/configuration finding |
| 11 | P1 | Insight tools are not bound to the authorized cycle | Tool dispatch reproduced; live HTTP/LLM exploit not attempted |

**1. Feeding edits authorize the supplied cycle, but update an unrelated record**

[The edit controller](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/feeding/controllers/feed_controller.py:40) verifies ownership of `cycle_id`. [The service](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/feeding/services/feed_realization_service.py:296) then looks up and updates `ration_id` by record ID alone. It does not require that record to belong to the authorized cycle.

The reproduction created two users with separate farm/pond/cycle hierarchies. Through the controller function, the caller supplied their own cycle and the other user's feeding-record ID. Actual ownership helpers confirmed that the caller owned the supplied cycle and did not own the target cycle. The other user's feed changed from 10 kg to 99 kg. Downstream recomputation returned HTTP 400, but the unauthorized write had already persisted. No live account or HTTP service was used; user resolution alone was mocked, while the hierarchy checks and database update ran against synthetic records.

Scope both the target lookup and update by `id` and the authorized `cycle_id`, and reject a missing/mismatched target before any write. Add a cross-user controller/API regression that verifies the foreign record and both cycles' derived state remain unchanged, including when later computation fails. Review other endpoints combining a parent ID with a child-record ID for the same boundary error.

**2. Refresh requests overwrite their explicit credential**

[The request interceptor](/Users/macbook/Documents/teramina/fe-teramina-main/src/helper/axios.js:33) always writes the stored application token into `Authorization`. [The refresh request](/Users/macbook/Documents/teramina/fe-teramina-main/src/helper/axios.js:65) uses that same client and supplies an explicit refresh-token header, which the interceptor overwrites.

With an expired access token and a valid refresh token in synthetic storage, both the original request and the refresh request sent `Bearer expired-access-token`. The backend rejects an expired token with HTTP 400 on the refresh route; the frontend then signs out and redirects to `/`. Ordinary access-token expiry therefore interrupts the session.

Fix by giving renewal an explicit path that preserves its credential. Coordinate concurrent renewal attempts and replay requests with the new access token. Add a test using the actual interceptor chain: expired access + valid refresh → one renewal → successful replay, including simultaneous failed requests. The current mocked test cannot verify this behavior.

**3. JWT purpose is not enforced**

[Normal bearer authentication](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/authentication/auth_bearer.py:19) and [refresh authentication](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/authentication/auth_bearer.py:41) decode the same signed payload and check user existence/expiry. Issued tokens contain no enforced access/refresh purpose.

Local probes confirmed that a seven-day refresh token authenticates as an ordinary API token and a two-hour access token can issue a new token pair. Existing users remain subject to ownership checks, but the access-token lifetime boundary does not hold. Issuing a replacement also does not invalidate the previous refresh token.

Add and enforce token-purpose claims in issuance, normal authentication, refresh authentication, and user resolution. Define the intended rotation/revocation behavior. Decide how existing tokens transition before deployment; simply changing validation would invalidate current sessions. Verify wrong-purpose rejection independently of signature and expiry tests.

**4. The main feeding dashboard still uses the legacy service**

[Daily dashboard feeding](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/dashboard/services/historical/feed.py:59) calls `FeedRecommendationService`. The directly registered `/feeding/get-feed-recommendation` endpoint does too. This is distinct from the newer `FeedingRecommendationService` used by the cycle-detail scenario component.

[The legacy implementation](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/feeding/services/feed_recommendation_service.py:42) caps requested DOC at the stored row count and computes a ration from stored biomass and feeding rate. It does not require fresh ABW, population, DO, or NH3, and does not expose the new missing-input contract.

A synthetic cycle with only a January 1, 2024 result returned a 5 kg recommendation for September 27, 2026. Make current operational recommendations use the shared contract across both UI surfaces. Keep any historical formula display explicitly historical. Verify that the main dashboard and cycle detail both request measurements when current inputs are missing or stale.

**5. Imputation changes the apparent observation date**

[CSV/XLSX parsing](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/cycle_data/services/cycle_data_service.py:68) invokes completion before persistence. [Completion](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/cycle_data/services/cycle_data_service.py:181) forward-fills water measurements and interpolates ABW, then [stores that completed frame as CycleData](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/cycle_data/services/cycle_data_service.py:265).

The dated-state reader receives filled values attached to later rows' dates. A DO reading actually made on September 18 was reported as observed September 27, age zero, freshness `fresh`, and provenance `unknown`. The new feeding gate checks freshness/value and can therefore accept the copied sensor value. ABW interpolation can also introduce information from a later sample into a historical cutoff.

Preserve source observations separately from completed model inputs. Carry the original observation date and explicit imputation metadata with derived values. Verify that a copied reading retains its true age, and that retrospective features use only measurements available at the decision cutoff.

**6. Sheets zero handling corrupts meaning and reconciliation**

[DAILY_LOG parsing](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/services/sheet_service.py:774) uses `explicit_average or calculated_average`. An explicit average of zero is treated as absent. [Feed cascading](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/services/sheet_service.py:829) uses a truthiness filter and excludes zero feed.

The reproduction supplied morning/afternoon DO of 5 and 7, explicit average DO of 0, and changed an existing day's feed from 10 kg to 0 kg. Sync returned `ok`, stored DO 6, stored raw feed 0, and left `FeedRealization.feed_given` at 10. This hides an explicit observation and leaves appetite/feed views inconsistent.

Use explicit presence checks. Validate an explicit zero or disagreement according to the field's rules instead of silently substituting another measurement. Reconcile feed corrections to zero, blanks, and deletions deliberately. Test the complete correction path through current state, feed records, and displayed totals.

**7. Successful Sheets sync does not refresh derived data**

The inspected [Sheets sync service](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/services/sheet_service.py:639) and [sync task](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/tasks/sync_tasks.py) update raw/domain records without invoking historical/forecast generation or invalidating those stored results. [Dashboard readers](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/dashboard/services/historical/utils.py:16) and P&L readers use `ResultData`; forecast consumers use `ForecastData`.

In the sync reproduction, `CycleData` changed and the existing `ResultData` remained unchanged. A newly connected crop can lack derived results, while a previously populated crop can continue displaying old calculations after a successful update. Today and dashboard/report views can disagree about the same crop.

Route successful source revisions through an explicit derived-data refresh, adapting Sheets fields to the calculation input schema. Track the source revision represented by each result and show pending/error status during recomputation. Verify ABW, feed, harvest, cost corrections and deletions through the dashboard and report output, not just the raw collections.

**8. UUID persistence requires an explicit representation**

[Sync logs](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/models/sync_log_model.py:30) and [integration IDs](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/google_sheets/models/sheet_integration_model.py:18) use binary UUID fields. [Connection setup](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/settings.py:136) does not choose a UUID representation. A plain MongoDB URI therefore leaves the default codec unable to encode native UUID values.

The local sync saved raw data but logged `cannot encode native uuid.UUID with UuidRepresentation.UNSPECIFIED`; it returned `ok` without its durable sync log. Direct BSON encoding reproduced the same failure. Manual sync also saves `active_sync_id` before queueing, so the same codec problem affects that path earlier. A deployment URI that explicitly overrides UUID representation may avoid it; that external configuration was not inspected.

Choose and document one compatible storage representation, considering any existing records. Verify actual BSON round trips for both models and the manual-sync queue path. Mocked model-save tests are insufficient for this contract.

**9. Beat cannot read the credential path written by deployment**

[Deployment writes Google credentials to `/run/secrets/teramina/...`](/Users/macbook/Documents/teramina/.github/workflows/deploy.yml:117). [Settings loads that file during import](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/settings.py:259). Web and worker mount the secrets directory, but [Beat only mounts its schedule volume](/Users/macbook/Documents/teramina/core-be-teramina-main/docker-compose.yml:49).

Under the workflow's configured file-based credentials, Beat startup will encounter a missing credential file before scheduling work. Django's deployment check and web's MongoDB health probe do not exercise this container configuration. No container startup was executed in this review.

Supply Beat's required configuration through the intended mount or make initialization appropriate to the process. Also verify schedule-volume write permissions for the non-root user. Start the exact deployment configuration and require observable scheduled task delivery, not only a running Beat process.

**10. Deployments are not tied to one reviewed release**

[The backend deployment](/Users/macbook/Documents/teramina/.github/workflows/deploy.yml:147) checks out and pulls `main` on the server, even for a production tag. The frontend builds its artifact from the Actions checkout, then [updates server configuration from main](/Users/macbook/Documents/teramina/.github/workflows/deploy.yml:308). The two jobs manipulate the same remote checkout independently. The workflow has no deployment-wide serialization.

A tagged frontend artifact can therefore accompany a different backend/configuration revision. Concurrent deployment or rollback can change files under the other job. The workflow stops services before building, prunes images, and does not preserve the previous environment alongside the previous code. The existing rollback is useful but not a fully reproducible release restore.

Deploy one immutable commit and record frontend/backend artifact identity. Serialize work against the same environment/checkout, preserve the previous image/configuration, and build before stopping healthy services where practical. Exercise a failed release and verify restoration of the exact previous version. Web health alone should not satisfy the scheduled-work gate.

**11. The separate AI insight tool path lacks the Mnemon ownership boundary**

The insight HTTP controller checks ownership of the requested cycle. However, [insight tool dispatch](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/summarize/services/insight_service.py:361) accepts the model-provided `cycle_id` and calls its database-reading tool without binding it to that authorized cycle or passing the current user. [The streaming loop](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/summarize/services/insight_service.py:603) uses this dispatcher.

A synthetic dispatcher call returned a different cycle's ABW of 42 g. This demonstrates the absent tool boundary; it is not a claim that a public request or prompt injection was successfully exploited. The route authorizes its initial context, but the server does not enforce that context on subsequent model-selected reads. Mnemon's `_run_tool` already does explicit ownership checks and is a useful local precedent.

Bind insight tool inputs to the authorized cycle, or enforce ownership for every invocation. Test an LLM stub that requests another user's cycle and require denial before any data reaches the model or stream. Apply the same dated-evidence and experimental-result expectations to insights; currently they parse JSON and stream text without Mnemon's recommendation validation.

**Additional P2 consistency and maintenance work**

| Area | Finding and implication | Focused next step |
|---|---|---|
| Account switching | [Farm query keys](/Users/macbook/Documents/teramina/fe-teramina-main/src/features/farm/queries.ts:47) do not include identity. [Firebase sign-out](/Users/macbook/Documents/teramina/fe-teramina-main/src/hooks/useFirebase.js:26) clears user/access state but does not clear private Query caches, refresh storage, or dashboard context. The shared cache may display previous-account records during a subsequent login. This is a local state risk, not evidence of a server ownership bypass. | Clear private state on identity changes and scope private cache keys appropriately; test two users sharing one browser session. |
| Financial definitions | [Combined generation](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/data_generator/combined_data_generator.py:61) calculates `profit = cumulative realized revenue - cumulative cost`, then subtracts cumulative cost again in `potential_profit`. Historical generation repeats it. A local example with realized revenue 100, remaining value 50, and cost 20 stores 110 instead of 130 for realized-plus-remaining contribution. The economics dashboard separately uses remaining revenue minus cost, whereas active-cycle P&L includes realized plus remaining revenue. | Define realized profit, remaining value and projected contribution explicitly, then reconcile partial/final harvest examples across generator, dashboard and P&L. Verify which stored fields are externally consumed before changing compatibility. |
| Uncertainty bands | [The confidence-band loop](/Users/macbook/Documents/teramina/core-be-teramina-main/teramina/formulas/forecast/confidence_bands.py:54) resamples observations but predicts with the same fitted parameters every time. `abws_noisy` is unused. It adds residual-scale noise rather than refitting resampled models as its comments describe. | Label the existing output as uncalibrated variability or implement the intended method. Evaluate interval coverage on held-out real cycles before interpreting “80%” as calibrated prediction coverage. |
| Insight caching | Insights are cached by cycle/type/current DOC. Correcting existing observations without changing the maximum DOC can reuse an old insight. | Key/invalidate by source revision or fingerprint, with a correction regression test. |
| Type checking and CI | The standalone typecheck passes, but [CI](/Users/macbook/Documents/teramina/.github/workflows/ci.yml) omits it. [TypeScript settings](/Users/macbook/Documents/teramina/fe-teramina-main/tsconfig.json) use `strict: false`, allow JS and do not enable JS checking; much UI code and many API results remain weakly typed. | Add the existing typecheck command to CI and strengthen typed contracts in touched features. Avoid a repository-wide conversion. |
| Data storage | Cycle observations/results are lists inside documents; lookup indexes are mostly non-unique `cycle_id` indexes, and several writers read then save whole lists. Concurrent writers can overwrite changes, and readers commonly select the first matching result document. | Establish the intended single-document invariant, audit duplicates before adding constraints, and test overlapping sync/file/feed writes. Measure document size and workload before choosing a larger storage migration. |
| Service boundaries | Sheets/advisory services are about 1,800 lines each and AgentService is 1,229 lines. CSV and Sheets use different names such as `do`/`do_avg` and `feed_given`/`feed_given_kg`. | Extract only the shared normalization, authorization and source-revision rules needed to correct the affected paths. Keep adjacent behavior stable. |

**Architecture direction**

Retain the current React, Django Ninja, MongoEngine and Celery stack for this work. The accepted [Second Brain decision](/Users/macbook/Documents/teramina/SECOND_BRAIN_ARCHITECTURE_DECISION.md) deliberately defers Postgres, TimescaleDB, pgvector and Temporal. The defects above do not require reversing that decision.

The highest-value boundary is a consistent observation/revision contract: a value with units, a real observation time, source identity, measured/derived/assumed status, and the source revision used by each downstream result. The repository already has pieces of this contract. Connect those pieces across CSV, Sheets, dashboards, recommendations and AI tools before introducing another platform.

Preserve the distinction between operational records, modeled scenarios and outcome evidence. A grouped feeding imitation evaluation is useful, but it does not establish better feeding decisions. A provenance-valid card does not establish agronomic correctness. The current local backtests and experimental labels are appropriate foundations for supervised evaluation.

**Suggested delivery sequence and acceptance criteria**

| Sequence | Deliverable | Verifiable completion |
|---|---|---|
| First: session and authorization boundaries | Scope feeding edits to the authorized cycle, correct renewal, enforce JWT purpose, bind insight tools, reset private browser state | Foreign feeding records remain unchanged; expiry recovers once; wrong-purpose tokens fail; another user's cycle never reaches an insight tool; account switching shows only the new user's records |
| Second: one crop revision through every view | Preserve actual observations, correct zero reconciliation, repair UUID storage, refresh derived results, route current feeding through shared state | A Sheets/file correction reaches Today, feed records, dashboards, forecasts and P&L at the same identified revision; stale/missing inputs produce measurement requests |
| Third: deploy that behavior reliably | Correct Beat setup, deploy immutable artifacts, serialize environment changes, exercise rollback | Exact released commit is visible; a scheduled task completes; failure restores the previous application/configuration; no healthy web-only result masks stopped schedules |
| Fourth: validate operating value | Run a supervised real-farm workflow and evaluate models against approved real data | Recording, reviewed decision, confirmation, recheck and outcome complete without hidden repair; model errors and uncertainty are measured on whole unseen cycles |

For verification, prioritize a few real integration journeys over adding many implementation-mirroring tests. The most useful journey is: sign in → own farm → import/correct records → reconcile views → request a decision → confirm an action → receive its scheduled recheck → record the reported outcome.

The remaining live gates include Google permission revocation and stale preview recovery, real BSON/storage round trips, Firebase expiry/account switching, private file/report delivery, manual invoice/access verification, scheduled worker delivery, backup restore, and rollback. None were satisfied by this local review. The existing [implementation validation record](/Users/macbook/Documents/teramina/IMPLEMENTATION_VALIDATION.md) and [operations runbook](/Users/macbook/Documents/teramina/OPERATIONS_RUNBOOK.md) provide a starting checklist; use the newly identified defects to sharpen those journeys.

**Evidence artifacts**

- [Backend test log](/private/tmp/teramina-deep-dive-2026-09-27/backend-tests.log) and [frontend test log](/private/tmp/teramina-deep-dive-2026-09-27/frontend-tests.log).
- [Backend reproduction script](/private/tmp/teramina-deep-dive-2026-09-27/reproduce-backend.py) and [outputs](/private/tmp/teramina-deep-dive-2026-09-27/backend-reproductions.log).
- [Axios reproduction script](/private/tmp/teramina-deep-dive-2026-09-27/reproduce-axios.cjs) and [outputs](/private/tmp/teramina-deep-dive-2026-09-27/frontend-reproductions.json).
- [Inventory](/private/tmp/teramina-deep-dive-2026-09-27/inventory.json), [build log](/private/tmp/teramina-deep-dive-2026-09-27/frontend-build.log), and [Django deployment-check log](/private/tmp/teramina-deep-dive-2026-09-27/backend-deploy-check.log).

These temporary artifacts support the review and may be removed by operating-system cleanup. The substantive findings, reproduction inputs/results and acceptance criteria are retained in this report.
