# Teramina

Personal, software-only aquaculture research platform. The owner is the sole user and supplies operational data through Excel and Google Sheets.

The active direction is the [method-leader plan](METHOD_LEADER_PLAN.md): build the first validated, self-improving, uncertainty-honest pond-modeling system, designed at sensor grain and operated today on manual daily records. Commercial validation and hardware integration remain parked; nothing in the architecture blocks them.

The repository was cut down on 2026-11-12 to a fresh skeleton: the research substrate (import contract, provenance, frozen snapshots, experiments, gated agent improvement) and its tests were carried over; the legacy commercial modules (dashboards, Mnemon, billing, advisory, demo seeding, regional data) were archived to git tag `archive/pre-method-leader-2026-11-12` and removed from the working tree.

## Projects

- `fe-teramina-main/` - React + Vite frontend (research workspace, sign-in).
- `core-be-teramina-main/` - Django + Django Ninja backend.

## Current documentation

- `METHOD_LEADER_PLAN.md` - active plan: the falsifiable claim, three layers, sensor-grain contract, self-improving model library, phased gates, and the valued knowledge-graph track.
- `DECISION_TWIN_ROADMAP.md` - superseded conservative-scope analysis (variable inventory, retire/park list).
- `TERAMINA_RESEARCH_STRATEGY.md` - mission, Excel/Sheets input contract, learning loops and staged agent-improvement plan.
- `DEVELOPMENT_PLAN.md` - delivery order, usefulness gates and execution evidence.
- `RESEARCH_WORKSPACE.md` - implemented Excel/Sheets workflow, experiment methodology, validation and remaining stages.
- `ARTIFICIAL_WORLD_RESEARCH.md`, `FARM_MODEL_SIMULATION.md`, `CUMULATIVE_LEARNING.md`, `TEMPORAL_LEARNING.md`, `SENSITIVITY_LEARNING.md` - simulation and learning studies with their evidence.
- `RSI_IMPLEMENTATION.md`, `CODE_RSI_DEVELOPMENT.md` - gated recursive agent improvement.
- `SECOND_BRAIN_ARCHITECTURE_DECISION.md` - retained starting stack and migration gate.
- `CYBERNETIC_PRODUCT_FRAMEWORK.md` - historical farm-operations direction; reusable state/trajectory/margin/uncertainty concepts.
- `DEPLOYMENT.md`, `OPERATIONS_RUNBOOK.md`, `SERVICE_LEVEL_OBJECTIVES.md`, `LOCAL_DEVELOPMENT.md`, `IMPLEMENTATION_VALIDATION.md` - operations and verification.

## Backend

```bash
cd core-be-teramina-main
python3.11 -m venv .venv
. .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
python manage.py runserver
pytest -q tests/research tests/test_scientific_validation.py tests/test_harvest_and_formulas.py \
  tests/test_cycle_state.py tests/test_observation_import.py tests/test_auth_bearer.py tests/test_firebase_auth.py
python manage.py check --deploy
```

API docs are available at `/api/docs` when running locally. Health checks are available at `/health/`.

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

Set either `MONGODB_URI` or the `MONGOATLAS_*` variables. `MONGODB_URI` is preferred for deployments and CI. Keep `.env` files and service account credentials out of git.

## Frontend

```bash
cd fe-teramina-main
yarn install
yarn dev
yarn lint
yarn typecheck
yarn test
yarn build
```

Required production environment:

```bash
VITE_ENDPOINT=https://your-api-host/api
```

Do not set `VITE_DEV_TOKEN` outside local development.

## Quality gates

Before merging production-bound work:

```bash
cd fe-teramina-main && yarn lint && yarn typecheck && yarn test && yarn build
cd ../core-be-teramina-main && pytest -q tests/research tests/test_scientific_validation.py tests/test_harvest_and_formulas.py tests/test_cycle_state.py tests/test_observation_import.py tests/test_auth_bearer.py tests/test_firebase_auth.py && python manage.py check --deploy
```

## Retired (archived, recoverable)

Everything removed on 2026-11-12 lives in git history and tag `archive/pre-method-leader-2026-11-12`: commercial modules, legacy dashboards, Mnemon, billing, advisory, demo seeding, feeding/harvest applications, regional location data, and the desktop app. The untracked desktop directory was backed up to `/tmp/teramina-desktop-backup` before removal. `research_examples/` evidence archives were preserved in the working tree.
