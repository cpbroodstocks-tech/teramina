# Method-Leader Plan

Active proposal, 2026-11-12. Replaces the conservative [DECISION_TWIN_ROADMAP.md](DECISION_TWIN_ROADMAP.md), per the owner's direction:

- **Method leader now, product-ready later.** Become the first validated, self-improving, uncertainty-honest pond-modeling system. The commercial track stays parked until a sensor-equipped pond exists — but nothing in this design blocks it.
- **Design for sensors, run on daily records now.** The observation contract, worlds and estimators are built at sub-daily grain first, with the existing manual daily-record path as a first-class fallback, not a separate design.

It extends [TERAMINA_RESEARCH_STRATEGY.md](TERAMINA_RESEARCH_STRATEGY.md) (Steps 4–6) and [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) (Stage 3), and reuses the deep-dive conclusions: keep the research substrate, rebuild the model core and surface, retire the legacy claim features.

## 0. The claim we intend to make — and defend

> Teramina operates the first pond-modeling system in which every model is admitted by pre-declared gates on withheld data, reports calibrated uncertainty, detects its own model failure, and improves itself through gated recursion — with every negative result preserved.

Each adjective is measurable, and the metric definitions are fixed before code (Phase 0):

| Adjective | What it means, operationally |
|---|---|
| **Validated** | Every model passes pre-declared gates on synthetic worlds with planted truth, then on withheld real windows, before it is shown to the owner as anything but an experiment |
| **Self-improving** | Candidate models are proposed by agents, compared against frozen-proposer and random-search controls at matched budgets, and accepted only on pre-declared gains without protected regressions |
| **Uncertainty-honest** | Every output carries provenance (`measured / derived / assumed / unknown`), posterior bands, and reported interval coverage; a narrow band is never treated as protection against a missing mechanism |
| **Pond-modeling system** | The three-layer architecture — knowledge graph organizes, dynamic models compute, state estimation updates — with a separate failure-detection subsystem |

The claim is deliberately **not**: commercial leadership, farmer ROI, causal biological discovery, decomposition of aggregate demand, or autonomous actuation. Those are parked, gated, or refused — and that restraint is part of why the claim is defensible.

## 1. Why this wins where the industry is weak

| Capability | Industry baseline (aqua vendors) | This system |
|---|---|---|
| Data provenance | Dashboards ingest whatever arrives | Cell/stream-level provenance, corrections, frozen snapshots |
| Calibration reporting | None published | Interval coverage per horizon, per cycle, on withheld data |
| Model-failure detection | Alarms on thresholds | CUSUM/regime monitors on model innovations, with declared FPR/latency |
| Decision accountability | Advice without a loop | Decision records: plan, assumptions, next check, reconciliation |
| Model improvement | Opaque retraining | Gated recursion with frozen/random controls and negative-result archives |
| Honest negatives | Hidden | Preserved and published — itself a differentiator |

No aquaculture vendor currently publishes interval coverage or model-failure statistics. The gap this plan targets is **trustworthy state estimation**, not bigger dashboards. Commercial leadership remains parked, but the architecture is sensor-ready so the transition is configuration, not rewrite.

## 2. The three layers, industry-grade

**Knowledge layer.** Extend Mnemon's `MemoryEntity`/`MemoryRelation` + cell provenance to sensor streams and interventions: typed records for pond, cycle, sensor, aerator, calibration event, feed event, exchange, and the relations between them, each with source, confidence and validity window. It organizes and cites; it never infers.

**Dynamic core — physics-informed hybrid.** Mechanistic oxygen balance as the prior:

```
dO/dt = kLa(t)·(O*(T,S) − O) + (Q/V)(O_in − O) + P(t) − R(t)
```

with learned residual corrections where the data supports them; per-pond kLa calibration (UKF first, `cmdstanpy` hierarchical fit when justified); single compartment first, multi-zone as a gated extension. The aggregate-demand discipline from the discussion holds: estimate L_eff = R − P from night windows; never decompose without independent evidence.

**State estimation.** Timestep-agnostic Bayesian state-space over `[O, L_eff, bias]` (biomass joins later as a separately reconciled estimator). Sensor-grain discretization (15-minute) and daily-grain discretization share one core; the data chooses the step. Outputs are bands with provenance, never point claims.

**Failure detection — a separate subsystem with its own gates.** CUSUM on innovations for drift; sensor-fault tests (saturation, freezing, reference disagreement); regime tests (algal crash, aeration loss). A detected mismatch degrades the affected forecast's status and opens the diagnostic ladder — it never silently re-tunes the model mid-crop.

## 3. Observation contract v3 — sensor-ready, daily-operable

The current spreadsheet contract (one row per cycle-day) becomes the **daily fallback** of a time-series contract:

| Stream field | Unit / form | Notes |
|---|---|---|
| `pond_id`, `cycle_id`, `ts` | ISO timestamp | Sub-daily or daily |
| `do_mg_l` | mg/L | With depth and probe identity |
| `temperature_c` | °C | Same timestamps as DO |
| `aeration_state` / `power_kw` | on/off or metered | The observability load-bearer for kLa and L |
| `feed_event_kg` | kg | Event or daily sum |
| `water_exchange_m3` | m³/day | Unlogged exchange masquerades as demand |
| `reference_do` | mg/L | Sporadic; separates sensor bias from demand |
| `sensor_calibration`, `sensor_fault` | events | Instrument change ≠ pond change |

Daily fallback rules: sub-daily data aggregates to the existing spreadsheet columns with derived provenance (dawn DO, daily mean, aeration hours); manual daily rows pass through unchanged. The same ingestion, snapshot, correction and idempotence machinery serves both grains.

**Synthetic sensor replay.** Oxygen worlds emit 15-minute streams into the *same* ingestion path that will later serve a real sensor pond — the "simulated device executor" idea from [CYBERNETIC_PRODUCT_FRAMEWORK.md](CYBERNETIC_PRODUCT_FRAMEWORK.md), revived for research. When a sensor pond arrives, integration is configuration.

## 4. The self-improving model library — the differentiator

The existing RSI machinery ([rsi.py](core-be-teramina-main/teramina/research/rsi.py), [code_rsi.py](core-be-teramina-main/teramina/research/code_rsi.py)) is pointed at pond models:

- **Genome** = typed model configuration (states, priors, structure flags, hyperparameters), validated data — never executable code at level 1.
- **Proposers** = local mutation and the AI proposer; **arms** = recursive, frozen proposer, random search; **tasks** = disjoint cycles/worlds; **gates** = pre-declared loss reduction plus protected regressions, final test evaluated only after search stops.
- **Code level** = WASM-sandboxed MicroPython for model components, reusing the code-evolution runner; accepted artifacts never auto-promote to operational code.
- **Claim ladder:** L1 — configuration search beats baselines on withheld cycles; L2 — agent-proposed components pass gates; L3 — recursion advantage over frozen proposer and random search. Each level is a separate evidence gate.

The project's own history — recursion tied random search; every memory-transfer candidate failed its gate — is not an obstacle to this plan, it is the plan's credibility: the machinery already refuses to report wins that don't survive controls, and honest negatives are part of the publication story.

## 5. The validation pyramid

1. **Synthetic worlds, planted truth.** Oxygen worlds at sensor grain: diurnal photosynthesis, random-walk L_eff, drift change, sensor bias, kLa error, algal-crash regime, multi-zone mismatch. Admission audit mirrors [farm_model_audit.py](core-be-teramina-main/teramina/research/farm_model_audit.py).
2. **Baselines.** Persistence, trailing trend, constant-demand; declared per horizon before results.
3. **Metrics.** MAE/RMSE by horizon; 80% interval coverage; detection latency and false-positive rate; decision-flip rate; per-cycle normalization with cycles as independent units.
4. **Daily-grain real records.** The A6/A8-class data path runs the same estimators at daily grain; gates vs baselines; biological-validity labels remain `not established`.
5. **Sensor-grain real data.** Activated the moment a sensor-equipped pond exists; parked until then.

## 6. The decision surface (product-ready later)

North stars: **state before screens; trajectory before snapshot; uncertainty before false precision; margin before maximum; control loop before advice.** Components (sensor-grain designed, daily-grain operable): Oxygen State Card, L_eff demand band with the aeration log drawn beneath, forecast band with the assumed plan printed on the chart, flags row (CUSUM / stale sensor / unlogged aeration / assumption alert), next-best-check list ranked by decision impact, scenario compare with a robust-outcome row, decision record and reconciliation. Every chart shows measured vs estimated and data age. Legacy dashboards move behind an explicit "not biologically validated" banner. `/dashboard/research` remains the machinery view until the decision surface earns the default slot.

## 7. Phased roadmap with gates

| Phase | Deliverable | Evidence gate to advance |
|---|---|---|
| **0. Claims and metrics** | `METHOD_CLAIMS.md`: the falsifiable claim, the metric table, the claim ladder | Metrics fixed in writing before any code |
| **1. Contract v3 + replay** | Time-series schema, daily fallback, synthetic sensor replay into the real ingestion path | Import/idempotence/correction tests pass at both grains |
| **2. Oxygen worlds** | Sensor-grain worlds with planted mechanisms + admission audit + baselines | Worlds reproduce planted truth; baselines measured |
| **3. Estimator v1** | Timestep-agnostic UKF `[O, L_eff, bias]`, physics-informed prior, CUSUM monitor | Beats baselines with declared coverage and detection metrics on withheld worlds |
| **4. Daily-grain real records** | Same estimator at daily grain vs persistence on held-out windows | Declared gate passes — or negative result archived, baseline retained |
| **5. Self-improvement loop** | RSI applied to the model library, claim ladder L1–L3 | Each level's gate passes on fresh tasks, with frozen/random controls |
| **6. Decision surface** | State card, scenario compare, decision record, reconciliation | Owner completes real decision cycles with recorded effort/consequence |
| **7. Sensor-readiness contract** | Schema, probe/calibration requirements, replay-to-live transition plan | A sensor pond can onboard by configuration alone |
| **8. Expansion** | Biomass/survival reconciliation (audited `WeightKalman` revival), multi-zone, feeding economics | Each output independently validated; none before prior gates |

Negative results at any phase are valid and preserved. The baseline stays until a gate passes.

## 8. What this deliberately does not claim

Commercial leadership; farmer ROI; causal biological discovery; decomposition of aggregate demand; autonomous actuation; cross-farm generalization until tested. Every one of these has a reactivation condition, and none is silently assumed.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Claim creep ("top the industry" becomes marketing) | The claim ladder and pre-declared metrics; every public statement cites its gate evidence |
| No sensor pond ever arrives | The daily-grain path still yields the validated claim at its grain; sensor-readiness remains configuration, not sunk cost |
| Recursion fails to beat controls (project history suggests it may) | Negative results are preserved and published; the system's honesty is itself the differentiator |
| Over-engineering before data | Every phase gated; worlds and estimators share one core across grains |
| Sensor-grain data quality (bias, drift, gaps) | Calibration/fault events are first-class records; failure detection is a separate gated subsystem |

## 10. First three tasks

1. Write `METHOD_CLAIMS.md`: the falsifiable claim, the metric table, and the claim ladder (Phase 0 deliverable).
2. Observation contract v3: time-series schema, daily fallback aggregation rules, and the synthetic sensor replay harness (worlds → 15-minute streams → the existing ingestion path).
3. Oxygen world v1 at sensor grain with an admission audit, plus the timestep-agnostic UKF estimator and CUSUM skeleton in `decision_twin/services/`.

## 11. Long-term track: the in-house valued knowledge graph

Owner direction: a home-built knowledge graph in which variables/states connect through valued edges, growing from a few triples to many variables. **Feasibility verdict: infrastructure — high; honest edge population — medium and data-bound; edge-structure learning — low-to-medium, synthetic-first.** The triple pattern (entity–relation–entity) is the standard model; the innovation is not the graph, it is carrying uncertainty and provenance on every edge and compiling the graph into the dynamic core.

Three sub-layers:

- **Semantic KG.** Typed triples with units, provenance, validity windows — extends the existing `MemoryEntity`/`MemoryRelation`. It organizes and cites; it never infers. Vocabulary aligns with AGROVOC / SAREF4AGRI where those exist; the schema stays in-house for full versioning and correction integration with the research substrate.
- **Valued causal edges.** Each edge carries: direction, signed weight, an uncertainty interval, provenance (`measured / fitted / assumed / literature`), and a source citation. This is the honest FCM — point weights with no provenance are the classic FCM trap, a plausible-looking graph with arbitrary numbers.
- **Executable compilation.** The valued graph compiles into a dynamic system: an FCM is a linear state-space iteration, a dynamic Bayesian network is its probabilistic form. All identifiability rules from this plan apply unchanged — more edges means more parameters competing for the same information, and graph connectivity alone does not establish that hidden states are recoverable. An observability-analysis tool reports which edges are identifiable given the planned sensors.

**The payoff:** the graph becomes the model-configuration language of the self-improvement loop. The RSI genome is a graph structure plus edge priors; agents propose edges; synthetic worlds with planted truth evaluate them; the standard gates apply. This unifies the knowledge layer and the dynamic layer into one versioned, auditable artifact.

**Admission rule:** an edge enters the executable graph only with a provenance label and an uncertainty; edges that fail identifiability checks remain in the semantic layer as organizational relations, never as simulated influences. The graph grows one honest edge at a time — that is what keeps it a knowledge graph instead of a decorated guess.
