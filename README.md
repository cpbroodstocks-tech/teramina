# Teramina

Combined repository for Teramina, a personal aquaculture research platform built on its existing shrimp farming software.

The active mission is software and AI research with aquaculture as the domain. The project owner is the intended user and supplies operational data, primarily through Excel and Google Sheets, along with questions and corrections. Agents may draw on external research. Development will progress from reproducible experiments to measured improvement of models, tools and the research agents themselves. Farmer adoption, product–market fit, commercial validation and hardware integration are outside the current scope. Start with the [research strategy and development sequence](TERAMINA_RESEARCH_STRATEGY.md). The first research workspace is implemented at `/dashboard/research`, with spreadsheet snapshots, persisted experiments, bounded forecast-policy improvement and recursive agent-configuration trials. See the [workspace runbook](RESEARCH_WORKSPACE.md) for operation and current limits; the new [code-evolution development mode](CODE_RSI_DEVELOPMENT.md) runs synthetic research tasks without owner uploads.

The [development plan](DEVELOPMENT_PLAN.md) now prioritizes personal usefulness: understand one cycle, compare and reuse analyses, support a bounded decision, then automate proven work. The owner is the sole intended user. The workspace includes saved cycle reviews and matching-culture-day comparisons with measurement-history labels, source-linked weight changes and explicitly interpreted daily-feed sums. Agents reviewed the original A6/A8 records and independently checked calculations and sources before comparisons; owner time savings and decision benefits remain unassessed. Further agent research follows demonstrated needs of this workflow.

## Projects

- `fe-teramina-main/` - React + Vite frontend.
- `core-be-teramina-main/` - Django + Django Ninja backend.

## Current Documentation

- `TERAMINA_RESEARCH_STRATEGY.md` - active mission, Excel/Google Sheets input contract, first-principles assessment, research references, architecture and staged agent-improvement plan.
- `DEVELOPMENT_PLAN.md` - current delivery order, cycle-review release, usefulness gates and execution evidence.
- `ARTIFICIAL_WORLD_RESEARCH.md` - standalone hidden-world experiments, falsifiable findings, memory-transfer controls and the retained negative first pilot.
- `FARM_MODEL_SIMULATION.md` - audit and restricted simulator adapter for the existing growth, population, biomass and feeding models.
- `CUMULATIVE_LEARNING.md` - uncertain farm scenarios, reusable experimental evidence, reserved transfer evaluation and qualified A6/A8 record checks.
- `TEMPORAL_LEARNING.md` - follow-up comparing active selection, temporal applicability checks and bounded memory guidance on fresh scenarios.
- `SENSITIVITY_LEARNING.md` - confidence-triggered temporal checks, signal selection and bounded retries; improved novel rejection with a query-cost tradeoff, so the baseline is retained.
- `CODE_RSI_DEVELOPMENT.md` - standalone synthetic benchmarks, isolated agent-code execution, recursive source versions and development evidence.
- `RSI_IMPLEMENTATION.md` - working agent-configuration recursion, protected evaluation, comparison controls, lineage, continuation and rollback.
- `RESEARCH_WORKSPACE.md` - implemented Excel/Sheets workflow, experiment methodology, local execution, validation and remaining research stages.
- `IMPLEMENTATION_VALIDATION.md` - trustworthy operations changes, compatibility, operator commands, and outstanding field/deployment gates.

- `AGENTS.md` - engineering guidance and current architecture notes.
- `CYBERNETIC_PRODUCT_FRAMEWORK.md` - historical farm-operations direction and reusable evidence/decision concepts; customer and hardware goals are superseded.
- `TERAMINA_COMMERCIAL_LAYER_DEV_PLAN.md` - parked commercial track and existing capability reference.
- `COMMERCIAL_LAYER_MANUAL_QA.md` - seed, manual access, advisory intake, and report-delivery QA checklist.
- `MNEMON_DEV_PLAN.md` - existing MongoEngine Mnemon implementation reference; research priorities now follow the research strategy.
- `MNEMON_BETA_TODO.md` - historical farmer-beta checklist.
- `MNEMON_BETA_RUNBOOK.md` - retained smoke test, backfill, Celery, and rollout reference.
- `SECOND_BRAIN_ARCHITECTURE_DECISION.md` - retained starting stack and research-based architecture experiment gate.
- `GOOGLE_SHEETS_INTEGRATION_TODO.md` - remaining Google Sheets hardening work.
- `GOOGLE_SHEETS_MANUAL_QA.md` - manual QA checklist for real Google Sheets sync.
- `DEPLOYMENT.md` - production deployment checklist and required secrets.
- `LOCAL_DEVELOPMENT.md` - clean local setup and verification path.
- `OPERATIONS_RUNBOOK.md` - health, backup/restore, alerting, rollback, and rotation procedures.
- `SERVICE_LEVEL_OBJECTIVES.md` - initial beta reliability objectives and error budget.

## Frontend

```bash
cd fe-teramina-main
yarn install
yarn dev
yarn lint
yarn typecheck
yarn test
yarn test:coverage
yarn build
yarn bundle:check
```

Required production environment:

```bash
VITE_ENDPOINT=https://your-api-host/api
```

Do not set `VITE_DEV_TOKEN` outside local development.

## Backend

```bash
cd core-be-teramina-main
python3.11 -m venv .venv
. .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
python manage.py runserver
pytest -q --cov=teramina --cov-fail-under=57
python manage.py check --deploy
```

Required production environment includes:

```bash
DJANGO_SECRET_KEY=
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=
JWT_SECRET_KEY=
MONGODB_URI=
CORS_ALLOWED_ORIGINS=
CSRF_TRUSTED_ORIGINS=
```

Set either `MONGODB_URI` or the `MONGOATLAS_*` variables. `MONGODB_URI` is preferred for deployments and CI because it supports both `mongodb://` and `mongodb+srv://` connection strings.

Keep `.env` files and service account credentials out of git.

## Quality Gates

Before merging production-bound work:

```bash
cd fe-teramina-main && yarn lint && yarn typecheck && yarn test:coverage && yarn build && yarn bundle:check
cd ../core-be-teramina-main && pytest -q --cov=teramina --cov-fail-under=57 && python manage.py check --deploy
```

The frontend uses Yarn as the lockfile source of truth.
