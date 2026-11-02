# Second Brain Architecture Decision

## Status

Updated 2026-10-12 for the personal aquaculture research mission. Retain the current stack as the implementation baseline; replace the external farmer-beta migration gate with a research evidence gate.

## Decision

Begin research development on the existing Django Ninja + MongoEngine + MongoDB platform. `TERAMINA_RESEARCH_STRATEGY.md` owns the active mission, Excel/Google Sheets input workflow, agent-improvement sequence and acceptance gates. The Mnemon development plan and beta runbooks retain implementation and compatibility details.

Architecture decisions support reproducible aquaculture research for the project owner, including evidence provenance, uncertainty, experiment replay and measured improvement of agents. The earlier customer/hardware direction in `CYBERNETIC_PRODUCT_FRAMEWORK.md` is superseded.

Postgres, TimescaleDB, pgvector and Temporal may be evaluated when a specific research workload justifies the experiment. None is a prerequisite for the first research slice. Voice notes, offline daily log, native mobile and full graph visualization remain outside that slice. No external farmer adoption gate applies.

## Rationale

- The MongoEngine Mnemon implementation provides an existing foundation for research memory and tools.
- Memory CRUD, graph observations, scoped retrieval, chat context, alert/task workflows, Today view, Memory review, and pond timeline are already implemented and tested in the current stack.
- Starting with a broad data-platform migration would delay measuring agent capability and mix changes with different causes.
- The owner's actual datasets and experiment workloads should reveal when existing storage, retrieval or task execution becomes inadequate.

## Active Track

The initial research track is:

- Keep MongoEngine as the source of truth for second-brain memory.
- Keep flat memory and graph observations in sync.
- Use Celery + Redis for scheduled monitoring and pattern jobs.
- Extend the existing UI for the owner's questions, Excel/Google Sheets input previews and inspectable research results.
- Repair evaluation integrity and introduce frozen datasets, run provenance and recorded tool evidence.
- Establish a baseline research run before automatic candidate promotion.

## Deferred Tracks

The following are candidate future tracks, not selected dependencies of the first research slice:

- Postgres canonical data model.
- TimescaleDB water-quality and observation hypertables.
- pgvector-backed retrieval.
- OpenAI Agents SDK migration.
- Temporal long-running workflows.
- Voice-note capture and transcription.
- Offline-first daily log and background sync.
- Native mobile application.
- Full graph visualization.

## Migration Gate

Before replacing storage, retrieval or workflow infrastructure:

- Identify a concrete research workload and reproduce the limitation on versioned inputs.
- Compare the proposed component with the existing implementation on capability, correctness, cost and recovery.
- Preserve data ownership, provenance, memory correction/deletion semantics and experiment reproducibility.
- Specify a bounded migration, compatibility checks and rollback before adopting a replacement.
- Record the decision and measured evidence; customer approval or paid adoption is not required.

## Documentation Ownership

- `TERAMINA_RESEARCH_STRATEGY.md`: active mission, research workflow, architecture proposal and staged delivery gates.
- `SECOND_BRAIN_ARCHITECTURE_DECISION.md`: starting stack and evidence required for architecture changes.
- `CYBERNETIC_PRODUCT_FRAMEWORK.md`: historical direction and reusable domain concepts.
- `MNEMON_DEV_PLAN.md`: existing MongoEngine Mnemon implementation reference.
- `MNEMON_BETA_TODO.md`: historical beta checklist.
- `MNEMON_BETA_RUNBOOK.md`: retained rollout and smoke-test procedures; farmer beta is not a research prerequisite.
