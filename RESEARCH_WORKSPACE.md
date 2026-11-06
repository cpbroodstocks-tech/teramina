# Teramina research workspace

The workspace at `/dashboard/research` turns your Excel or Google Sheets observations into versioned datasets, saved cycle reviews, culture-day comparisons and inspectable forecasting experiments. You are the sole intended user. The [development plan](DEVELOPMENT_PLAN.md) prioritizes understanding your records and demonstrating personal usefulness before further automation; the [research strategy](TERAMINA_RESEARCH_STRATEGY.md) defines the broader research gates.

The forecasting loop searches bounded policies with a local or optional AI proposer. The **Agent improvement** tab also implements [bounded recursive agent configurations](RSI_IMPLEMENTATION.md): accepted successors change their tools and how subsequent successors are proposed. A separate [synthetic code-evolution mode](CODE_RSI_DEVELOPMENT.md) now executes evolving MicroPython agent source; model-weight training and autonomous literature browsing remain later stages; a recursion advantage is an empirical result to test.

The standalone [artificial-world research experiment](ARTIFICIAL_WORLD_RESEARCH.md) tests a different prerequisite: whether accumulated findings help investigate new hidden mechanisms. It requires no uploads or external services and is currently a CLI experiment, not a workspace tab. Its first controlled pilot demonstrated falsification but found worse learning efficiency with the tested memory prior; the report preserves that negative result.

Its [farm-model mode](FARM_MODEL_SIMULATION.md) now calls the existing growth, population, biomass and feeding calculations after a numerical admission audit. It studies conditional model behavior, with prescribed growth/survival and no claim of validated feeding effects on a real pond.

The subsequent [cumulative-learning experiment](CUMULATIVE_LEARNING.md) adds uncertain starting conditions, missing/noisy measurements and evidence-derived experiment memory. Its reserved comparison failed the transfer gate: memory improved a paired-query strategy but that strategy remained worse than the variance-based baseline and missed many unfamiliar mechanisms. A separate read-only A6/A8 review checks recorded growth series; the owner cannot identify measured versus interpolated rows, so it does not establish biological validity. Both remain standalone research commands with archived evidence.

The [temporal-check follow-up](TEMPORAL_LEARNING.md) tested active selection with bounded memory guidance and an explicit comparison across time, with separate controls for each component and fresh evaluation scenarios. It also failed the improvement gate: the candidate increased familiar prediction error by 66%, slowed investigation and matched baseline novel rejection. The active baseline remains the comparator; the report preserves the negative result and diagnostics.

The [signal-strength and completion study](SENSITIVITY_LEARNING.md) then compared confidence-triggered checks and bounded retries without learned memory. Reserved novel rejection rose from 81/96 to 95/96 cases, but known cases took slightly more queries to reach the accuracy criterion. Both declared gates failed, and the active baseline remains selected. This study is also a standalone command; its scenarios and archived findings are separate from owner observations.

## Use your data

1. Open **Research** after signing in. Upload an `.xlsx` workbook, or enter a Google spreadsheet ID and tab name.
2. Select the worksheet and header row. Map column letters to cycle ID, day of culture and at least one measurement. The initial mapping is A = cycle, B = day, C = average weight; change it to match your workbook.
3. Choose the decimal separator, timezone and evidence type. Use **My observations** for your records and **Synthetic test data** for test fixtures. External datasets remain separately labelled.
4. Select **Preview import**. Resolve the reported cell errors. The preview shows additions, corrections and removals relative to the most recent dataset with the same name.
5. Select **Freeze dataset version**. Reimporting an identical version is idempotent. Corrections create another version; previous experiments retain their original input.
6. Freezing a dataset opens **Cycle reviews**. Select a cycle, optionally restrict the culture-day range, then choose **Review cycle**. For forecasting, open **Experiments**, select the dataset, measurement, horizon and generations, then **Run experiment**.

The research question is a description of this bounded forecasting experiment. Free-form questions do not yet generate arbitrary analyses. In **Research sources**, save published findings, hypotheses and your own notes with their URLs. Saving a reference does not validate its claims or trigger retrieval.

## Review a cycle

**Cycle reviews** computes recorded weight change, average change per elapsed culture day, data coverage and a sum of explicitly daily feed entries. Select a frozen dataset and cycle, leave the optional range empty for the full recorded range, or choose positive whole culture days. A range can include unrecorded days; these appear in the missing-day count. No missing values are filled in. A single included weight cannot establish a change; its change and rate remain unavailable.

During import, each mapped measurement can have a default history status: `measured`, `estimated`, `interpolated`, `calculated` or `unknown`. Optionally map a separate status column for mixed history within that measurement. Nonblank status cells override the default; blanks use the declared default. Invalid labels block import at their source cells. Formula results are always calculated, even if a status claims they are measured. Evidence origin (`My observations`, synthetic or external) is independent of measurement history. Neither an owner record nor a status label independently verifies how a value was obtained.

Unknown history remains usable for descriptive review. **Use only values labelled measured** excludes other values from calculations while keeping them visible in the record table. Older snapshots have unknown history unless their cell contains a formula. To change a classification, import and freeze a new dataset version; existing snapshots and saved review results retain their original meaning.

For feed, declare whether entries are daily, cumulative or unknown. Only daily entries are summed. Zero contributes a genuine zero; no included values produces an unavailable result. A sum with missing or excluded culture days is explicitly partial. Cumulative values remain visible without a total because opening readings, resets and interval meaning have not been established. Confirm the units shown in the mapping fields before importing.

Each review saves its request, dataset hash, input source identity, implementation hashes, environment and results in an owner-scoped collection. Repeating the same request against the same dataset and implementation returns the same review. **Saved cycle reviews** reopens stored results without rerunning calculations. **Export cycle review** includes original values, formulas, evidence status, endpoint and interval calculations, contributing source references and import warnings. Warnings are labelled as dataset-wide. Reviews execute synchronously and require neither Celery nor a model API. Routes are `POST /api/research/reviews` and `GET /api/research/reviews/{id}`.

## Compare cycles or corrected versions

Open **Cycle comparisons** and select the left and right frozen dataset versions and cycles. You can compare different cycles in one dataset or the same cycle in different versions. Selecting the identical cycle and version on both sides is rejected. Leave the culture-day bounds empty to use the overlap of both recorded ranges, or select a range wholly within that overlap. Disjoint ranges are rejected. This aligns culture days, not calendar dates or equivalent pond conditions.

Weight differences use only days with an included weight on both sides. Changes and elapsed-day rates use the first and last of these matched days, so contributing endpoints always match. The requested window and actual contributing days are shown separately. Fewer than two matched weight days leaves change differences unavailable; one matched day can still show a recorded weight difference. Unmatched and excluded observations remain inspectable in the side evidence. No interpolation fills gaps. All differences are **right minus left**, without ranking biological performance.

Feed differences require both versions to declare daily entries and include a value on every day of the same requested window. A genuine zero is valid; missing, excluded, cumulative or unknown entries withhold the comparison. A partial sum may still appear in its side review, explicitly labelled as partial. Unknown measurement histories remain unknown, and measured-only filtering can leave no eligible pairs.

Each comparison saves the original request, resolved window, matched values and source references, implementation provenance and links to its saved side reviews. Repeating the request on the same versions and implementation returns the same comparison. **Saved cycle comparisons** opens stored results; **Export cycle comparison** includes both complete side reviews. To inspect corrections, select the newly frozen version and create another comparison; previous results remain available. Calculations run locally in the API without Celery or model calls. Routes are `POST /api/research/comparisons` and `GET /api/research/comparisons/{id}`; the workspace response includes `comparisons`.

The owner authorized agents to review and assess the original A6/A8 data before building this feature. The [review artifact](research_examples/agent_cycle_reviews.json) and [independent evaluation](research_examples/agent_cycle_review_evaluation.json) preserve ten fixed tasks, independent original-CSV/Decimal checks, source references and limits. All tasks pass. Separate-agent review establishes technical correctness for those questions; personal time savings, improved farm choices and biological validity remain unassessed. The [development plan](DEVELOPMENT_PLAN.md) records this sole-user execution sequence.

### Descriptive baseline

The [A6/A8 baseline](research_examples/cycle_review_baseline.json) checks endpoint arithmetic independently using the original CSV strings and Decimal calculations. It preserves unknown weight history and omits feed normalization/totals because the existing source manifest does not confirm feed units or daily/cumulative meaning. These are recorded-series descriptions, not measurements of biological growth or improved owner decisions.

Run from the backend directory, choosing an unused output filename:

```bash
.venv/bin/python -m teramina.research.cycle_review_baseline \
  --manifest ../research_examples/farm_records_manifest.json \
  --output ../research_examples/cycle_review_baseline_repeat.json
```

The command does not modify the CSVs, use a database or call external services. Human preparation/review effort was not timed. The [development plan](DEVELOPMENT_PLAN.md) records the outstanding real-use comparison.

### Stage 1 cycle review verification on 18 October 2026

- Full backend suite: 743 tests pass; coverage 68.97%, above the 57% requirement. The focused review/research suite passes 60 checks, including a reproduced regression for counting measurement-status corrections in import previews.
- Full frontend suite: 242 tests pass with configured coverage thresholds. The 16 research UI tests pass again after the responsive chart adjustment. Type checking, lint, production build and bundle limits pass; Django system checks pass under the isolated test configuration.
- The [browser verification](research_examples/cycle_review_browser_verification.json) records upload, mapping, freeze, review calculations, measured-only filtering, status corrections, a new dataset version, historical-review reopening and unchanged JSON export. Inspected [desktop](research_examples/cycle_review_desktop.png) and [390-pixel mobile](research_examples/cycle_review_mobile.png) layouts have no page exceptions or global horizontal overflow. The browser uses the actual feature and HTTP API in a temporary local shell, test authentication and in-memory persistence; it does not verify production login or deployment.
- All ten independent A6/A8 baseline checks pass; implementation hashes identify the creation-time revision, which predates comparisons. Their recorded-series arithmetic does not establish biological growth, forecast validity, improved owner decisions or saved human effort.

### Comparison verification on 18 October 2026

- The [independent comparison baseline](research_examples/cycle_comparison_baseline.json) passes 564 original-CSV/Decimal checks across three cases, preserving unknown measurement history and unavailable feed comparisons. Days 1–32 yield a recorded change difference of 0.083127381 g, A8 minus A6; measured-only mode has insufficient evidence.
- The focused backend research/review/comparison suites pass 87 tests; frontend research suites pass 25 tests. Type checking, lint, build, bundle limits and isolated Django checks pass. Historical Stage 1 full-suite counts above are separate from this release.
- The [browser record](research_examples/cycle_comparison_browser_verification.json) preserves nine checks through the actual React feature and HTTP API: real-record overlap, filtering, idempotence, history, exact JSON download, sparse synthetic data and corrected-version comparisons. [Desktop](research_examples/cycle_comparison_desktop.png) and [mobile](research_examples/cycle_comparison_mobile.png) views have no page exceptions or global overflow. Local test authentication and an in-memory database do not verify live login, durable production storage, Google access or owner usefulness.

## Spreadsheet contract

Use one row per cycle and day, with a header row. Cycle IDs must be unique across your ponds and farms: for example, `farm-a/pond-2/2026-crop-1`. Multiple observations on the same cycle/day currently require aggregation in a separate research tab before import. Keep the original measurements separately.

| Field | Requirement and unit |
|---|---|
| `cycle_id` | Required stable identifier |
| `doc` | Required positive integer day of culture |
| `record_id` | Optional stable identifier; otherwise derived from cycle and day |
| `farm_id`, `pond_id` | Optional context identifiers |
| `observed_at` | Optional Excel date or ISO date/time; timezone applies to naive timestamps |
| `abw_g` | Average body weight, grams |
| `feed_given_kg` | Feed entries in kilograms; declare daily, cumulative or unknown meaning in the mapping |
| `biomass_kg` | Biomass, kilograms |
| `survival_rate` | Survival, percent from 0 to 100 |
| `do_mg_l` | Dissolved oxygen, milligrams per litre |
| `temperature_c` | Temperature, degrees Celsius |

At least one measurement column is required. Blank measurements remain missing; zeros remain zero. Numbers stored as text must match the chosen decimal separator and contain no thousands separators or unit text. The UI expects the units above. The API also accepts explicit positive multipliers through `mapping.scales`; for example, `{"abw_g": 1000}` converts kilogram values to grams.

Excel limits are 5 MB uploaded, 5 MB parsed cell data, 12 tabs, 5,000 rows including headers per tab, 32 columns and 160,000 cells in total. The importer preserves original files, values, formula text and source cells. It does not execute macros or formulas. Recalculate and save formula-bearing workbooks in your spreadsheet application, then acknowledge use of cached results. Missing cached results block import; acknowledged cached results carry a freshness warning.

Google Sheets reads A:AF from the named tab on demand, with the same row and parsed-size limits. Formula text and effective values come from one API request. Frozen datasets do not change when the source sheet changes; read and freeze again to create another version. This path never writes to the source spreadsheet.

## What the experiment measures

Forecast and configuration-RSI runs default to **recorded-series evaluation**, preserving exploratory analysis of historical data with uncertain measurement history. A low error in this mode means agreement with the recorded values; it may simply reproduce an interpolated or calculated series. It does not establish predictive accuracy against independent biological measurements.

Select **Use only measured history and targets** to exclude estimated, interpolated, calculated and unknown target values from both forecast history and scoring. The API field is `measured_only`; the direct command accepts `--measured-only`. Formula cells remain calculated even when labelled measured. Filtering can leave too few dated examples to run, in which case the run reports insufficiency. Import labels describe the source declaration, not independent verification of measurement quality. Synthetic datasets remain synthetic regardless of their cell labels.

New reports preserve each prediction's `measurement_status` and include `evaluation_evidence` with the mode, target-status counts by partition, history-status counts and the evidence limitation. History counts count appearances across prediction windows, not unique samples. Configuration-RSI counts describe the scoring examples in each group of cycle tasks. Older stored results are preserved and the UI identifies their absent status metadata. Changing the filter does not reset previously exposed cycle/day holdouts. Numerical gain flags refer only to the chosen evaluation mode; neither mode grants biological validation or operational promotion.

The engine predicts a measurement exactly `horizon` days after each eligible observation. It compares persistence with trailing and damped trends. It does not interpolate missing target days. Cycles with fewer than 12 available target observations are excluded; each development, selection and final-test partition must contain at least three examples in aggregate. Sparse records may need a shorter horizon or additional observations.

Within each cycle, chronological cutoffs at approximately 50% and 75% define development, selection and final test. Examples whose labels cross a partition boundary are removed. Each prediction uses only its history through the cutoff. Later rolling forecasts may use earlier test-period observations that would already be available at prediction time. This is a rolling-origin test, not an entirely unseen-cycle or cross-farm evaluation.

Candidates compete on selection MAE. The default acceptance rule requires a reduction greater than both 2% of the current champion's MAE and a numerical floor. The final test is evaluated after selection ends. A selected candidate can fail on that final test; the report preserves that outcome. No candidate automatically replaces an operational model.

Generations after the first propose configurations around the current champion and record parent hashes. The optional AI proposer receives only the parent configuration and aggregate development errors. It returns typed policy data, never executable Python. Model identifier, token usage, candidate configurations and response hashes are recorded. It can fail if the provider returns invalid output; local search remains available without a model API.

The UI allows up to five generations, four proposed candidates per generation and a 60-second experiment budget. The API permits up to eight candidates per generation and 300 seconds. Model calls have a bounded timeout and output-token limit with retries disabled. Worker task limits are 320 seconds soft and 340 seconds hard. These are per-run limits; aggregate account spending is not managed by this workspace.

Reports include MAE, RMSE, bias, test predictions and exploratory bands based on selection residuals. The bands do not carry a calibrated coverage guarantee. Correlated daily rows are not independent biological trials. Forecasting historical feed supply does not determine an optimal feeding intervention.

Repeated final-test cycle/day identities for the same measurement and owner are flagged as exposed, including after copying or extending a dataset. Stable cycle IDs are essential. This detection does not establish that data was never inspected outside the platform or prevent two simultaneous first runs from using the same holdout. All results remain research comparisons; formal claims need reserved, independently governed task sets.

## Run locally

Follow [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md) for the existing MongoDB, authentication and environment setup. The research workspace uses separate MongoEngine collections and requires no relational migration. MongoEngine creates its indexes through the normal document lifecycle.

Start the backend and frontend in separate terminals, and run a worker for queued experiments:

```bash
cd core-be-teramina-main
. .venv/bin/activate
python manage.py runserver
```

```bash
cd core-be-teramina-main
. .venv/bin/activate
celery -A teramina worker --loglevel=info
```

```bash
cd fe-teramina-main
yarn dev
```

Redis must be available at `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` (defaults: `redis://localhost:6379/0`). An unavailable queue leaves a recoverable failed run. Starting the worker and choosing **Retry failed or expired run** requeues it. A healthy running lease cannot be reclaimed. Cancellation fences the result write; an already dispatched provider request may still finish and incur its cost.

For a direct local execution against an existing owned snapshot, without Redis:

```bash
python manage.py run_research \
  --user-id OWNER_ID --snapshot-id SNAPSHOT_ID \
  --target abw_g --horizon 7 --generations 3
```

The command persists the run and prints its JSON report. API routes are registered under `/api/research`; their request schemas are available in `/api/docs`. Dataset and source access is scoped to the signed-in owner.

Optional integrations:

| Setting | Purpose |
|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to a Google service-account JSON file; share your spreadsheet with that account and enable Sheets API access |
| `ANTHROPIC_API_KEY` | Enables the AI candidate proposer |
| `RESEARCH_AGENT_MODEL` | Anthropic model identifier; default `claude-sonnet-4-6`, subject to account availability |

The research Sheets adapter requests the read-only Sheets scope. It currently uses a credential file path, not the existing application's inline credential JSON option. Capability indicators show configuration presence; a live provider request is still required to verify connectivity and access. Excel and deterministic search do not require these integrations.

Source-code hashes, Python/package versions, request settings and dataset hashes are captured when a run is created. Execution rejects changed code, environment or configured AI model rather than mislabelling the result. Restart the API and worker and create a new run after changing research code. Create a new run for changed request settings. Historical reproduction requires restoring the recorded code and environment; the service does not build an isolated historical environment automatically.

## Evaluation integrity and verification

The Mnemon offline evaluator now requires the trusted manifest's cases, rejects missing/duplicate/unknown/malformed cases and caller-supplied grading criteria, and requires separate source/tool traces for live-data questions. JSON and multiline JSONL submissions are supported. Its output explicitly states `offline_smoke_only`: keyword coverage and supplied trace structure are not proof of factual correctness or an independent live execution.

Verification performed during implementation:

- Full backend suite after code RSI: 632 tests passed, 68.08% coverage, including recursive lineage, protected evaluation, environment drift, request integrity and reused-holdout regressions.
- Final full frontend suite after code RSI: 235 tests across 39 files passed, including nine research UI tests. Coverage: 41.34% statements/lines, 66.06% branches and 49.72% functions, meeting configured thresholds. One intermediate run timed out in the existing commercial-admin test; its isolated retry and the final full run passed without a code change to that feature.
- Frontend type checking, lint, production build and bundle budget passed; Django checks passed under the isolated test configuration.
- Headless Chrome exercised the real research API and UI with a synthetic 120-day Excel workbook: upload, mapping, freeze, experiment and result inspection. No browser exceptions or global horizontal overflow at 390-pixel width. API persistence used an isolated in-memory test database and inline execution; this does not validate a live Redis worker or production login.
- The synthetic linear series produced baseline MAE 1.4 g and selected MAE approximately 0 g across 23 final-test examples. This verifies arithmetic and workflow, not biological predictive performance.

Live Google Sheets credentials, paid-model proposals, production queue recovery and scientific performance on your own data remain unverified. No owner observations were invented or mixed into the platform.

## Continue toward recursive improvement

The configuration-level recursive loop is now implemented; its mechanism, controls and operating steps are documented in [RSI_IMPLEMENTATION.md](RSI_IMPLEMENTATION.md). The next engineering stages remain those in the strategy. Add grounded dataset-question tasks, independently maintained numerical answer cases, and an evaluation runner that records tool access itself. Compare AI proposals against local search and a manual baseline at equal budgets. Introduce stronger aquaculture models when the observations support leakage-controlled comparisons.

Agent self-modification then needs disposable execution isolation, a protected evaluator, candidate diffs, lineage, rollback and fresh task families. A successor must improve research-task performance before being allowed to propose the next successor. This workspace supplies the input snapshots, run lifecycle and bounded comparison foundation; the new synthetic code mode adds executable source recursion within a limited MicroPython environment.
