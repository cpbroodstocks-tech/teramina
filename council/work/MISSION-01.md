# MISSION-01 — Autonomous farm operating loop

**Superseded 2026-10-12.** The owner selected a personal, software-only aquaculture research platform with Excel/Google Sheets inputs and measured agent self-improvement. [The research strategy](../../TERAMINA_RESEARCH_STRATEGY.md) replaces this hardware and customer-validation mission. The brief below is retained as historical context, not an active implementation assignment.

Updated 2026-10-02. The project owner selected commercial grow-out farms and autonomous AI operation, including control of feeders, aerators and other connected equipment. This supersedes the earlier manager-led daily review brief. This document specifies a target and delivery sequence; no live equipment integration or field validation is claimed.

**Product outcome**

The owner configures the farm's operating mandate. Teramina gathers evidence, chooses an eligible action, commands the executor, verifies what happened, checks the pond response and updates its next decision. Routine operation has no human approval step. The manager sees status and exceptions and can pause or override. Staff-performed measurements and actions remain human labor and must not be presented as fully unattended automation.

The [product framework](../../CYBERNETIC_PRODUCT_FRAMEWORK.md) defines customer, product and autonomy boundaries. Retain the existing [Django/MongoEngine/Celery architecture](../../SECOND_BRAIN_ARCHITECTURE_DECISION.md); hardware integration does not itself justify a database migration.

**What exists and what must be built**

Source inspected on 2026-10-02:

| Foundation | Evidence | Remaining work |
|---|---|---|
| Scheduled jobs | [Settings](../../core-be-teramina-main/teramina/settings.py) schedules Sheets sync, monitoring, summaries and pattern detection | Trigger/resume a persisted autonomous run from new evidence and due follow-ups |
| Monitoring | [Monitoring tasks](../../core-be-teramina-main/teramina/agent/tasks/monitoring_tasks.py) create alerts and some tasks | Use the shared dated-state contract; current raw-record checks can omit explicit zeros and do not establish the required freshness contract |
| Dated state | [Cycle state](../../core-be-teramina-main/teramina/cycle_data/services/cycle_state.py) carries freshness and provenance | Select per-action evidence requirements; existing day-level freshness is not sufficient evidence for fast equipment control |
| Actions and follow-ups | [Agent models](../../core-be-teramina-main/teramina/agent/models/agent_model.py) and [services](../../core-be-teramina-main/teramina/agent/services/agent_service.py) store control loops and reported outcomes | Distinguish a decision, authorized command, dispatch, acknowledgement, execution and measured response |
| User interface | [Today](../../fe-teramina-main/src/features/today/page/index.jsx) currently asks people to record actions and outcomes | Present autonomous run status, exceptions, last verified execution, next check, pause and override |
| Physical control | No established feeder/aerator command integration found in the inspected repository | Obtain device interfaces; add telemetry and command adapters, simulated execution and device-specific verification |

Current formula/model outputs are experimental. A background process can run them automatically, but that does not establish a validated equipment-control policy. Define and evaluate each eligible action separately.

**Minimum unattended journey**

1. Receive a new observation or a scheduled trigger for an authorized farm/cycle.
2. Load the active mandate, dated evidence, device availability and outstanding commands.
3. Produce a structured decision using only eligible action types. Record a decision to continue when no change is warranted.
4. Check the evidence, parameters, resource limits and active command authority in deterministic code.
5. Persist an operation identifier and dispatch once through its executor adapter.
6. Obtain actual execution evidence. A delivery receipt alone cannot close the operation.
7. At the required time, collect a new observation and evaluate the response; retain unknown outcomes and retry or apply the defined fallback.
8. Update the timeline and owner summary and schedule the next evaluation automatically.

Missing evidence starts acquisition or the configured fallback. Unsupported actions become visible exceptions. Neither path manufactures a measurement or silently turns into a mandatory approval queue for every run.

**Equipment integration worksheet**

Complete these inputs for the first candidate device before implementing its live command adapter. The project owner confirmed no equipment is selected. Define the software contract and simulator first, then use this worksheet to evaluate candidate hardware.

| Input | Required detail |
|---|---|
| Farm scope | Named farm, pond, cycle, device owner and authorized access arrangement |
| Equipment | Manufacturer, model, controller/gateway and firmware where relevant |
| Interface | Command/telemetry documentation, supported protocol, sandbox if offered and connection location |
| Measurements | Sensor identity, unit, timestamp, sample frequency, calibration/status indicators and failure behavior |
| Command | Supported operation, units, parameter limits, maximum duration or cumulative delivery as applicable |
| Evidence | Acknowledgement semantics, actual-state feedback or delivery counters, and how to reconcile uncertain execution |
| Local behavior | Interlocks, watchdog, power/network loss behavior, command expiration and manual override |
| Mandate | Objective, eligible actions, required inputs, bounds, retry limits and device-specific fallback |
| Verification | Expected execution signal, subsequent pond observation and evaluation timing |

Do not infer that every feeder provides measured delivery, every aerator provides actual running-state feedback, or every pond has the observations needed for autonomous control. A capability gap narrows the declared automation scope.

**Delivery sequence**

| Stage | Concrete deliverable | Completion evidence |
|---|---|---|
| 1. Autonomous software loop | Persisted run triggered by records or schedule; automatic assessment, missing-measurement task, due recheck and owner summary | Completes on fixtures without prompts or approval clicks; stale/zero/conflicting inputs retain their meaning |
| 2. Equipment simulator | A single command contract with simulated telemetry, execution receipts, expiry, retries and failures | Duplicate delivery, timeout after execution, restart, superseded command and override cases produce the expected state without duplicate physical effects |
| 3. First device integration | Telemetry and command adapter for one selected supported device, with local operating behavior established | Real device state and execution evidence reconcile with the command; loss of connectivity and manual override are exercised |
| 4. Bounded live autonomy | One specified action policy operates automatically on the selected pond/device | Entire eligible cycle runs without human approval, with complete evidence and defined fallback behavior |
| 5. Extend coverage | Additional devices and action types reuse the verified contract where appropriate | Each new action has its own evidence/limit/failure tests; dependencies between devices are evaluated |

This is a delivery order, not a permanent human-review architecture. Runtime autonomy starts inside a defined operating scope. Model and policy changes have versioned acceptance and rollback; they must not silently expand device authority.

**Acceptance cases**

| Case | Required behavior |
|---|---|
| Normal run | Starts and finishes without a person opening the app, prompting AI, approving a decision or closing the outcome |
| No change warranted | Records continued operation and the next check; sends no unnecessary device command |
| Missing/stale/conflicting evidence | Acquires valid evidence or applies the configured fallback; never invents a sensor reading |
| Explicit zero | Preserves zero for field validation and decision evaluation; does not discard it as blank |
| AI proposes an unsupported action | Application rejects dispatch, records the reason and follows the defined exception path |
| Duplicate trigger or worker retry | Reuses the operation identity and does not duplicate a completed physical action |
| Timeout after possible execution | Reconciles actual device state/counters before deciding whether a retry is permissible |
| Controller or network unavailable | Expired commands cannot execute after reconnect; local behavior follows the selected equipment contract |
| Competing or superseded plan | Only the active command authority can dispatch; stale commands are rejected |
| Source corrected mid-run | Reevaluates affected pending commands while retaining earlier decision and execution history |
| Worker restart | Resumes persisted unfinished work without losing its follow-up or repeating completed execution |
| Measured response unclear | Retains uncertainty and applies a bounded recheck/fallback; no automatic success label |
| Owner/local override | Overrides take precedence and prevent stale AI commands from restoring a superseded setting |

**Validation and customer evidence**

Use one named owner and participating pond for the first integration. Document the current process, available equipment, recurring work and human effort. Establish the trial window, eligible action set, required observations, limits, continuation criteria and service terms before evaluating results. Qualified validation of physical operating parameters is a development requirement; it does not introduce routine runtime approvals.

Report automatic completed runs / all eligible triggered runs, with failed and exception runs retained. Report actual physical-action coverage separately from automated analysis coverage. Record manager decision time, field labor, support time, developer repair, duplicate commands, uncertain executions, missed checks and time outside required data availability. Preserve denominators rather than dropping difficult periods.

The buyer's continuation decision and delivery cost establish commercial evidence. Workflow completion establishes software behavior. Agronomic or economic benefit needs its own evaluation; unattended execution is not proof that the chosen action improved the crop.

**Status and next dependency**

Customer and autonomy direction selected; execution contract, acceptance cases and delivery sequence specified. Equipment details, action-policy validation, implementation and live-field evidence remain outstanding. With no equipment selected, the next implementation unit is the persisted autonomous software loop plus a simulated pond and device executor. Selecting the first hardware adapter depends on the farm's equipment interface.
