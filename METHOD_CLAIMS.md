# Method Claims and Pre-Declared Metrics

Phase 0 deliverable, 2026-11-12. Fixed in writing before any estimator code. This document makes the [METHOD_LEADER_PLAN.md](METHOD_LEADER_PLAN.md) claim falsifiable: every adjective has a metric, every metric has a threshold, every threshold is declared before results exist.

## 1. The claim

> Teramina operates the first pond-modeling system in which every model is admitted by pre-declared gates on withheld data, reports calibrated uncertainty, detects its own model failure, and improves itself through gated recursion — with every negative result preserved.

**Scope of the claim in Phase 1–2:** dissolved oxygen at one pond, one crop, single-compartment, sensor grain (15-minute) designed and daily grain (manual records) operable. Every claim beyond that scope requires its own gate (see §5).

## 2. Data grains

| Grain | Observation | Forecast horizons | Evaluation unit |
|---|---|---|---|
| Sensor | 15-minute DO/T rows from the oxygen worlds or a future live sensor | 3h, 6h, 12h, 24h | One planted world/cycle = one unit |
| Daily | Dawn DO + aeration hours + daily mean temperature, aggregated by `decision_twin` daily fallback | 1d, 2d, 3d | One cycle = one unit |

Dawn DO is defined as the minimum measured DO in the 04:00–06:00 local window; fallback to the minimum in 03:00–07:00; unavailable otherwise. Aeration hours are the sum of minutes with `aeration_state = true`, divided by 60.

## 3. Pre-declared metrics

All metrics are computed on **withheld data only** — partitions the estimator never saw during development or selection.

### 3.1 Forecast accuracy

| Metric | Definition | Gate (daily grain) | Gate (sensor grain) |
|---|---|---|---|
| MAE | Mean absolute error vs observed, per horizon | Beat persistence MAE by ≥ 5% with a paired 95% interval excluding zero | Same, per horizon |
| Bias | Mean signed error | \|bias\| ≤ 0.2 × persistence MAE | Same |
| 80% interval coverage | Fraction of held-out observations inside the forecast band | ∈ [0.72, 0.88] | ∈ [0.72, 0.88] |

Baselines, declared before any comparison: **persistence** (last observed value carried forward), **trailing trend** (7-day slope extended), **constant demand** (night-window L estimate held fixed, aeration supply applied — the aggregate-model baseline). A candidate must beat persistence; the constant-demand baseline is the diagnostic that separates "the balance helps" from "the balance is noise."

### 3.2 Model-failure detection (CUSUM)

| Metric | Definition | Gate |
|---|---|---|
| False-positive rate | Alarms per 100 days on null worlds (no planted change) | ≤ 1 per 100 days |
| Detection latency | Median steps from planted onset (drift / kLa failure / bias onset) to alarm | ≤ 24h at sensor grain; ≤ 2d at daily grain |

Tested on planted worlds with known onset times; the detector never sees those labels during tuning.

### 3.3 Decision robustness (reported, not gated in v1)

| Metric | Definition | Treatment |
|---|---|---|
| Decision-flip rate | Fraction of decision windows where the recommended action differs across plausible posterior draws | Reported per scenario; a gate is declared only when a real decision with consequences exists |

### 3.4 Evaluation protocol

- Within-cycle chronological embargo with label purge (the research engine's existing protocol, [experiments.py](core-be-teramina-main/teramina/research/experiments.py)); cycles/worlds are the independent units; per-unit normalization before averaging (no pooling of correlated rows).
- Measured-only mode remains available: unverified provenance rows never silently count as measurements.
- Coverage is reported per horizon and per unit; a single pooled number does not pass a gate.
- Reproducibility: every gate run stores seed, code revision, world parameters, and dataset hash. A gate run is repeatable or it did not happen.

## 4. The claim ladder (self-improvement)

| Level | Claim | Gate |
|---|---|---|
| L1 | Configuration search (estimator structure, priors, hyperparameters) beats baselines | §3.1 gates on withheld cycles, with frozen-proposer and random-search controls at matched budgets |
| L2 | Agent-proposed model components (typed data or sandboxed MicroPython) pass admission | Same gates on fresh tasks; protected regressions (no task worsens > 5% of its baseline loss) |
| L3 | Recursion advantage: the recursive arm beats both frozen proposer and random search on the final test | All prior gates, on task families not used in any selection step |

A level that fails is archived with its negative result; the active baseline is unchanged. This is the platform's existing RSI discipline, applied to pond models.

## 5. What the claim excludes

Causal biological discovery; decomposition of L_eff; survival estimation from DO; cross-pond or cross-farm generalization (untested until declared); commercial outcomes; any actuation. An excluded claim may be added later only through a new pre-declared gate — never by inference from a passing adjacent gate.

## 6. First gates to run (Phase 2)

1. Oxygen world admission audit: all mechanical invariants pass (see `research/oxygen_world_audit.py`).
2. Estimator vs the three baselines on withheld worlds, at both grains, with the §3.1 thresholds.
3. CUSUM FPR/latency on null and planted-change worlds, with the §3.2 thresholds.

A Phase-2 candidate is promoted only when all three pass; a failure is archived and the constant-demand baseline becomes the production reference.
