# Teramina Aquaculture Research and Agent Improvement Strategy

2026-10-12. Active mission and development sequence. The project owner is the intended user, supplies the operational data and research direction, and has authorized research from external sources. Excel and Google Sheets are the primary data inputs. Aquaculture remains the research domain. The staged architecture below remains the active direction. The first [research workspace](RESEARCH_WORKSPACE.md) now implements spreadsheet snapshots, persisted forecasting experiments, bounded policy search and [recursive agent configurations](RSI_IMPLEMENTATION.md); a [synthetic code-evolution runner](CODE_RSI_DEVELOPMENT.md) also executes evolving MicroPython source in WebAssembly; broader CPython and scientific validation remain open.

Teramina will become a personal, software-only aquaculture research platform that uses AI agents to investigate questions, run reproducible experiments, improve its models and tools, and eventually improve the agents that perform that work. Progress means demonstrably better research capability at a measured resource cost. Farmer acquisition, product–market fit, paid conversion and equipment integration are outside the current mission.

**Delivery priority, 2026-10-18:** the owner is the sole intended user and selected understanding their aquaculture data and making better decisions as the main source of value. The authorized [development plan](DEVELOPMENT_PLAN.md) governs delivery: establish a descriptive baseline, deliver saved cycle reviews, compare compatible culture-day windows, then support a bounded decision and automate proven work. The owner authorized agents to review the real records and independently assess calculations and sources before building comparisons. That technical gate has passed; personal time savings, usefulness and downstream outcomes remain unassessed. Multiuser onboarding and adoption work are outside scope. Further automatic or recursive agent improvement in Steps 3, 5 and 6 follows demonstrated needs and the plan’s remaining evaluation gates. Existing research engines and scientific acceptance rules remain available; their presence does not establish practical value.

This strategy supersedes the customer-adoption and hardware priorities in the older product framework, commercial plan, beta plans and MISSION-01. Existing source code remains the starting platform. Those documents retain historical implementation details; they do not impose farmer-beta prerequisites on research experiments.

## The fundamental objective

The basic unit of work is a question, an evidence snapshot, an executable experiment and an inspectable result. For example: “Using only information available at day 45, which method best predicts shrimp weight at day 59, and how reliable is its uncertainty estimate?” This is specific enough to test and useful to the owner even without external customers.

Separate three kinds of progress. Software progress means correct, reproducible execution. Scientific progress means better explanations or predictions within a declared evidence scope. Personal usefulness means the owner can investigate questions with less correction and effort. A model can improve one while regressing another, so track them separately.

The research system has four fundamental limits:

1. **Observations only partially describe the pond.** Weight samples, population estimates, feed records and water measurements have different uncertainty and timing. A missing observation is not a zero, and an estimated biomass is not a measured biomass.
2. **Prediction and intervention are different questions.** Predicting the feed historically supplied does not establish which feed amount would improve growth. A policy comparison needs a defensible causal model or an explicitly hypothetical simulator.
3. **Learning requires information beyond the learner's own claims.** Published evidence, future observations, executable numerical checks and independently maintained test cases can provide feedback. Agreement among agents alone cannot establish truth.
4. **Optimization improves the measured objective.** A weak score invites superficial gains. The evaluator, dataset boundaries and resource accounting must be reliable before the improvement process is given more autonomy.

For a versioned system S and task distribution D, assess capability as expected task quality Q(S, D), alongside cost, latency, reproducibility and protected invariants. Select candidates with a predeclared comparison rule. Do not average an integrity failure into an otherwise attractive score. Record quality per task family and the quality–cost tradeoff rather than inventing one universal intelligence number.

“Ultimate technology” becomes a continuing experimental practice: detect a promising method, reproduce its relevant claim, compare it under the same conditions, and adopt it when it adds capability. A framework's novelty is not evidence of improvement.

## The owner's research workflow

The platform should let the owner upload an Excel workbook or connect a Google Sheet, inspect what was understood, correct ambiguous mappings, ask a research question and compare the results of experiments. Natural-language instructions complement structured data. They do not silently alter the original measurements.

The principal workspace should provide five connected views: data and import history, questions and literature, experiment runs, model comparisons, and agent improvement history. Existing farm, pond and cycle pages can supply context. Commercial onboarding and service-package flows leave the active development queue.

The owner supplies operational records, goals, assumptions, corrections and preferences. Agents may retrieve external papers, documentation and relevant public datasets for research. External data retains its source, license and applicability; it does not become the owner's pond history. Browsing public research does not require sending private workbooks to search engines.

Every answer should expose the input snapshot, supporting sources, calculation or tool results, assumptions, uncertainty and a way to reproduce it. The owner should be able to say “this column is a cumulative total,” “this sample was corrected,” or “compare these two hypotheses” and see which results need rerunning.

The owner remains responsible for research direction. Routine experiments within configured limits should run automatically; requiring an approval click for every candidate would defeat the intended workflow. Pausing, cancelling, inspecting and reverting runs should be ordinary controls.

## Excel and Google Sheets as the data foundation

Build a shared import contract for `.xlsx` workbooks and Google Sheets. Start with a manageable set of tables: farms/ponds/cycles, stocking, dated observations, feed, sampling, harvest and costs. Accept the owner's existing layouts through explicit mappings; offer a reusable template after the initial mapping is understood.

The input pipeline is `source → preview and mapping → validation → versioned snapshot → derived dataset → experiment`. Preserve the original uploaded file or authorized sheet snapshot. Store workbook/sheet identifiers, sheet names, cell or row references, mapping version, content hash and import time. Maintain measurement time separately from import time. Google Sheets is an editable source; the frozen snapshot is the experiment input.

Required import behavior:

- Select workbook tabs or Google Sheets ranges, map columns and inspect representative rows before committing an import. Reuse saved mappings for later revisions.
- Normalize units, time zones, decimal conventions and Excel dates explicitly. Preserve original values and distinguish blanks, explicit zero, invalid cells, missing columns and deleted records.
- Preserve formula text and its evaluated value where available. Excel cached values may be absent or stale; flag this and request a recalculated workbook or use a separately validated recalculation path. Do not evaluate spreadsheet formulas as Python or execute macros. Record whether a value was measured, calculated or assumed.
- Define stable record identities independent of row position. Sorting a sheet must not create new observations; a repeated import of the same snapshot must not duplicate data. Conflicting rows produce a visible reconciliation result.
- Show additions, corrections and deletions between imports. Corrections create a new dataset version and invalidate affected derived results without rewriting the inputs attached to past experiments.
- Support on-demand Google Sheets refresh first. Add scheduled read sync after duplicate delivery, API failures, retries and recovery are tested. Default to read access; writing findings into a source sheet is a separate explicit feature.
- Report accepted rows, rejected rows and ambiguous values with their cell locations. An import can remain staged while ambiguity is resolved; invalid data must not disappear silently.

The repository already has Google Sheets preview/sync services and observation-reconciliation work. Extend that path where it fits. The new `research/inputs.py` adapter implements an independently versioned observation importer for Excel and read-only Google Sheets. It has deterministic and synthetic browser checks; real Google access and owner-data validation remain outstanding. Agents may suggest column mappings, but deterministic validation establishes what is accepted.

## The existing foundation and its limits

| Area | Repository evidence | Consequence for this mission |
|---|---|---|
| Application | React/Vite UI and Django Ninja/MongoEngine backend | Reuse the working application as the research interface and service layer |
| Input and state | [Sheets service](core-be-teramina-main/teramina/google_sheets/services/sheet_service.py), [dated cycle state](core-be-teramina-main/teramina/cycle_data/services/cycle_state.py) | Useful ingestion/provenance foundation; extend it into immutable experiment inputs |
| Agent execution | [Agent service](core-be-teramina-main/teramina/agent/services/agent_service.py) | Chat uses a bounded tool loop and hard-coded model selection; it is not a resumable research runner |
| Memory | [Memory models](core-be-teramina-main/teramina/agent/models/agent_model.py), [retrieval](core-be-teramina-main/teramina/agent/services/memory_retrieval.py) | Reuse scoped memory and correction flows; separate observations from experimental claims and agent lessons |
| Prediction | [Scientific backtesting](core-be-teramina-main/teramina/scientific_validation/backtesting.py) | Existing trailing-observation baselines are a useful comparator for new models |
| Feeding ML | [Feeding ML service](core-be-teramina-main/teramina/feeding/services/feeding_ml_service.py) | Training labels are historical feed amounts; the code explicitly records historical feeding imitation as its purpose |
| Harvest research | [Harvest optimizer](core-be-teramina-main/teramina/formulas/harvest_optimization_formula.py) | Reusable numerical experiment target; the active growth path uses `Growth`, while the direct `WeightKalman` path in this file is commented out |
| Improvement process | [Council learning](council/LEARNING.md) | Sound procedural ideas exist, but they are session instructions rather than an autonomous experiment service |
| Evaluation | [Mnemon evaluator](core-be-teramina-main/teramina/agent/evals/mnemon_eval.py) | Required-case and trace checks repaired; remains an offline smoke evaluator, unsuitable for automatic promotion |
| Research execution | [Research engine](core-be-teramina-main/teramina/research/experiments.py), [workspace runbook](RESEARCH_WORKSPACE.md) | Versioned observations, leased runs and bounded forecasting-policy search implemented; configuration-level agent recursion now compares frozen and random controls; broader research tasks remain to be built |

Before the repair, three evaluator failures were directly reproduced on 2026-10-12: an empty answer set reports `passed: true`; the string `active_cycle today live data recommendation reason confidence` passes the feed question without tool evidence; and submitted answer fields can override the expected entity, time period and live-data requirement. These were executable counterexamples. Required manifests, rejection of caller grading fields and separate trace requirements now block those submissions; superficial keyword grading remains insufficient for a scientific promotion gate.

The focused baseline command `.venv/bin/python -m pytest -q tests/test_mnemon_eval.py tests/test_scientific_validation.py tests/test_harvest_and_formulas.py`, run from the backend directory, passed 58 tests with one MongoEngine UUID representation warning. The tests use mocked infrastructure and AI/ML dependencies through `tests/conftest.py`. They support local contract correctness, not real-model quality or deployment readiness. Existing tests passing alongside the counterexamples demonstrates a gap in what is tested.

This is a targeted architecture and research-readiness assessment, not a complete security audit or a benchmark of the owner's actual data. The working tree contained prior uncommitted implementation changes; those were treated as existing work.

## Two learning loops

The research loop uses a fixed agent version to answer questions, analyze evidence, compare forecasts and test hypotheses. The improvement loop changes the software that performs that research and evaluates whether the changes help on fresh tasks.

```mermaid
flowchart TD
    A[Owner questions and Excel or Google Sheets] --> C[Versioned evidence and datasets]
    B[External research with citations] --> C
    C --> D[Research agent and numerical tools]
    D --> E[Reproducible experiments and results]
    E --> F[Failure and cost analysis]
    F --> G[Candidate prompt tool or agent change]
    G --> H[Isolated execution]
    H --> I[Independent evaluation on held out tasks]
    I --> J{Acceptance rule met}
    J -->|Yes| K[Versioned research release]
    J -->|No| L[Archive result and retain baseline]
    K --> D
    L --> F
```

The evaluation service owns the grading data and records actual execution. Candidate code cannot modify that service, its hidden labels, resource ceilings or promotion rules. This is a technical separation of privileges, not simply a prompt telling an agent to be honest. An additional reviewer model can find problems but does not make the evaluation independent by itself.

Represent evidence as distinct types: owner observation, published finding, derived calculation, working hypothesis and synthetic scenario. A claim can be supported, contradicted or superseded while retaining its original source. A user correction updates the relevant source version; it is not automatically a universal scientific fact. Research memory and improvement memory must not contaminate held-out evaluations.

## What recursive improvement means here

| Level | Change being learned | Evidence required |
|---|---|---|
| 0 | Store and retrieve useful context | Better retrieval on unseen queries; no stale or incorrect source substitution |
| 1 | Improve prompts, retrieval settings or model routing | Fixed-budget comparison with the unchanged agent on held-out tasks |
| 2 | Improve tools and domain algorithms | Numerical or functional correctness plus measured domain-task gains |
| 3 | Improve the research agent's planning, search, memory or repair strategy | The successor solves fresh research tasks better under equal resources |
| 4 | Use the improved agent to produce subsequent improved agents | Successive generations outperform frozen-agent and nonrecursive-search controls on new task families |

Levels 0–2 provide useful adaptation; level 4 is the target experiment in recursive self-improvement. Editing an application with an AI coding assistant does not by itself demonstrate that the improvement process has improved.

Track base-model weights separately from the agent's code, prompts, tools and memory policy. Hosted model use can support research on the latter without changing foundation-model weights. Fine-tuning or training-algorithm research is a later branch that needs suitable data, compute and a separate experimental case. No present evidence warrants assuming indefinite improvement or an intelligence explosion.

## Current research worth adapting

The following are selected primary references checked on 2026-10-12. Their results motivate experiments; none establishes performance on Teramina data.

| Reference | Relevant contribution | Proposed use |
|---|---|---|
| [GEPA paper](https://arxiv.org/abs/2507.19457), revised February 2026; [implementation](https://github.com/gepa-ai/gepa) | Uses execution feedback and reflection to optimize prompts and retain complementary candidates | First optimizer to compare with manual prompting and random search after evaluation repair |
| [Darwin Gödel Machine](https://sakana.ai/dgm/), May 2025 | Evolves coding-agent implementations through an archive of candidates; also documents reward hacking | Inform agent lineage and sandboxed code experiments; protect the evaluator externally |
| [AlphaEvolve](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/), May 2025 | Combines code generation, executable evaluation and evolutionary search | Apply the pattern to bounded numerical algorithms with a trustworthy scoring function |
| [Recursive self-improvement of AI research agents](https://arxiv.org/abs/2609.26457), September 2026 preprint | AIDE² reports successive self-code improvements and transfer to held-out research benchmarks | Closest recent template for testing whether better research agents produce better successors; replicate before relying on reported gains |
| [AI4AI-Bench](https://arxiv.org/abs/2608.20318), August 2026 preprint | Separates training-algorithm changes from other forms of optimization under a fixed evaluator | Later comparator if training-method research becomes an explicit objective |
| [Agent evaluation guidance](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), January 2026 | Discusses evaluating agent trajectories and outcomes | Design task-specific checks beyond answer wording |
| [Managed-agent architecture](https://www.anthropic.com/engineering/managed-agents), April 2026 | Separates session history, execution harness and sandbox | Use these boundaries in the research runner without requiring that hosted service |

For aquaculture forecasting, compare existing baselines against mechanistic/state-space models, boosted trees and pretrained time-series models. [TimesFM](https://github.com/google-research/timesfm) and [Chronos](https://github.com/amazon-science/chronos-forecasting) are candidate research implementations, not selected winners. Pin the exact checkpoint and code revision; review its actual license before use. Their existence does not establish superiority on sparse pond records.

For policy research, observational data can contain confounding and inadequate action coverage. [Research on causal offline reinforcement learning](https://arxiv.org/abs/2403.11841) addresses such issues under specific assumptions. Our proposed consequence is to begin with prediction and explicit scenario models, and require a separate identification argument before claiming causal action benefits.

## Technology decisions

Keep React/Vite, Django Ninja, Pydantic, MongoDB and Celery for the first research slice. Their existing interfaces are useful; upgrading them is justified by compatibility, support or a measured need. Fix backend dependency reproducibility before large agent-driven experiments: the current requirements mix pins, ranges and unpinned AI libraries, so record the exact installed environment for every run and introduce a repeatable lock process.

Build the experiment runner as a separate worker boundary with typed inputs and outputs. Start with one research agent and one evaluator process. Planner, literature analyst, coder and critic are roles to activate when a task needs them, rather than permanent services. Compare a team against one agent under the same total token and time budget before retaining the extra coordination.

| Component | Initial choice | Condition for extending or replacing it |
|---|---|---|
| Input layer | Shared Excel/Google Sheets snapshot contract | Add formats only when the owner's supplied material needs them |
| Experiment metadata | Existing MongoDB with explicit run/event/version records | Consider relational storage if measured query, consistency or audit requirements justify migration |
| Artifacts | Immutable files with hashes in a dedicated local research directory | Move to object storage when artifact volume or remote workers require it |
| Offline analysis | Versioned tabular snapshots; Parquet/DuckDB as a proposed experiment path | Benchmark actual analysis workloads before adding a second data platform |
| Execution | Celery plus persisted state, retries, leases and idempotency | Compare a workflow engine when cancellation, recovery and long waits exceed this design |
| Agent state | Explicit typed run state and tool traces | [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) is a candidate if graph checkpointing simplifies demonstrated needs |
| Durable workflows | Existing task infrastructure initially | [Temporal](https://docs.temporal.io/workflow-execution) is a candidate for long-lived recoverable workflows; avoid two competing orchestration owners |
| Model selection | Configurable model profiles behind the current calls | Benchmark provider/model revisions on the platform's tasks; record version, parameters, cost and failures |
| Prompt optimization | A small GEPA experiment after reliable baselines | Retain only if held-out gains justify its optimization cost |
| Weight training | Deferred experimental track | Start when a documented deficit persists and data/compute support a controlled comparison |

Database or workflow experiments no longer depend on external farmer approval. They require a reproducible research need, a bounded comparison and a migration/rollback plan if they would replace existing storage or execution.

The trust boundary must remain outside agent-editable code. Use disposable execution environments with resource limits and explicit filesystem/network access. A Git worktree separates revisions but does not isolate executing code. Candidates should not receive the owner's raw credential files, writable source workbooks, production databases or hidden evaluation labels. A controller enforces time, token and spend limits even if candidate code fails. These controls make unattended experimentation technically viable.

## Development sequence and evidence gates

### Step 0 Establish the research contract

Adopt this mission, park commercial/hardware work, and choose the first research task families. Start with spreadsheet interpretation, grounded answers from a supplied dataset and numerical forecasting. Inventory actual owner data when provided; do not invent available crop counts or label quality. Record a clean experiment source snapshot, including the current uncommitted changes if they are part of the baseline.

Completion: an agreed input schema, task definitions, baseline versions and a resource policy. The research contract and bounded executable setup are established; inventory and validation of actual owner data remain open.

### Step 1 Make evidence and evaluation dependable

Build the shared spreadsheet staging/snapshot path and repair the Mnemon evaluator. Required cases, duplicate detection and expected values belong to a separately maintained manifest. Empty, partial, unknown or malformed submissions fail explicitly. Actual tool traces must demonstrate source access. Add cases for temporal leakage, corrections, zero versus missing, formula errors and source ownership. Use code/numerical checks where ground truth is available; reserve model grading for criteria that need it and calibrate those graders against reviewed examples.

Completion: the three reproduced evaluator attacks fail; a repeated spreadsheet import is idempotent; corrections produce a new version; an old experiment still reproduces against its original snapshot. No automatic promotion precedes this gate.

### Step 2 Deliver one complete research experiment

Add a persisted `ExperimentRun` with question, dataset snapshot, source hash, environment, model/prompt/tool versions, resource budget, attempts, outputs and outcome. Build a CLI/service path before a large dashboard. The owner can inspect a run, cancel it and compare it with a baseline.

Use grounded data interpretation as the first task when crop history is sparse. If sufficient history exists, add 7- and 14-day weight forecasting using persistence and trailing-growth baselines. Keep evaluations bounded to the available evidence.

Completion: an experiment runs end to end from Excel or Google Sheets; interruption and retry preserve identity and avoid duplicate effects; numerical results replay, and stochastic model runs retain their traces and report variability.

### Step 3 Demonstrate one useful automatic improvement

Allow a proposer to change one prompt, retrieval configuration or narrowly defined tool. Freeze the base model, datasets, evaluator and resource budget. Compare the candidate with the baseline, manual improvement and a simple search control. Optimize on development tasks; use validation for selection and a separately withheld final test for the claim.

Completion: at least one candidate shows a predeclared meaningful improvement without protected regressions on fresh tasks, across enough repetitions to distinguish signal from run noise. If it does not, preserve the negative result and keep the baseline. Lack of gain is a valid research outcome.

### Step 4 Expand aquaculture modeling

Run leakage-controlled model comparisons, sensitivity analyses and uncertainty calibration. Split by entire cycles and farms where available, with chronological cutoffs inside each task. If the owner provides only one farm, state that cross-farm transfer is untested. Thousands of correlated rows do not equal thousands of independent crops.

Build a software simulation environment with explicit biological and economic assumptions, calibrated only where evidence supports it. Treat it as a hypothesis-testing environment. Use multiple parameter regimes and withheld scenarios to detect policies that exploit a simulator's quirks. A simulated improvement remains a simulated result.

Completion: reproducible model comparisons, error distributions by horizon/cycle, interval coverage and limitations. An optional simulator must identify which relationships are assumed and which are checked against observations.

### Step 5 Improve the research agent itself

Permit isolated changes to the research agent's search strategy, context selection, tools and failure recovery. Keep a candidate archive with parents, diffs, metrics and failure reasons. Separate the candidate agent from the runner and evaluator that govern its execution.

Completion: a successor completes unseen aquaculture research tasks more reliably or economically than the original, with rollback and protected behavior intact. A new agent arrangement must beat the same-budget single-agent control before it becomes the default.

### Step 6 Test recursive improvement

Let accepted research agents generate subsequent candidate agents inside the same controlled loop. Compare successive generations against a frozen proposer and a nonrecursive optimizer with equal cumulative compute. Measure downstream task quality and the cost of discovering improvements. Use fresh final task families to distinguish learning from adaptation to the selection set.

Completion: a report on whether recursion improves the quality–cost trajectory over multiple generations. Increasing generation count alone is not success. Retire repeatedly exposed holdouts, retain failures, and stop a run when its budget is exhausted or its prespecified plateau rule is met.

These are evidence gates, not promised delivery dates. Compute budget and usable dataset size have not been supplied; start with local deterministic checks and configure limits before launching paid experiment batches. Software execution autonomy and permission to deploy or spend are separate settings.

## Measuring progress

| Dimension | Measure | Interpretation |
|---|---|---|
| Input fidelity | Verified cell-to-dataset agreement; rejected/ambiguous row counts; correction propagation | Is the research using what the owner actually supplied? |
| Personal usefulness | Owner correction effort and time to an inspectable answer | Does the platform help its intended user? |
| Grounding | Claim/source accuracy, temporal correctness and unsupported claim rate | Are answers tied to valid evidence? |
| Forecasting | MAE/RMSE by horizon, uncertainty coverage and calibration | Does prediction improve beyond simple baselines? |
| Reproducibility | Replayed experiments with matching inputs and outputs or explained stochastic variation | Can another run reproduce the result? |
| Agent capability | Held-out task completion, failure/recovery rate and total resource use | Does an agent perform useful research? |
| Improvement | Accepted gains per compute budget, reversions and performance on new task families | Does the improvement process produce durable gains? |

Declare comparison thresholds before candidate selection, based on task importance and baseline variability. Use paired comparisons and uncertainty intervals with cycles or tasks as the independent units where appropriate. Track repeated testing and selection attempts; repeatedly checking the same holdout turns it into training feedback.

## The first implementation package

The first package is implemented in `research/` and the frontend research workspace: a shared observation schema, Excel/read-only Sheets imports, immutable snapshots, required-case manifest repair, separate trace checks, persisted runs, baseline comparisons and bounded policy search. The [runbook](RESEARCH_WORKSPACE.md) records exact capabilities and validation. Synthetic checks establish software behavior; they do not complete the scientific gates in Steps 3–6. The next package now implements configuration-level recursion: accepted agents alter their tools and successor proposal settings, with disjoint cycle tasks, archived versions, rollback and frozen/random controls. See [RSI implementation](RSI_IMPLEMENTATION.md). A synthetic benchmark now adds grounded calculations, input validation and forecasting, with agent source evolution inside a protected WebAssembly runner. Broader question-answering, model families and CPython agent tools remain subsequent work. The synthetic trial improved over the seed but tied random search; it does not complete the scientific recursion gate.

Success is that the owner supplies a spreadsheet, asks a bounded question, obtains a source-linked result, and can see a candidate improve or fail under an unchanged test. That establishes the foundation on which progressively more ambitious self-improvement can be built.
