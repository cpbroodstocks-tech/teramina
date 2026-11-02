# Council delivery workflow

**One traceable chain**

```mermaid
flowchart LR
  A[Farmer problem] --> B[Outcome and baseline]
  B --> C[Domain and data contract]
  C --> D[UX / API / code]
  D --> E[Independent verification]
  E --> F[Authorized release]
  F --> G[Field observations]
  G --> H[Evaluate and learn]
  H --> A
```

Every step can identify an unknown; unknowns do not become facts through repetition. A software fix can finish at local verification when that is the requested scope. Release and field evidence remain separate.

**Route by consequence**

| Work | Staffing and decisive check |
|---|---|
| Small reversible copy/layout change | Relevant implementer; proportionate diff/visual check |
| Auth, ingestion, synchronization or financial calculation | Implementer plus independent VERIFY; SECURITY/SCIENCE/ECON consulted for the affected invariant |
| New advice or model/rule change | DOMAIN and SCIENCE contract first; implementation and independent evaluation afterward |
| New product journey | PRODUCT frames; DOMAIN/ECON consulted as needed; UX/PLATFORM implement; VERIFY checks complete journey |
| Deployment or recovery change | RELIABILITY implements; independent verification in an appropriate environment |
| Cross-cutting architecture | Affected specialists write options and challenge; COS records a bounded decision under existing architecture constraints |

With four available slots, COS stays active and runs up to three specialists. A common engineering wave uses two implementers and one verifier. Consultation outputs carry into later waves; there is no need to keep every specialist running. For small tasks use fewer agents. COS sets scope and tool/time budgets proportionate to the task, and revisits them when evidence changes.

**Delivery stages**

1. **Intake.** COS checks the current revision and authorization, records the named actor, decision, consequence, evidence, assumptions and desired completion level. Reproduce dated findings before treating them as current.
2. **Frame.** PRODUCT/DOMAIN/ECON identify current workaround, baseline, constraints, feasible alternatives and success criteria as relevant. Include the option of no software change. Separate software correctness, operational usefulness and causal efficacy.
3. **Contract.** Affected specialists define examples and invariants. Observation fields include value/unit, true measurement time, source and measured/derived/assumed status. Derived results identify their input revision and pending/error state. Advice identifies dated inputs, missing evidence, assumptions, tradeoff and next check. Reuse existing representations where adequate.
4. **Challenge.** VERIFY specifies decisive counterexamples. Resolve zero versus missing, corrections/deletions, stale observations, foreign records, retries and partial failures where relevant. A request to gather evidence can be the correct output of a recommendation system.
5. **Implement.** COS assigns a single writer for each overlapping file, including shared services, settings and API clients. Parallel writers need disjoint files or isolated worktrees. Implementers make surgical changes and meaningful regressions; request shared-file changes through its owner.
6. **Verify.** Independent reviewer inspects the change and runs or examines decisive checks on the integrated revision. Test at the actual failure boundary. Mocked suites support local logic, not claims about real external integrations. Use appropriate backend tests/checks and frontend tests/lint/typecheck/build; broaden only for changed risk or failures.
7. **Prepare/release.** RELIABILITY identifies exact artifacts, configuration, transitions and rollback target. Complete reviewable preparation before seeking any missing execution approval. Existing authorization remains valid; council setup alone does not authorize production changes.
8. **Observe.** For a pilot, capture the operator's intended choice before model advice when evaluating decision effects, chosen action, deviations, disturbances, recheck and observed response. Measure recording and support effort. Preserve unknown outcomes.
9. **Close/learn.** COS reports each acceptance result and completion level; records remaining gates as separate work. Apply [LEARNING.md](LEARNING.md) for novel failures or repeated friction.

**Work status and evidence level**

Work status: `planned → ready → in_progress → review → closed`, with `blocked` or `reopened` when appropriate. A blocked item names the missing dependency, owner and useful work that can continue.

Completion evidence is a separate field: `implemented`, `locally_verified`, `integration_verified`, `released`, `field_evaluated`. These labels do not imply causal efficacy. Close only when the requested scope's acceptance criteria are met; explicitly retain any later gate.

**Example: safe feeding correction**

- Problem: a farmer must be able to correct their feed log without affecting another farm or leaving cost and biomass views inconsistent.
- Contract: authorize user → cycle → ration before effects; preserve an explicit zero; recompute or visibly invalidate derived consumers.
- Assignment: SECURITY owns the authorization fix, PLATFORM is consulted on consistency, VERIFY supplies synthetic two-owner cases. Broader zero/recomputation changes stay in their linked work package rather than expanding the auth patch silently.
- Counterexample: own cycle plus foreign ration ID fails before mutation, even if a downstream calculation would fail. Correct own ration still succeeds.
- Verification: inspect record and affected derived state before/after, exercise the endpoint, then run relevant regressions. Record the commit and exact environment.
- Learning: inspect sibling parent/child routes using the same pattern; create separately scoped work for any new findings. A generic instruction to “be more careful” is not a preventive measure.

**Field and science gates**

New prescriptive domain policy needs qualified domain review of applicability and constraints. Numerical evaluation progresses through calculation checks, farm/cycle holdout, calibration, reviewed shadow use and an appropriate prospective design. Operational learning from a few farms can inform usability without proving crop efficacy. Live pilots need actual participants and access; agents must not fabricate these to finish a gate.
