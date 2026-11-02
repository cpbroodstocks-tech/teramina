# Recursive agent improvement

Teramina now runs bounded recursive improvement of a research agent's configuration. Open **Research → Agent improvement** at `/dashboard/research` to create a trial, inspect successor lineage, compare controls and continue from a saved version. The owner supplies the Excel or Google Sheets observations through the existing frozen-dataset workflow.

The agent evolves a portfolio of forecasting tools, the mutation steps and search preference it uses when generating successors, and the proposal instruction used by the optional AI proposer. An accepted successor becomes the proposer for the next generation. The interpreter, numerical evaluator, input boundaries and resource policy are maintained outside that genome.

This is configuration-level RSI for a narrow aquaculture research task. A separate [code-evolution mode](CODE_RSI_DEVELOPMENT.md) now executes MicroPython source artifacts in WebAssembly on synthetic research tasks. Full CPython tools, foundation-model weight training and broader research-task learning remain future stages. The implemented loop can produce a negative result; completing generations does not establish a recursion advantage.

## The recursive mechanism

Let an agent version be `A = (forecast portfolio, mutation settings, successor instruction)`. Given development feedback `F`, that agent proposes successor versions through `T(A, F)`. The protected controller selects a successor only when it passes the declared selection gate. The next generation uses `T(A_next, F_next)`, including the successor's own mutation settings or AI proposal instruction.

This changes the mechanism that generates subsequent versions, as well as the tools each agent uses to solve a task. The earlier forecast-policy experiment changes an individual forecasting configuration; the RSI trial evaluates agents that select from four tools and can alter their own successor-generation settings.

The local proposer uses the parent's window step, damping step and short/long-history preference to mutate its tools and mutation settings. It preserves the textual instruction. The optional Anthropic proposer receives that instruction as part of its system prompt and can propose a changed instruction for the next accepted agent. It receives development summaries and selected tool configurations, without source workbook rows, cycle identifiers or selection/final labels.

The design uses an archive and empirical successor evaluation informed by the [Darwin Gödel Machine research](https://sakana.ai/dgm/), while retaining a typed configuration boundary. DGM's reported code-rewriting results do not establish efficacy for this implementation. Evaluation outputs are computed by the controller rather than supplied by the candidate, following the distinction between agent behavior and grading in [Anthropic's evaluation guidance](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents).

## Task definition and evidence boundary

One task is forecasting a specified measurement at a fixed horizon within one aquaculture cycle. Each agent evaluates its four forecasting tools on chronological training examples and selects the tool with the lowest training MAE. The evaluator then scores that choice on later examples. Predictions use only observations available at their forecast cutoff.

Cycles are assigned to three disjoint sets using a seeded hash of their stable IDs:

| Set | Use |
|---|---|
| Development cycles | Feedback for proposing successors |
| Selection cycles | Controller comparison and acceptance |
| Final-test cycles | End-of-trial comparison after all successor generation stops |

At least six eligible cycles are required, allowing at least two in each set. Each cycle must support the existing purged chronological splits, with at least three examples per inner partition. A single cycle cannot establish transfer to unseen cycles and is rejected before queueing an RSI trial. Cycles with inadequate observations are excluded with recorded reasons. Reordering spreadsheet rows preserves the task assignment.

Loss is MAE divided by the mean absolute training-period measurement, with a small numerical floor, then averaged equally across cycles. This prevents a long cycle from dominating merely because it contains more correlated rows. It is a numerical research objective, not an aquaculture welfare or intervention objective. Forecasting recorded feed supply does not identify an optimal feeding policy.

The default selection gate requires more than a 2% reduction in mean loss and no individual selection-task regression greater than 5% of that task's incumbent loss, subject to numerical floors. These thresholds are declared in the request and cannot be changed by a candidate genome. Selection feedback is adaptively reused; the final test stays outside the improvement loop.

## Matched comparisons and result claims

Every trial runs three arms:

1. **Recursive successors:** the current accepted agent proposes the next generation.
2. **Frozen proposer:** the original agent keeps proposing; accepted task-solving versions never replace that proposer.
3. **Random search:** a seeded, nonrecursive search samples the same configuration grammar.

All arms receive the same candidate slots and policy-evaluation slots per generation. Duplicate configurations still consume a slot and are recorded as duplicates. The controller stops all arms together after the recursive arm reaches its plateau rule or generation limit. The default plateau is two consecutive generations without an accepted recursive successor.

Provider tokens and wall time are reported separately. The comparison matches evaluation slots, not exact total compute or spend. Random search uses no model proposals; recursive and frozen AI proposal prompts may have different lengths. Formal resource-efficiency claims need additional replicated comparisons with stricter accounting.

The report marks `recursion_advantage_observed` only when the recursive agent improves over the seed under the final-task regression gate, strictly beats both controls and uses final observations not previously evaluated in the platform. A single flagged trial remains exploratory: there is no confidence interval or repeated-trial significance test. Entire cycles are withheld, but cross-farm transfer is not claimed.

Repeated cycle/day/measurement final observations are checked across both ordinary forecast experiments and RSI runs. Reusing, renaming or continuing from the same dataset marks the trial exploratory. Stable IDs are required; this check cannot detect previous analysis outside the platform or prevent simultaneous first trials from sharing final observations.

## Version archive and rollback

Each seed and evaluated successor is saved in `research_agent_versions`, with owner, source run, genome hash, parent hash, generation, comparison arm, exact genome, configuration changes, selection metrics and decision. The full run report also retains the candidate archive, trajectory, task partition and final predictions. Progress events include execution attempt numbers.

The workspace offers seed and accepted recursive versions from completed runs. Choose one as **Starting agent version** to continue the research lineage. Choose an ancestor or **Original agent · start or reset** to roll back. This creates a new run; historical runs and genomes remain available. **Export starting agent configuration** exposes the exact artifact before reuse. Candidates from failed or incomplete runs cannot seed another run.

An accepted version is accepted for research selection. It does not automatically replace the existing operational assistant or a deployed prediction model. A seed's ownership and genome hash are verified before reuse. Queued execution also verifies the dataset, request settings, loaded code, current files, package environment and configured model. Restart the API and worker after changing research code, then create a new run.

## Execution and resource limits

Use the existing Redis/Celery worker described in [RESEARCH_WORKSPACE.md](RESEARCH_WORKSPACE.md). The UI defaults are three candidates per arm per generation, up to five generations, 120 seconds per execution attempt, a 2,048-token output cap per AI proposal and 32,000 total proposal tokens per run. The API supports bounded overrides up to four candidates per arm, 300 seconds, 4,096 output tokens and 100,000 total tokens.

Before an AI generation call, the controller uses the provider's [token-counting API](https://platform.claude.com/docs/en/api/python/messages/count_tokens), checks the remaining budget and persists an input-plus-maximum-output reservation. Actual usage settles that reservation when a response arrives, including malformed responses. Unsettled reservations survive timeouts, cancellation and retry. Token counting is a provider estimate; an unexpected usage excess stops further calls. This is not an account-wide monetary spending cap.

Task cancellation fences result publication. Paid requests already dispatched may still finish. Failed or expired runs can be retried without clearing their provider ledger. A retry restarts the bounded search against the same input and retains earlier version artifacts and progress, rather than resuming at an exact instruction. Cancellation and retry do not change the evaluator or resource settings. Time limits are per attempt; token reservations accumulate across attempts.

For execution without a queue:

```bash
cd core-be-teramina-main
. .venv/bin/activate
python manage.py run_research --rsi \
  --user-id OWNER_ID --snapshot-id SNAPSHOT_ID \
  --target abw_g --horizon 7 --generations 3
```

Add `--seed-agent-id VERSION_ID` for continuation or rollback, or `--proposer anthropic` for AI successor generation. Configure `ANTHROPIC_API_KEY` and `RESEARCH_AGENT_MODEL` for the latter. The local proposer needs no paid API. API endpoints are `POST /api/research/rsi` and `GET /api/research/agents/{version_id}`; the existing run detail, cancellation and retry endpoints handle both run types.

## Verification and first outcome

The full backend suite after adding code mode passed 632 tests with 68.08% coverage. The full frontend suite passed 235 tests across 39 files and met its coverage thresholds. Type checking, lint, production build, bundle budget and isolated Django checks passed. A focused rerun of the eight research UI tests passed after consolidating tables and measurement labels. After adding code mode, the JavaScript bundle totals 3,146,894 bytes against the revised 3.1 MiB allowance.

Backend tests verify whole-cycle separation, temporal boundaries, successor-to-proposer recursion, frozen controls, protected regressions, matched slots, deterministic replay, plateau termination, schema rejection of code/grading/budget overrides, owner scoping, version tampering, stale worker rejection, cancellation, token reservations and failed-response cost recording. Frontend tests cover saved-version continuation, reset, matched-result display, insufficient-cycle errors and cancellation.

A local Chrome test uploaded a synthetic nine-cycle Excel workbook, froze 900 observations, ran three generations, inspected the final comparison and continued from an accepted version. It used an isolated in-memory database and inline task execution. Desktop and 390-pixel layouts had no browser exceptions or global horizontal overflow. This does not verify production authentication, a live Redis worker or paid-model quality.

The synthetic series was `weight = 2 + 0.04 × day + 0.002 × day²`, copied across nine labelled fixture cycles. Those replicas are software test fixtures, not nine independent biological trials. At a seven-day horizon, mean normalized final loss was approximately 0.024582 for the seed, 0.015803 for recursion, 0.019315 for the frozen proposer and 0.015803 for random search. Each search arm used nine candidate slots and 180 policy evaluations. The recursive agent improved on the seed and tied random search, so the trial correctly records no established recursion advantage. The [synthetic smoke result](research_examples/rsi_smoke_result.json) includes accepted lineage, exact agent configurations, partition, request and environment/code hashes.

Validate on owner-supplied cycles, repeat across independent datasets and compare AI proposals with local controls before claiming durable research gains. The new code-evolution mode supplies an isolated MicroPython runner and protected synthetic benchmark. Broader CPython research tools and biological validation remain subsequent work.
