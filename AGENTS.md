# AGENTS.md

This file provides guidance to Codex (Codex.ai/code) when working with code in this repository.

## Behavioral Guidelines

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

---

## Repository Structure

Teramina is a personal, software-only aquaculture research platform, cut down on 2026-11-12 to the research substrate. The active direction is `METHOD_LEADER_PLAN.md`: a validated, self-improving, uncertainty-honest pond-modeling system, designed at sensor grain and operated today on manual daily records. Follow the plan's phased gates; commercial validation and hardware integration remain parked. Retired modules live in git history and tag `archive/pre-method-leader-2026-11-12`; restore from there only with a demonstrated need.

- `fe-teramina-main/` — React 18 + Vite frontend
- `core-be-teramina-main/` — Django + Django Ninja backend

---

## Frontend (`fe-teramina-main/`)

**Stack:** React 18, Vite 6, MUI 9, Firebase auth, Axios, TanStack Query, Zustand, React Hook Form + Zod, i18next, ECharts, React Router 7, Vitest/MSW

### Commands

```bash
yarn install       # Install dependencies
yarn dev           # Dev server with HMR
yarn build         # Production build (outputs to dist/)
yarn lint          # ESLint check
yarn lint:fix      # Auto-fix lint issues
yarn typecheck     # TypeScript check
yarn test          # Vitest test suite
```

### Architecture

```
src/
├── features/       # Feature-owned pages, components, query hooks, schemas (research, auth, user)
├── pages/          # Route-level shims (signin, signup, notfound, home)
├── components/     # Reusable presentational components
├── hooks/          # Custom hooks (useFirebase, useLocalStorage, etc.)
├── lib/            # Shared runtime libraries such as query client
├── store/          # Zustand stores
├── routes/         # Route definitions
├── theme/          # MUI theme customization
├── helper/         # Utility functions
├── locales/        # i18n translation files
├── libraries/      # Custom library wrappers
└── tests/          # Vitest, React Testing Library, MSW tests
```

**State management** uses TanStack Query for server state and Zustand for client state. Avoid reintroducing Context stores for data fetching or global UI state.

**Path aliases** are configured in `vite.config.js` and `tsconfig.json`: `components`, `features`, `helper`, `hooks`, `lib`, `libraries`, `locales`, `pages`, `routes`, `store`, `theme`.

The frontend serves one primary surface today: the research workspace at `/dashboard/research`. The decision-twin surface from `METHOD_LEADER_PLAN.md` Phase 6 will be a new feature directory when its gates are reached.

---

## Backend (`core-be-teramina-main/`)

**Stack:** Django 5.2, Django Ninja, Pydantic 2, MongoEngine/MongoDB, Celery + Redis, Pandas/NumPy, Google Cloud Storage, Firebase Admin SDK, Sentry

### Commands

```bash
pip install --require-hashes -r requirements-dev.lock

python manage.py runserver                 # Dev server
python manage.py check                     # Django checks
python manage.py check --deploy            # Production deployment checks
python -m pytest -q                        # Full kept test suite (see README for the focused list)
```

API docs are available at `/api/docs` when running locally. Health checks are available at `/health/`.

### Architecture

All modules follow the same layered pattern:

```
<module>/
├── models.py       # MongoEngine document models
├── schemas.py      # Pydantic request/response schemas (Django Ninja)
├── services.py     # Business logic
├── controllers.py  # Django Ninja route handlers
└── api.py          # Router registration
```

Kept modules:

| Module | Responsibility |
|--------|----------------|
| `authentication/`, `user/` | Firebase-based auth, session tokens, profile |
| `farm/`, `pond/`, `cycle/` | Core domain entities |
| `cycle_data/` | Time-series water & farm data per pond, provenance and freshness |
| `research/` | Versioned Excel/Sheets inputs, experiments, forecast-policy search, recursive configurations and sandboxed MicroPython source evolution on synthetic benchmarks |
| `decision_twin/` | Contract-v3 time-series ingestion (idempotent, history-preserving corrections), daily-fallback aggregation, synthetic sensor replay |
| `scientific_validation/` | Leakage-controlled backtesting baselines and completed-cycle exports |
| `formulas/` | Growth/population/biomass/feed scenario calculators — **audit-only**: the farm-model audit (`FARM_MODEL_SIMULATION.md`) admits them only as conditional scenario generators, not pond biology |
| `helpers/` | Shared utilities, data preprocessing, admission-audited management commands |

**Retired modules** (dashboards, Mnemon, feeding/harvest apps, google_sheets app, billing, advisory, benchmark, pl_report, summarize, water_quality_dashboard, data_generator beyond the kept utils) live in git history. Do not re-add them without a demonstrated need and a plan note.

`cycle_data/services/cycle_data_service.py` ingests validated raw rows with observation metadata only; derived series and forecasts are produced by the research module from frozen dataset versions.

**Settings** (`teramina/settings.py`): MongoDB, Firebase Admin SDK, Google Cloud Storage, Redis/Celery, CORS/CSRF, Sentry, and production security settings are configured via environment variables. Do not relax production env validation without a deployment reason.
