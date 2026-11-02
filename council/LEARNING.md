# Self-improvement and evidence

**Improvement mechanism**

Agents may identify weaknesses and propose better prompts, checks, tools or workflows. Adoption depends on evidence and independent review, within existing authority.

1. Capture a failed check, escaped defect, operator disagreement, costly handoff or repeated correction.
2. Separate immediate repair from a root-cause hypothesis and missed detection opportunity.
3. Propose one specific change; freeze its version, expected benefit, protected invariants, evaluation criteria and rollback trigger before evaluation.
4. Compare baseline and candidate on the triggering case, protected regressions, unseen cases chosen by VERIFY and negative cases where abstaining or doing less is correct.
5. A reviewer other than the author assesses results, blinded to version where practical. Domain-sensitive claims require appropriate domain review.
6. COS promotes an ordinary procedural improvement when criteria pass and authority permits; record revision and previous version. Changes to permissions or real-world policy are not granted by this routine.
7. Observe the agreed number of subsequent tasks or time window. Revert when protected behavior regresses or the promised benefit does not appear; revisit the hypothesis.

Changing expected labels, evaluation criteria or the evaluator is itself a separately reviewed change. Candidates cannot edit their own grading rules. Never remove failing cases merely to pass. Holdouts used repeatedly for tuning become development data and need replacement.

**Evidence discipline**

Record exact claim, category, source revision, observation and collection times, environment, scope, reproduction, artifact, author/reviewer and revalidation trigger. Categories include code inspection, local reproduction, integration result, production observation, farmer report, domain hypothesis and causal study. They are not interchangeable levels of confidence.

Claims can be `unknown`, `hypothesis`, `supported`, `contradicted` or `superseded`; support always retains its category and scope. Contrary evidence remains visible with a supersession link. Revalidate after relevant code, model, schema, source observation, configuration or field-condition changes. A calendar review supplements these triggers.

Keep sanitized durable records alongside the work or in an approved artifact store. Temporary logs can disappear. Do not place credentials or private farm records in general council memory. Farm-specific evidence remains scoped to its authorized context; a reported outcome does not become universal advice.

The September review found defects despite 429 backend and 193 frontend tests passing. Earlier implementation records may correctly describe a protected path while another writer or legacy path violates the same intended contract. Preserve their scoped evidence; supersede overbroad conclusions with the newer reproduction.

**Evaluation integrity work already identified**

Code inspection of [mnemon_eval.py](../core-be-teramina-main/teramina/agent/evals/mnemon_eval.py) found keyword-based checks, an empty result set passing through `all([])`, caller-supplied expected-field overrides and no complete required-case manifest. These are inspection findings, not new runtime reproductions in this council task. Existing checks are useful smoke tests, not independent certification of domain quality or live-data use.

Before using that evaluator for promotion, reproduce and address these cases: empty/missing/duplicate cases fail; candidate answers cannot overwrite gold expectations; required cases are independently owned; tool provenance is checked from traces; held-out domain answers receive appropriate review. Track this as EVAL-01 in [BACKLOG.md](BACKLOG.md).

**Cadence**

| Trigger | Participants | Output |
|---|---|---|
| Every assigned task | Owner + proportionate reviewer | Acceptance evidence and honest completion level |
| Novel failure or consequential incident | COS, VERIFY, affected specialist | Preserved evidence, repair, root-cause hypothesis and one preventive proposal |
| Weekly operating review | COS + VERIFY; others only as needed | Highest-impact unresolved issues, stale assumptions, recurring friction and next owner |
| Each release | RELIABILITY + VERIFY | Changed-journey evidence, exact release identity and recovery readiness |
| Each pilot/crop review | PRODUCT, DOMAIN, ECON/SCIENCE in capacity-limited waves | Burden, reconciled outcomes, disagreement and alternative explanations |
| Monthly or after sufficient tasks | COS + VERIFY | Baseline/candidate comparison, role overlap review and retirement of redundant process |

These are session-triggered routines, not scheduled jobs. COS includes overdue reviews in the next operating session; no claim of monitoring between sessions is implied.

**Scorecard**

Each metric needs owner, source, baseline window, numerator/denominator, sample size, target and review trigger. Establish missing baselines before setting improvement targets. Do not collapse these into one intelligence score.

| Track / owner | Measures | Interpretation |
|---|---|---|
| Trust / SECURITY + PLATFORM | Protected-invariant violations; consistent source revisions / sampled correction journeys | Required security/data-integrity suite permits no known violations; report counts as well as rates |
| Delivery / VERIFY | Reopened / reviewed tasks; escaped consequential defects; time to reproduce and verify; actual tool cost | Speed gains cannot compensate for a violated invariant |
| Evidence / SCIENCE + VERIFY | Valid / sampled evidence entries; unresolved contradictions; calibration and holdout errors | Scope by version, farm/cycle and evaluation design |
| Operations / PRODUCT | Recording minutes versus prior workflow; timely rechecks with meaningful observations / all due rechecks; unknown outcomes | Clicking complete alone is not a completed recheck |
| Advice / DOMAIN + AI | Correct measurement requests / incomplete-evidence cases; domain disagreement by reason | Confidence wording and persuasive answers do not establish correctness |
| Economics / ECON | Reconciled crop accounts; paid conversion; eligible renewal; account contribution after delivery/support effort | Projected value, collected revenue and attributable business benefit remain separate |
| Learning / VERIFY | Validated / proposed process changes; reversions and subsequent recurrence | More prompt edits or agent discussion is not improvement |

Existing availability/latency/recovery numbers in [SERVICE_LEVEL_OBJECTIVES.md](../SERVICE_LEVEL_OBJECTIVES.md) are targets until measured. Crop survival, FCR and contribution are contextual outcomes until a suitable prospective design supports attribution to Teramina.
