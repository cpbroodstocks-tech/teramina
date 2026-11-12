# Decision Twin Roadmap

**Superseded 2026-11-12** by [METHOD_LEADER_PLAN.md](METHOD_LEADER_PLAN.md), per the owner's direction: method leader now, product-ready later; sensor-grain design operated on daily records today. Retained for its conservative-scope analysis — the variable inventory, data contract v2 columns, retire/park list, and the refactor-vs-rewrite argument all carry over into the new plan.

Proposal, 2026-11-12. Written after the deep-dive review of the codebase and the pond-twin discussion (effective states, state-space estimation, decision relevance, robust decisions, model-failure detection). It extends, and does not supersede, [TERAMINA_RESEARCH_STRATEGY.md](TERAMINA_RESEARCH_STRATEGY.md) and [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md). It answered one question: given the current platform, what is the fastest honest path to a decision twin for one bounded question, and what changes across concept, stack, data, user flow and UI?

## 0. Rework from zero, or refactor? Neither — split the difference

The deep dive separates the codebase into three layers of very different quality:

| Layer | Assessment | Decision |
|---|---|---|
| **Research substrate** — input contract, cell provenance, frozen snapshots, corrections, dev/selection/test embargo, withheld tests, artificial-worlds harness, gate culture, negative-result archives | Exceptional and rare; the platform's main asset. 797 backend / 252 frontend tests protect it | **Keep, unchanged** |
| **Domain formula stack** — ADG growth, population = stocking × supplied survival, feed tables, harvest optimizer, Prophet bands, WQI | Conditional scenario calculators with unestablished biological validity; the project's own audit says so ([FARM_MODEL_SIMULATION.md](FARM_MODEL_SIMULATION.md)) | **Rework** — demote to labeled assumptions inside the new core, or park |
| **Product surface** — legacy dashboards, commercial modules, Mnemon chat | Built for the parked customer/hardware mission; mismatched to a single researcher-owner | **Rebuild the surface**; retire claim-carrying pages to a parked section |

So: **rebuild the model core and the product surface, keep the research substrate, retire (not delete) the legacy claim features.** A greenfield rewrite would discard the exact machinery the new direction needs; a pure incremental refactor would keep the legacy biological claims alive. This is a refactor with a hard cut.

## 1. Conceptual reframe

From: *"a research workspace that helps the owner understand records."*
To: *"a decision twin that supports one bounded decision per crop, and is honest about what it estimates."*

**The first bounded question** (candidate, to be fixed in the scoping doc):

> Given the planned aeration and feeding for the next 1–3 days, where is dissolved oxygen heading, would a change to the plan be worth making, and what should be measured next?

Design principles carried from the discussion:

1. **Effective states over complete biology.** Estimate net demand L_eff = R_total − P; never decompose it without independent evidence.
2. **Decision relevance is the selection criterion** for what to model and what to measure.
3. **Uncertainty is a first-class output** — bands, provenance, interval coverage — not decoration.
4. **Observability by design:** logged interventions (aeration state) are what make L identifiable at all.
5. **Synthetic-first:** every estimator must pass planted-truth worlds before touching real records.
6. **Honest labels:** `measured / derived / assumed / unknown` on everything, including model states.
7. **Gate culture:** pre-declared metrics; the baseline is retained on failure; negative results are archived.

**Non-goals (unchanged):** continuous sensors and hardware, autonomous actuation, farmer onboarding, commercial validation. The daily-grain version is deliberately buildable from manual Excel/Sheets records.

**Three layers, kept from the discussion:**

- **Knowledge layer** — Mnemon `MemoryEntity`/`MemoryRelation` + cell provenance. Organizes; never infers.
- **Dynamic model** — the oxygen balance core (new).
- **State estimation** — EKF over `[O, L_eff]` plus a CUSUM residual monitor (new).

## 2. The model core

Oxygen balance at the data's grain (daily):

```
O_{t+1} = O_t + G_t - L_t      L_t = R_total - P
```

Identified from **night/dawn windows**, where P ≈ 0 and the aggregate is recoverable. States: `[O, L_eff]`, plus an optional sensor-bias state once reference checks exist. Process: L_eff as a slow random walk; observation: daily dawn DO. Outputs: L_eff band, 1–3-day forecast band under the logged plan, CUSUM flags, and an explicit assumption record (kLa value, aeration hours used).

**What we refuse to estimate:** the decomposition of L into shrimp/plankton/microbe/sediment; survival from DO alone. Biomass remains a separate estimator reconciled at sampling/harvest.

**The identifiability structure is documented, not hidden:** constant kLa/sensor-bias confounding is harmless for short-horizon forecasts under similar operations, and disqualifying for aeration-schedule economics. The first release claims only the former.

## 3. Tech stack (and the bets it implies)

**Keep:** Django Ninja, MongoEngine/MongoDB, Celery/Redis, Pandas/NumPy/SciPy, React/Vite, MUI, ECharts, TanStack Query, Zustand.

**Add: nothing new initially.** The EKF is ~150 lines over SciPy; CUSUM ~50. `cmdstanpy` is already in the locked environment for later Bayesian calibration, but stays behind a measured need. No Postgres/TimescaleDB/pgvector/Temporal migration — the existing [SECOND_BRAIN_ARCHITECTURE_DECISION.md](SECOND_BRAIN_ARCHITECTURE_DECISION.md) gate still applies.

**New module:** `decision_twin/` following the standard layered pattern (`models.py / schemas.py / services.py / controllers.py / api.py`), holding the balance core, the estimator, the CUSUM monitor, and the decision record. Oxygen worlds live under `research/` beside `farm_model_worlds.py`.

**Frontend:** one new feature directory `features/decision-twin/`, plus extension of the existing `features/today/`. Legacy dashboard widgets move to a parked section.

## 4. Data contract v2

Add to the spreadsheet contract (one row per cycle-day, extending [RESEARCH_WORKSPACE.md](RESEARCH_WORKSPACE.md)):

| New column | Why it is load-bearing |
|---|---|
| `aeration_hours` (or aerator state log) | G_t observability; without it L is unidentifiable on that day |
| `reference_do` | Separates sensor bias from real demand change |
| `do_time_of_day` (or `dawn_do` flag) | Night-window identifiability |
| `water_exchange_m3` | Part of G_t; unlogged exchange masquerades as demand |
| `sensor_calibration` / fault events | Separates instrument change from pond change |

Existing `do_mg_l`, `temperature_c`, `feed_given_kg` are unchanged. Provenance labels extend to the new columns; idempotence, corrections and freeze semantics reuse the existing machinery.

## 5. User flow (owner is the sole user)

1. **Open Today** → Oxygen state card per active pond: current DO with age/provenance, L_eff band trend, 1–3-day forecast under the logged plan, flags (CUSUM alarm, stale sensor, unlogged aeration day, assumption alert).
2. **A question matters** → Scenario compare: A/B aeration or feeding change vs status quo → outcome table (expected DO floor, coverage across plausible demand paths, cost delta, and "what this comparison assumes").
3. **Record the decision** → minimal decision record: question, chosen plan, assumptions, next-check date → reminder via the existing task/timeline machinery.
4. **Reconcile later** → what actually happened vs the forecast; was the plan changed; CUSUM events; an explicit "was this useful?" note (the [usefulness record](DEVELOPMENT_PLAN.md) format).
5. **Weekly** → learning summary: detection log, whether the twin beat persistence on held-out days, proposed model changes vs baselines.

The research workspace stays as the machinery view (imports, experiments, RSI). The decision view is the owner's daily surface. `/dashboard` keeps redirecting to the research workspace until the decision view earns the default slot.

## 6. UI/UX

North stars (carried from the parked [CYBERNETIC_PRODUCT_FRAMEWORK.md](CYBERNETIC_PRODUCT_FRAMEWORK.md)): **State before screens; Trajectory before snapshot; Uncertainty before false precision; Margin before maximum; Control loop before advice.**

Components:

- **Oxygen State Card** — measured DO (dot, with age) vs estimated state (band); no fake precision.
- **Demand band** — L_eff posterior band over the last 7–14 days, with the aeration log drawn underneath.
- **Forecast band** — 1–3 days, with the assumed operating plan printed on the chart itself.
- **Flags row** — CUSUM alarm, stale sensor, unlogged-aeration day, assumption alert; each flag links to the check that resolves it.
- **Next-best-check list** — ranked by which measurement would most change the decision (the §5 diagnostic ladder, operationalized).
- **Scenario compare** — A/B table with a robust-outcome row ("across the plausible demand paths, plan B keeps DO above the floor on X of N").
- **Decision record + reconciliation** — minimal forms, timeline-integrated.

ECharts bands and MUI already exist; no new design system. Every chart shows provenance (measured vs estimated) and data age. Legacy dashboards get an explicit "not biologically validated" banner in a parked section, then retire as their functions migrate.

## 7. Phased roadmap with gates

| Phase | Deliverable | Evidence gate to advance |
|---|---|---|
| **0. Scoping doc** | The one question, the DO floor, pre-declared metrics (horizon MAE vs persistence, 80% interval coverage, CUSUM FPR/latency on planted worlds, decision-flip rate) | Metrics fixed in writing before any code |
| **1. Input contract v2** | New columns + provenance + idempotence tests | Extended import tests pass; unlogged-aeration days warn, never impute |
| **2. Synthetic oxygen worlds** | Planted L processes (random walk, drift change, sensor bias, kLa error, regime crash) + admission audit of the balance equation; estimator + CUSUM evaluated there | L recovered within declared tolerance; drift detected at declared FPR/latency; persistence baseline declared |
| **3. Daily-grain estimator on real records** | Held-out window evaluation vs persistence; interval coverage reported | Beats persistence on the declared metric with declared coverage — or archive the negative and keep persistence |
| **4. Decision support UI** | State card, scenario compare, decision record, reconciliation; usefulness records | Owner completes one real decision cycle with recorded effort and consequence |
| **5. Expand** | Biomass/survival reconciliation (revive `WeightKalman` after audit), feeding economics | Each new output independently validated; none before Phases 3–4 gates pass |
| **6. Automate proven work** | Assistant selects tools; CUSUM-driven reminders ([DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) Stage 4) | Lower total owner effort on fresh tasks without losing grounding or uncertainty |

Negative results at any phase are valid outcomes. The baseline stays until a gate passes — this is the platform's existing culture, applied to the twin.

## 8. Retire / park list

- Legacy forecast dashboards (Prophet ABW, bootstrap bands) → parked with banner; their honest successor is the twin's forecast band.
- WQI scoring dashboard → parked (scoring without validation).
- Harvest simulator → reframe as a decision-record tool over the honest substrate, or park until biomass reconciliation exists.
- Feeding ML service → keep, explicitly labeled historical feeding imitation.
- Commercial modules → already parked; leave archived.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Daily grain too coarse for the question | Scope to 1–3-day horizon + dawn DO; a negative result is an acceptable outcome |
| Sensor bias absorbed into L_eff | `reference_do` column + optional bias state; alarms say "effective demand changed" and route to the diagnostic ladder |
| Unlogged aeration days corrupt estimation | Import warning; those days are excluded from demand estimation, never silently imputed |
| The estimator claims more than it knows | Provenance labels, "not biologically validated" labels, gate culture |
| Owner effort grows instead of shrinking | Usefulness record tracks total effort; Phase 6 requires measured reduction |

## 10. First three tasks

1. Write `DECISION_SCOPING.md`: the question, the DO floor, the pre-declared metrics (Phase 0 deliverable).
2. Extend the input contract with the Phase-1 columns and tests in `research/inputs.py` plus the workspace UI mapping fields.
3. Build the first oxygen world (planted L random walk + drift) in `research/` beside `farm_model_worlds.py`, with an admission audit mirroring `farm_model_audit.py`, and an EKF + CUSUM skeleton in `decision_twin/services/estimator.py`.
