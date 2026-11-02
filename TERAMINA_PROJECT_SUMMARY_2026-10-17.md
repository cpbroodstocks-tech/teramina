# Teramina project summary

Reviewed 17 October 2026. Latest dated research results: 17 October 2026.

Teramina is a personal aquaculture research platform built on an existing shrimp-farming application. Its intended workflow is to turn the owner's Excel or Google Sheets records and research questions into versioned evidence, reproducible experiments and inspectable comparisons. Farmer acquisition, commercial validation and hardware integration are outside the active mission, as defined in the [research strategy](TERAMINA_RESEARCH_STRATEGY.md).

The project now has a working research workspace, controlled forecasting experiments, agent-configuration trials, sandboxed agent-code trials and a sequence of simulation-based learning studies. The latest controlled candidate improved rejection of unfamiliar mechanisms but slowed known cases, so the active baseline remains selected. Robust cumulative learning, a recursive-improvement advantage and biological validity remain open research goals.

GitHub `main` and local committed HEAD both point to `6800b31`, dated 8 September 2026. The newer research implementation, tests, documentation and experimental artifacts are present as uncommitted local work. Reviewing only the commit history would miss the current research platform.

The architecture reuses React/Vite for the interface, Django Ninja for the API, MongoEngine/MongoDB for application and research records, and Celery/Redis for queued execution. TanStack Query and Zustand manage frontend server and client state. Existing Firebase login is exchanged for application session tokens.

```mermaid
flowchart TD
    A[Owner spreadsheets and questions] --> B[React research workspace]
    B --> C[Django Ninja research API]
    C --> D[(MongoDB sources snapshots runs and lineage)]
    C --> E[Celery experiment worker]
    E --> F[Forecast and configuration trials]
    E --> G[MicroPython code trials in WebAssembly]
    E --> D
    F --> H[Inspectable comparisons and reports]
    G --> H
    I[Standalone simulation and learning commands] --> J[Manifests evidence journals and results]
    J --> H
```

The project has several distinct capabilities:

| Part | Present implementation | Practical boundary |
|---|---|---|
| Farm application | Farms, ponds, cycles, observations, feeding, harvest, water quality, costs, forecasts, benchmarking and P&L reporting | Supplies domain context and existing calculations; each model still needs an appropriate evidence base |
| Mnemon assistant | Bounded chat/tool execution, scoped memory, corrections, alerts, tasks, follow-ups and timelines | Its chat loop is separate from the persisted research runner; its offline evaluator remains a smoke check |
| Research evidence | Excel upload and on-demand read-only Sheets import, mapping previews, validation, original source preservation, cell references and frozen dataset versions | Supports a defined observation schema; multiple observations per cycle/day require prior aggregation |
| Forecast experiments | Persisted runs, leases, cancellation, retry, source/environment provenance, chronological comparisons and JSON exports | Compares persistence, trailing trends and damped trends; a free-form question does not generate arbitrary analysis |
| Agent improvement | Forecast-tool portfolios and successor settings can evolve; MicroPython `solve` and `propose` source can execute in WebAssembly, with lineage and frozen/random controls | Configuration trials need at least six eligible cycles. Code trials use synthetic tasks and a limited runtime; accepted artifacts do not automatically replace operational code |
| Simulation and learning | Hidden-world experiments, an audited adapter to existing farm formulas, evidence archives, memory-transfer comparisons and temporal checks | The latest studies are standalone commands, outside the workspace UI |
| Commercial features | Content, advisory, billing and administration remain in the application | This development track is parked under the current research mission |

The UI entry point is `/dashboard/research`; `/dashboard` now redirects there. The [workspace runbook](RESEARCH_WORKSPACE.md) explains imports, forecast experiments and local operation. [Configuration recursion](RSI_IMPLEMENTATION.md) and [code evolution](CODE_RSI_DEVELOPMENT.md) have separate operating guides. Autonomous literature retrieval, general dataset-question answering, arbitrary scientific CPython tools and foundation-model weight training remain later stages.

Recent experiments establish a more precise research position:

| Experiment | Recorded finding | Current decision |
|---|---|---|
| Configuration recursion, 12 October | Beat the seed agent on the synthetic fixture, but did not beat the controls | Recursive mechanism exercised; no recursion advantage established |
| Code recursion, 12 October | The selected recursive source regressed on final tasks; random search had lower final loss | Preserve the negative result; no operational promotion |
| Toy artificial worlds, 12 October | The tested memory prior increased familiar error by 13.4% and shifted error by 45.4% against active selection without memory | Retain as a falsification and memory-transfer baseline |
| Existing farm-model worlds, 12 October | Familiar error fell 19.6%, but shifted error rose 12.6%; about 98% of the familiar gain occurred before collecting new evidence | Useful prior weighting within the matching distribution; broader transfer gate failed |
| Cumulative learning, 12 October | Learned memory improved paired queries by 27.54% against the same strategy without memory, yet familiar error remained 196.85% higher than the active baseline | Transfer gate failed; retain the active baseline |
| Temporal checks with bounded memory, 13 October | Familiar error rose 66.06% and shifted error rose 43.42% against the active baseline; investigations slowed | Prediction/safety and speed gates failed; retain the active baseline |
| Confidence-triggered checks with retries, 17 October | Novel rejection rose from 81/96 to 95/96; familiar/shifted queries to accuracy increased by 0.03125/0.125 | Transfer and novelty diagnostic gates failed; retain the active baseline |

The 13 October temporal study used fresh reserved scenarios, eight independent curricula and 288 evaluation worlds. Its negative result limits this particular selection rule and memory mechanism. It does not establish that temporal checks or memory generally fail. The diagnostics suggest that selecting experiments to distinguish known explanations can miss changes that invalidate the whole explanation library, especially when measurements are missing or the selected conditions suppress the response. See [the temporal study](TEMPORAL_LEARNING.md), [the cumulative study](CUMULATIVE_LEARNING.md) and their linked machine reports for the declared comparisons.

The [17 October follow-up](SENSITIVITY_LEARNING.md) tested that diagnosis with five controls on 324 new synthetic scenarios. It kept the inference rules and original transfer gate, and declared a separate novelty diagnostic before running. The candidate increased reserved novel rejection by 14.58 percentage points, with a paired 95% interval of 8.33–21.88 points. It still failed the cost criterion. The [pre-change research checkpoint](research_examples/checkpoints/before_sensitivity_2026-10-17.json) preserves 114 source and evidence files, and the [artifact audit](research_examples/sensitivity_verification.json) records the integrity checks.

The admitted simulator calls the repository's actual growth, population, biomass and feeding stack. Its growth path adds a prescribed 0.15 g/day; survival and harvest changes are supplied scenarios. Feed outputs are recommendations under those assumptions, without a modeled biological response to feeding. The [model audit](FARM_MODEL_SIMULATION.md) admits a restricted numerical domain and excludes other paths requiring separate review. Identifying these supplied calculation families does not establish discovery of pond biology.

The real-record review covers two owner-confirmed files, A6 and A8, containing 68 early-cycle daily rows. Measured versus interpolated weight provenance remains unknown. Neither tested growth baseline won uniformly; 61 of 68 weights fall below the feeding table's 2 g minimum, and NH3 is absent. These records support a qualified retrospective check, while biological validation remains unresolved. The reviewed files alone also fall short of the six-cycle requirement for configuration trials. See the [record-review report](research_examples/farm_records_review.json).

Against the strategy's evidence gates, the bounded import and experiment foundation is implemented, while live integration checks and a dependable general research evaluator remain incomplete. More advanced agent-improvement mechanisms also exist, but the current experiments have not completed the gates for useful transferable improvement or recursive advantage. Engineering capability has progressed further than the scientific evidence.

The next priorities follow from those results:

1. **Checkpoint the current research baseline.** Preserve code, tests and experimental artifacts together in source control, and make the backend dependency environment reproducible. Existing source and package provenance should be sufficient to restore a past experiment.
2. **Demonstrate one useful research task on identifiable evidence.** Complete a bounded owner workflow with source-linked calculations or forecasts, explicit observation provenance and independently checked answers. Verify the live Sheets and worker paths when exercising those integrations.
3. **Resolve the measured quality and query-cost tradeoff.** The new checks improve novelty rejection but miss the speed requirement. A future candidate needs to preserve that benefit while meeting the declared constraints on fresh cases. Previously inspected reserved scenarios remain development evidence. Synthetic development can continue without new uploads.
4. **Expand autonomy after measured gains.** Require improvements across the declared task and safety measures, retain rejected candidates and exposed-holdout history, and compare discovery cost with frozen and simple-search controls before broadening agent execution.

Recent local hardening also covers access/refresh token purpose and rotation, frontend renewal behavior, feeding authorization, observation provenance and Sheets reconciliation. The [September technical review](TERAMINA_TECHNICAL_REVIEW_2026-09-27.md) remains a historical issue inventory; its individual findings need comparison with the current fixes before being treated as current defects. Production integration and scientific performance require evidence beyond mocked service tests.

Fresh verification on 17 October produced these results:

| Check | Result |
|---|---|
| Full backend suite with coverage | 718 tests passed; 68.92% coverage against the 57% requirement |
| Full frontend suite with coverage, one test worker | 235 tests across 39 files passed; statements/lines 41.34%, branches 66.06%, functions 49.72%; all configured coverage thresholds met |
| Frontend lint and TypeScript checking | Passed |
| Production build and bundle limits | Passed; 3,146,894 JavaScript bytes total, 464,628 bytes in the largest chunk |
| Archived simulation evidence | Eight reports passed manifest, embedded-source and evidence-journal hash checks; the newest study also passed budget, paired-measurement and seed-disjointness audits |

An initial concurrent frontend run passed 234 tests and timed out in the previously documented commercial-admin test. That file passed in isolation, and the complete coverage suite then passed with `yarn test:coverage --maxWorkers=1`. These checks establish local software behavior. The recorded research validation still leaves live Google Sheets access, paid-model proposals and production Redis recovery open.

For orientation, start with this summary and the [research strategy](TERAMINA_RESEARCH_STRATEGY.md), then use the [workspace runbook](RESEARCH_WORKSPACE.md) for the application and [signal-strength study](SENSITIVITY_LEARNING.md) for the latest research result. The older commercial and farmer-beta plans retain implementation history; the research strategy governs active priorities.
