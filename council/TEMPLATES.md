# Council record and dispatch templates

Use one living work brief per meaningful package. Embed short evidence, decision and learning entries there; split files only when useful. Create durable records under `council/work/` when work begins. Do not generate empty registers for every task.

**Work brief**

```yaml
id: <work ID>
problem: <named actor, recurring decision, consequence and current workaround>
outcome: <observable desired behavior>
baseline: <current behavior, source revision and measurement window>
scope: <included behavior and explicit exclusions>
authorization: <existing user instruction; any genuinely missing execution scope>
assumptions: []
owner: <role and assigned agent>
consulted: []
verifier: <different agent for consequential implementation>
write_ownership: <files or disjoint areas, one writer per overlapping file>
dependencies: []
invariants: []
acceptance: <numbered observable criteria and decisive checks>
requested_completion_level: <local, integration, release or field evaluation>
budget: <proportionate time/tool/cost limits and revisit trigger>
status: planned
evidence: []
implementation_revision: <commit plus uncommitted diff identity if applicable>
result_by_criterion: <pass, fail or unknown with evidence>
completion_level: <actual evidence level>
remaining_gate: <dependency, owner and next action, or none>
rollout_rollback: <when relevant>
learning: <link only when novel or recurring>
```

**Specialist dispatch and response**

```text
Act as <ROLE> from council/ROLES.md on <work ID>.
Outcome and requested deliverable: ...
Read these current sources: ...
Known evidence and uncertainties: ...
You may edit: ... / This assignment is read-only.
Shared-file owner and dependencies: ...
Acceptance criteria and resource budget: ...
Return: conclusion; evidence with source/revision; assumptions and
counterevidence; produced changes/artifacts; checks and results;
remaining gates; recommendation to COS.
Do not expand scope or delegate further unless assigned. Follow repository
and session instructions. Identify blocked dependencies and continue useful
independent work within scope.
```

**Evidence entry**

```yaml
id: <evidence ID>
claim: <exact, bounded claim>
category: <inspection/local/integration/production/report/hypothesis/study>
source_version: <path and revision, dataset or model/config version>
observed_at: <when the underlying event occurred>
collected_at: <when evidence was obtained>
environment_scope: <where this applies and exclusions>
reproduction_artifact: <command and sanitized durable result>
author_reviewer: <identities; unreviewed if applicable>
status: <unknown/hypothesis/supported/contradicted/superseded>
revalidate_on: <source-change trigger and review date if useful>
contradicts_supersedes: []
```

**Decision entry**

```text
Question and accountable decision-maker:
Options, including no change:
Chosen option and decisive evidence:
Uncertainty and dissent:
Consequences and affected acceptance criteria:
Revisit trigger:
```

**Verification/release entry**

```text
Requested claim and exact code/artifact/configuration identity:
Reviewer and independence from implementation:
Acceptance criteria: pass / fail / unknown, each with evidence:
Commands, environment, integration fidelity and artifacts:
Failure paths, compatibility and remaining limits:
Release/rollback evidence when applicable:
Verdict and actual completion level:
Outstanding gate, owner and next action:
```

**Learning proposal**

```yaml
id: <learning ID>
trigger: <failure, disagreement or recurring cost>
root_cause_hypothesis: <with supporting and contrary evidence>
missed_detector: <where this should have been caught>
candidate_change: <specific prompt/skill/check/tool/process revision>
owner: <author>
protected_invariants: []
baseline_candidate_versions: <immutable comparison identities>
evaluation: <triggering, regression, held-out and negative cases>
criteria_before_run: <required results; no retrospective lowering>
results: <actual evidence, including losses and unknowns>
independent_reviewer: <not the author>
decision: <proposed/rejected/adopted/reverted>
promotion_revision: <if adopted>
monitoring_window: <task count or time window and owner>
rollback_target_trigger: <previous version and measurable failure condition>
```
