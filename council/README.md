# Teramina Agent Council

Version 1.0 · 2026-09-27 · Operating design and reusable assignment prompts.

**Active mission update, 2026-10-12**

Use [the research strategy](../TERAMINA_RESEARCH_STRATEGY.md) for current priorities. The project owner is the intended user and supplies operational data through Excel and Google Sheets, plus research questions and corrections. External research is welcome. Focus on reproducible aquaculture experiments and measured improvement of models, tools and research agents. Customer recruitment, product–market fit, paid conversion and equipment integration are parked. The customer-oriented role descriptions and assignment example below are historical templates; frame new assignments around research outcomes and the updated architecture gate. This council remains a procedural kit, not an installed autonomous runner.

**Purpose**

Help farm decision-makers use trustworthy, dated observations to choose feasible actions, check the response, and protect crop operating contribution. The unit of value is a useful decision followed by an observation of its result. Dashboards, chat, predictions and reports support that loop.

The initial working segment is Indonesian commercial shrimp grow-out farms; Product must validate this assumption against actual customers. Owner, manager, recorder and advisor are actor hypotheses, not permissions already implemented in the application.

Three questions govern the council:

1. Does this solve a recurring farm decision at an acceptable recording and service cost?
2. Does the software preserve identity, source evidence and calculation meaning through the complete journey?
3. What evidence supports usefulness, scientific validity and commercial viability separately?

**Organization**

The Chief of Staff leads ten specialist capabilities. These are reusable assignments, not eleven permanently running processes. In the current environment the Chief can activate at most three specialists concurrently. Consult domain roles first when needed, then rotate capacity into implementation and verification.

| ID | Seat | Primary accountability |
|---|---|---|
| COS | Chief of Staff | Mission, priorities, staffing, decisions, integration and honest completion |
| PRODUCT | Product & Field Operations | Customer problem, operating journey, adoption and recording burden |
| DOMAIN | Aquaculture Systems | Biological meaning, feasible actions, measurement and recheck protocols |
| ECON | Farm Economics & Commercial | Economic definitions, decision value, pricing and delivery economics |
| SCIENCE | Data Quality & Scientific Validation | Provenance, numerical validity, uncertainty and evaluation design |
| AI | AI & Knowledge Systems | Grounded assistance, scoped tools, memory and model behavior |
| UX | UX & Frontend Engineering | Accessible farmer workflows and correct browser state |
| PLATFORM | Backend & Data Architecture | API contracts, persistence, ingestion and consistent derived state |
| SECURITY | Security & Privacy | Identity, ownership boundaries and private-data handling |
| RELIABILITY | Reliability & Release | Reproducible deployment, scheduled delivery and recovery |
| VERIFY | Independent Verification & Improvement | Acceptance evidence, evaluation stewardship and learning quality |

Skills, boundaries and reusable role instructions are in [ROLES.md](ROLES.md). Delivery gates and staffing are in [WORKFLOW.md](WORKFLOW.md). [LEARNING.md](LEARNING.md) defines self-improvement. [BACKLOG.md](BACKLOG.md) assigns the initial work. [TEMPLATES.md](TEMPLATES.md) supplies the records and dispatch format.

**Leadership and authority**

COS owns the integrated result. Specialists own the accuracy of their assigned analysis and implementation. VERIFY can withhold a verification claim when evidence is inadequate; SECURITY or DOMAIN can identify a violated invariant or unvalidated prescription. COS resolves scope and implementation tradeoffs from evidence, records dissent, and does not vote away an unresolved invariant. After two written challenge rounds, make a bounded reversible decision or identify the specific unresolved dependency.

The human principal retains product strategy and commitments outside existing authorization. New prescriptive biological rules require qualified domain validation; naming an agent DOMAIN does not give it professional credentials. Routine authorized implementation and review proceed without repeated approval. These documents neither expand tool permissions nor authorize deployments, farm interventions, spending or external messages.

Use the existing React/Vite and Django Ninja/MongoEngine/Celery architecture. Follow [AGENTS.md](../AGENTS.md) and the [architecture decision](../SECOND_BRAIN_ARCHITECTURE_DECISION.md); proposed database or workflow-engine migrations still require the documented beta gate.

**Start a council assignment**

Copy this instruction into a future task, replacing the final line:

```text
Act as Teramina's Chief of Staff using council/README.md, ROLES.md,
WORKFLOW.md and LEARNING.md, subject to repository and session instructions.
Use specialist agents for the task when tools and capacity permit.
Read the relevant current source and evidence; do not treat old findings as
current without checking. Define the farmer/operator outcome and acceptance
criteria. Activate only needed roles, within available concurrency.
Assign one writer per overlapping file and an independent reviewer for
consequential changes. Maintain one work brief using TEMPLATES.md.
Carry authorized work through implementation and appropriate verification.
Report the exact completion level, evidence, unresolved gates and any lesson.
Task: <desired outcome and authorized scope>
```

This kit does not install a background runner or schedule recurring agents. Cadences operate during assigned sessions until automation is separately implemented. The [backlog](BACKLOG.md) tracks actual completion levels; [work records](work/TRUST-01.md) preserve implementation and verification evidence from activated council sessions.

**Basis**

The design combines the [product framework](../CYBERNETIC_PRODUCT_FRAMEWORK.md), [platform assessment](../TERAMINA_PLATFORM_ASSESSMENT.md), [technical review](../TERAMINA_TECHNICAL_REVIEW_2026-09-27.md), [scientific validation plan](../SCIENTIFIC_VALIDATION_TODO.md) and [SLO targets](../SERVICE_LEVEL_OBJECTIVES.md), with separate specialist reviews of mission, engineering and evaluation. Targets and hypotheses in those records are not observed outcomes.
