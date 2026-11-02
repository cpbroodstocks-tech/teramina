# Teramina Cybernetic Product Framework

**Historical direction, superseded 2026-10-12.** The active mission is the owner's software-only aquaculture research platform, using Excel/Google Sheets inputs and progressively self-improving AI agents. See [the research strategy](TERAMINA_RESEARCH_STRATEGY.md). Customer adoption, commercial validation and connected-equipment work below are parked. Evidence, uncertainty and feedback concepts remain useful research references; the earlier delivery priorities are not active requirements.

## Purpose

**Working product definition:** Teramina runs a shrimp farm's daily operating loop: it observes pond conditions, decides the next step, dispatches work, verifies execution, checks the response, and keeps the owner informed.

**Selected direction, 2026-10-02:** The customer is a commercial grow-out farm, with the owner buying. The project owner requested AI automation without routine human review or approval, including control of connected feeders, aerators and other farm equipment. Teramina therefore owns the daily process; the manager supervises exceptions and coordinates physical resources. This supersedes the manager-led daily review concept. Customer demand, delivery economics, and crop benefit still require field evidence.

This is the target product contract, not a claim that autonomous operation is already implemented. The [MISSION-01 validation brief](council/work/MISSION-01.md) defines the first delivery slice and evidence required. Existing engineering plans support this direction under the [current architecture boundary](SECOND_BRAIN_ARCHITECTURE_DECISION.md).

## Customer And Value

Start with a reachable commercial grow-out farm with an active crop, usable records, and a means to execute physical work and return evidence. Indonesia remains the initial geographic hypothesis. Farm size alone does not establish fit.

| Participant | Responsibility in the intended product | Value to validate |
|---|---|---|
| Owner / buyer | Set objectives, operating scope and limits; inspect results and change the mandate when needed | Less routine coordination, clear unresolved exceptions, and a reason to continue paying |
| AI operator | Run evidence collection, assessment, decisions, dispatch, follow-up and reporting | Complete eligible operating cycles without someone prompting, approving or repairing each step |
| Manager | Maintain resource availability, handle exceptions and override or pause when needed | Fewer routine decisions and reminders to administer |
| Field worker or connected equipment | Execute physical work and return execution evidence | Clear, feasible instructions and an accurate record of completion |

One person can hold several human roles. These operating roles do not imply that team permissions or device integrations already exist. Each executor must have an authorized identity and a defined farm scope.

The buyer's recurring job is:

> Keep the farm's daily operating work moving, show me what happened and what remains unresolved, and involve me only when the configured process cannot handle an exception.

The first offer to test is autonomous daily operations for an agreed set of ponds and eligible actions. Define the service scope, support availability, data sources, execution channels, fees and continuation date before a paid trial. Track setup effort and recurring human service cost separately. Hatchery, investor and supplier engagements retain separate scopes.

## Core Workflow: Observe, Decide, Execute, Verify

The process starts from new evidence, a scheduled evaluation, or a due follow-up. Opening a dashboard or starting a chat is not required. **Today** becomes the view of what the AI is doing, what it completed, and which exceptions remain.

```mermaid
flowchart LR
    A[New evidence or scheduled trigger] --> B[Build dated pond state]
    B --> C[AI selects next step]
    C --> D{Executable within operating policy?}
    D -->|Yes| E[Dispatch once to executor]
    E --> F[Obtain execution evidence]
    F --> G[Recheck pond response]
    G --> B
    D -->|Missing evidence| H[Acquire evidence and schedule retry]
    H --> B
    D -->|Unsupported or outside limits| I[Apply defined fallback and record exception]
    F -->|Failed or uncertain| I
```

| Stage | Autonomous responsibility | Evidence of completion |
|---|---|---|
| Observe | Import available records, request missing measurements and retain original timestamps | Source identity, observation time, freshness and data-quality state |
| Assess | Build pond state and identify changes, outstanding work and uncertainty | Dated input snapshot and source revision |
| Decide | Choose to continue, gather evidence or execute an eligible action | Structured decision, reason, expected result and policy version |
| Execute | Dispatch to a capable worker, service or device without a per-action approval prompt | Stable operation identifier, executor, command and dispatch time |
| Verify execution | Obtain an actual execution report or device acknowledgement; reconcile uncertain attempts | Execution status and time, separate from message delivery |
| Recheck | Obtain later observations and evaluate the expected response | New evidence, interpretation and a next step or closure |
| Report and remember | Update Today, timeline and owner summary automatically | Traceable decision history; observations and interpretations remain distinguishable |

A decision to continue is a valid autonomous result with a next evaluation time. The system should not generate interventions merely to demonstrate activity. Missing evidence initiates evidence acquisition; it does not justify filling a measurement with an AI guess.

### Operating Mandate

Autonomy needs an explicit operating mandate: participating farm/cycles, objectives, eligible action types, required evidence, parameter bounds, available executors, recheck timing, retry limits and fallback behavior. Configuration establishes standing authority. Routine decisions inside it run automatically without an approval queue.

AI interprets context and selects among eligible actions. Deterministic application checks enforce identity, evidence requirements, allowed parameters, resource availability and duplicate prevention before dispatch. An AI-generated confidence statement cannot grant additional authority or make an unsupported action executable.

An out-of-scope action enters a defined fallback: obtain more evidence, reschedule, continue only where that continuation is explicitly permitted, or hold the affected operation and surface an exception. Holding a new command must not silently turn off existing equipment. Exceptions can notify a manager without requiring human review of every normal cycle. Independent pond workflows can continue.

The owner can change limits, pause automation, or override a decision. The AI does not silently widen its own permissions or rewrite its operating limits from an outcome memory. These controls operate at the mandate and exception level rather than as repeated approvals.

### Digital And Physical Execution

Digital work can be automated through application services: ingesting records, calculating state, recording decisions, creating work orders, scheduling rechecks, evaluating incoming evidence and producing summaries.

Physical execution requires a real executor. With staff execution, AI can decide and dispatch work automatically; a worker's report supplies evidence of what happened rather than permission to make the decision. With connected equipment, a command adapter, acknowledgement and subsequent telemetry are needed. Sending an instruction never establishes that feed was dispensed, aeration changed, or a measurement was taken.

Connected equipment is the selected execution target. Staff execution can bridge a capability gap, but such work must be reported as partially automated. The inspected repository has monitoring and workflow infrastructure but no established feeder/aerator command integration. The project owner confirmed that no equipment has been selected. Start with a device-independent contract and simulator; choose brands, models, sensor coverage, APIs and gateways against that contract later. Fully unattended operation of an action requires both its measurements and its physical execution to be connected.

Each device action needs a concrete contract: device identity and pond mapping, supported command and units, allowed range and cumulative limits, command expiry, acknowledgement, actual execution feedback, observation needed afterwards, and a device-specific fallback. A feeder's cumulative delivery and an aerator's operating state have different meanings; a generic “done” flag cannot verify both.

Use the AI service to choose operating actions and a deterministic controller to enforce the equipment contract. Required local interlocks, watchdog behavior and operation during cloud/network loss must be established with the selected controller. Do not assume that switching every device off is a suitable fallback. Unknown execution must be reconciled from device state or counters before a repeat command. Physical effects cannot generally be rolled back by reverting a database row.

Only one active command authority may control a device at a time. It must reject stale commands, respect a local/manual override, and enforce ordering when a plan is superseded. Online learning may update contextual estimates, but automatic policy/model promotion needs separate replay and acceptance checks; a deployed model must not rewrite its own equipment limits.

### Decision, Execution And Outcome Records

Keep one traceable sequence: trigger → evidence snapshot → decision → policy check → dispatch → execution evidence → recheck → interpretation. Persist progress so a restart resumes unfinished work. Retries reuse the same operation identity; an uncertain device response requires reconciliation before repeating a potentially completed action.

Corrections create a new assessment while preserving what earlier decisions relied on. A dispatched task is not completed work; completed work is not evidence of biological improvement. Inconclusive responses stay unresolved. A failed action can produce useful information, but must not be counted as a successful intervention.

AI may automatically retain evidence-backed observations and labeled interpretations. It must not turn its own generated narrative into a verified farm fact. Outcomes can inform later assessments; changing a decision policy requires a separate evaluated version with rollback, rather than unconstrained self-modification during a crop.

## First Delivery Slice And Existing Foundation

Start with an automatic pond assessment and missing-observation follow-up. From a new record or scheduled trigger, the system builds dated state, records a structured decision, creates one eligible measurement task when needed, schedules a recheck and reevaluates when evidence arrives. The owner receives a status summary. None of these routine transitions requires a review or approval click.

This slice establishes autonomous coordination on the path to equipment control. In parallel, implement a simulated device executor for the same command contract. Then integrate one selected physical device and verify telemetry, commands, execution feedback, loss of connectivity and override behavior before enabling its live automatic loop. Enabling physical interventions requires a specified action contract and an execution channel; a generic chatbot tool call is not that contract. Feed review is a candidate subsequent action domain because supporting records and calculations already exist, but current experimental formulas do not establish a validated autonomous feeding policy.

| Existing capability | Contribution and remaining work |
|---|---|
| Sheets sync and dated cycle state | Input foundation; use a consistent freshness/source contract for every autonomous evaluation |
| Scheduled monitoring and summaries | Triggers already exist; current alert generation is not a complete execution loop |
| Control-loop records and tasks | Reuse evidence, next checks and outcomes; add explicit run, dispatch and execution semantics |
| Mnemon | Reuse scoped retrieval and tools within a background process; typed decisions must be checked before execution |
| Today and timeline | Show automatic progress, evidence and exceptions; remove routine confirmation as a prerequisite in the new flow |
| Economics and P&L | Produce dated owner reports with realized and projected values distinguished |

Use the existing Django/MongoEngine/Celery stack for this first slice. Introducing a new database or workflow platform is not a prerequisite. Existing chat and advisory approval paths are separate workflows; do not remove their controls indiscriminately to simulate autonomy.

## How To Evaluate The Concept

Define the eligible action set, trial window, input requirements and pass/revise/stop criteria before evaluation. Use historical replay and simulated executors to check the workflow, then test the configured live scope. Evaluation before activation is distinct from routine approval during operation.

Measure:

- **Autonomous completion:** eligible runs completed with execution/recheck evidence and zero human decision or approval steps, divided by all eligible triggered runs. Keep failed, stalled and exception runs in the denominator.
- **Actual labor:** manager decision time, technician measurement/execution time, support time and developer repairs separately. Staff-executed physical tasks remain human work even when AI coordinates them.
- **Reliability:** duplicate dispatches, uncertain executions, lost follow-ups, stale-input decisions, missed deadlines and recovery after interruption.
- **Coverage:** what fraction of actual farm work is eligible for automation; a perfect rate on a tiny digital subset is not a fully automated farm.
- **Commercial value:** buyer continuation and collected fees compared with setup and recurring delivery costs.
- **Farm outcomes:** numerical accuracy and agronomic/economic benefit under a suitable evaluation design. Workflow automation alone does not establish better crop outcomes.

The product is useful if it reliably reduces operating effort while preserving traceable decisions and meaningful follow-up. Reconsider the scope when required observations are unavailable, execution cannot be verified, exceptions routinely need manual rescue, or the service burden exceeds the value customers recognize.

## Product Thesis

A shrimp pond is a cybernetic economic-biological reactor.

It is:

- biological, because shrimp, microbes, water chemistry, sludge, pathogens, feed, and oxygen interact continuously;
- economic, because each biological state eventually becomes cost, revenue, margin, risk, or loss;
- cybernetic, because management quality depends on the feedback loop: observe, interpret, act, observe response, and learn.

Teramina succeeds if it helps farmers regulate biological complexity before risk destroys economic value.

## Product North Star

Long-term outcome: help farmers keep each pond inside a viable operating region long enough to convert biological potential into risk-adjusted profit. This is the ambition to evaluate, not a demonstrated product benefit or a metric currently calibrated by the application.

This means the product must answer:

- What is the current pond state?
- What is changing?
- What is hidden or uncertain?
- Which margin is narrowing?
- What action improves risk-adjusted profit?
- What should be measured next?
- Did the last intervention work?
- What did this farm learn from prior crops?

## Product Principles

### State Before Screens

Every major surface should make pond state legible, not just display module data.

A good pond state summary includes:

- DOC and crop stage;
- biomass, ABW, survival estimate, and FCR;
- DO, pH, temperature, NH3/TAN, nitrite, salinity, and alkalinity where available;
- feed pressure and leftover trend;
- current alert/task status;
- uncertainty and missing data.

### Trajectory Before Snapshot

Current values are not enough. Teramina must elevate trajectory, speed, and recovery.

Important dynamic indicators:

- nighttime DO decline rate;
- morning DO recovery time;
- daily pH amplitude;
- feed response trend;
- TAN/NH3 trend;
- nitrite trend;
- FCR drift;
- growth deviation from expected curve;
- mortality acceleration;
- intervention frequency;
- recovery time after rain, feed reduction, water exchange, or aeration change.

### Margin Before Maximum

The product should discourage pure growth maximization. It should show whether current biomass, feed input, waste load, and weather exposure are consuming control margin.

Useful margin concepts:

- oxygen reserve;
- nitrogen processing pressure;
- biomass versus estimated dynamic carrying capacity;
- sludge and organic-load proxy;
- late-cycle fragility;
- harvest optionality.

### Uncertainty Before False Precision

Teramina should distinguish observed data from inferred state.

Every recommendation should clarify:

- what was measured;
- what was inferred;
- confidence level;
- missing data;
- what evidence would change the recommendation.

### Control Loop Before Advice

Advice is incomplete unless it closes the loop.

Recommendations should include:

- recommended action;
- reason;
- expected benefit;
- expected tradeoff;
- confidence;
- next observation needed;
- when to recheck;
- success/failure signal.

## Core Product Objects

### Pond State

The estimated current condition of a pond/cycle.

Minimum fields:

- identifiers: farm_id, pond_id, cycle_id;
- crop stage: DOC, start date, active/final status;
- production: ABW, biomass, population, survival estimate, growth rate;
- water: DO, temperature, pH, salinity, NH3/TAN, nitrite, alkalinity if available;
- feeding: ration, feed given, feed leftover, FCR;
- economics: cost/kg, current projected revenue, current projected profit;
- risk: severity, drivers, confidence, missing data.

Current implementation sources:

- `CycleData`, `ForecastData`, `FeedRealization`, `HarvestRecord`, `CostData`;
- dashboard and formula services;
- Mnemon memory and alert models.

### Dynamic Indicator

A trend, rate, recovery measurement, or deviation that describes whether the pond is becoming easier or harder to control.

Examples:

- DO recovery slowed from 1 day after rain to 3 days;
- pH amplitude widened above normal;
- feed leftover rose above 20 percent;
- ABW deviated below expected curve after DOC 45;
- interventions increased over the last week.

### Control Margin

An estimate of remaining safety before the pond leaves the viable operating region.

Control margin is not one metric. It combines oxygen, nitrogen, sludge proxy, feeding pressure, biomass, weather, biosecurity, and farm control capacity.

Candidate dimensions for research are listed below. Start by exposing dated evidence and missing inputs. Combining dimensions into a score requires a justified definition and validation; transparency alone does not establish biological validity:

- oxygen margin;
- nitrogen margin;
- feeding margin;
- growth/biomass margin;
- economic/harvest margin;
- data confidence.

### Intervention

Any action that changes pond state.

Examples:

- reduce/increase feed;
- increase aeration;
- siphon sludge;
- water exchange;
- apply lime/carbon/probiotics;
- partial harvest;
- final harvest;
- lab test;
- recheck after disturbance.

Interventions should be logged when possible, because response monitoring is impossible without action history.

### Response

The observed effect after an intervention or disturbance.

Examples:

- DO recovered within 24 hours;
- feeding normalized after 2 days;
- nitrite did not improve after feed reduction;
- growth remained below curve;
- mortality accelerated.

Response data is the foundation of farm-specific learning.

## AI Recommendation Contract

Every farmer-facing AI recommendation should follow this structure:

```text
State:
What the pond appears to be doing now.

Risk:
Main risk level and drivers.

Confidence:
High / medium / low, with missing data called out.

Recommendation:
Specific action.

Tradeoff:
What the farmer gains and what they may sacrifice.

Next check:
What to observe next and when.

Source:
Relevant pond data, trend, memory, alert, or report reference.
```

The assistant should avoid generic advice. If required data is missing, it should say so and recommend the next observation instead of pretending certainty.

## Feature Requirements

### Today View

Current role:

- Show urgent alerts, active alerts, tasks, and pond status.

Cybernetic target:

- Show what the AI evaluated, decided, dispatched and verified, plus the next scheduled check.
- Surface stalled operations and exceptions with owner pause/override controls.
- Show which ponds are losing control margin.
- Rank urgent actions by risk-adjusted importance.
- Show next observation needed for each risky pond.
- Let farmer open chat with context already attached.

### Pond Timeline

Current role:

- Show observations, alerts, and memory events.

Cybernetic target:

- Show control loop history: disturbance -> action -> response -> learned memory.
- Make recovery time visible.
- Mark unresolved loops where no response was recorded.

### Memory Page

Current role:

- Review, verify, correct, create, and delete memories.

Cybernetic target:

- Separate facts, preferences, events, advice outcomes, pond patterns, and response history.
- Highlight memories that affect current risk interpretation.
- Surface stale assumptions and low-confidence memories for review.

### Dashboard Widgets

Current role:

- Show overview, feeding, economics, forecast, harvest, and water-quality data.

Cybernetic target:

- Add state, trend, margin, and confidence to each widget.
- Avoid presenting metrics as isolated numbers.
- Show whether the pond is becoming more stable or more fragile.

### Harvest Simulator

Current role:

- Compare harvest scenarios.

Cybernetic target:

- Compare harvest now versus wait using risk-adjusted value.
- Include biological fragility, forecast confidence, market price, and accumulated value at risk.
- Make partial harvest a control action, not only an economics scenario.

### Feeding Recommendation

Current role:

- Recommend ration and allow override.

Cybernetic target:

- Treat feed as both production input and pond disturbance.
- Explain whether feed pressure is consistent with oxygen, nitrogen, biomass, and leftover signals.
- Schedule response monitoring automatically after each executed feeding change or override.
- Dispatch automatically only through a configured feeding policy and executor; verify delivery separately from the recommended quantity.

### AI Chat

Chat is an optional explanation and control interface. The autonomous operating loop must run without a conversation or approval click.

Current role:

- Context-aware assistant with memory and tools.

Cybernetic target:

- Act as a probabilistic control assistant.
- Ask for missing measurements when confidence is low.
- Cite live data over stale memory.
- Close recommendations with next observation timing.

## Data Implications

### Data Needed Soon

The current system should prioritize capturing:

- event/disturbance logs: rain, water exchange, power issue, algal crash, disease suspicion;
- intervention logs: feed reduction, aeration increase, siphoning, treatment, harvest decision;
- response logs: time to feeding recovery, DO recovery, nitrite recovery, pH stabilization;
- confidence metadata: source, timestamp, unit, measurement method.

### Candidate Derived Metrics

Evaluate these against the autonomous operating loop's actual decisions before prioritizing implementation:

- DO trend and recovery proxy;
- pH amplitude;
- NH3/nitrite trend;
- feed leftover percentage;
- growth deviation from expected curve;
- FCR drift;
- intervention frequency;
- open-loop count: recommendations without recorded follow-up;
- risk-adjusted harvest value.

Later derived metrics:

- dynamic carrying-capacity estimate;
- pond fragility score;
- resilience/recovery score;
- hidden biomass uncertainty;
- disease-risk belief state.

## Roadmap Alignment

### Current Beta

Keep the current MongoEngine Mnemon beta narrow:

- validate chat context;
- validate memory create/correct/verify/delete;
- validate alerts and tasks;
- validate Today view and pond timeline;
- validate pattern jobs;
- run authenticated smoke tests with seeded farmer data.

### Next Product Layer

After beta validation, first complete the autonomous assessment and follow-up slice defined above, including persisted decisions, execution evidence, retries and outcome checks. Validate the eligible action scope before expanding it. Candidate supporting features include:

- Pond State Card;
- Dynamic Indicator Panel;
- Control Margin summary;
- AI Recommendation Contract enforcement;
- intervention and response logging;
- recovery-time calculations from existing observations.

### Future Platform Track

Only after the migration gate is met:

- move canonical farm events and observations to Postgres/TimescaleDB;
- use pgvector for memory and observation retrieval;
- add stronger audit trail and formula versioning;
- evaluate Temporal for long-running follow-up workflows.

## Evaluation Questions

Use these questions to judge any new feature:

- Does it help the farmer see state, trend, margin, or uncertainty?
- Does it reduce generic advice?
- Does it close the control loop after an intervention?
- Does it protect accumulated crop value?
- Does it distinguish biological maximum from economic optimum?
- Does it execute within the configured operating mandate, expose exceptions, and preserve owner override?
- Does it make the next observation clearer?

## One-Sentence Product Definition

Teramina runs a shrimp farm's daily operating loop through AI decisions, automatic work dispatch, verified execution, and continuous follow-up.
