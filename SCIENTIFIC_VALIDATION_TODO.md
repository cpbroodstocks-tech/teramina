# Teramina Scientific Validation Todo

## Goal

Do not describe a harvest scenario as biologically or economically optimal until
calculation integrity, retrospective validation, calibrated uncertainty, and a
prospective field evaluation have all passed.

## Gate 0: Calculation Integrity

- [x] Remove unseeded randomness from production harvest candidates.
- [x] Bound the candidate-date search to a deterministic weekly grid within
  the final 60 forecast days.
- [x] Prevent harvest quantities from exceeding the living population.
- [x] Make the terminal event harvest all remaining population.
- [x] Apply forecast survival to the population remaining after harvest.
- [x] Stop recurring operating costs after terminal harvest.
- [x] Prevent price interpolation outside the supported size table.
- [ ] Replace the temporary 25% partial-harvest policy with a domain-calibrated
  action grid.
- [ ] Calibrate the temporary weekly decision interval against operational and
  market constraints.
- [x] Return and persist generated harvest quantities in kilograms, while
  retaining population counts only inside the optimizer.
- [x] Add explicit `CostData.cycle_id`, compatibility reads, cycle-scoped
  writes, and a dry-run-by-default backfill command.
- [ ] Run `backfill_cost_cycle_ids --apply` against each deployment, verify the
  result, then remove the legacy `farm_id=cycle_id` fallback.
- [x] Store the model version, input snapshot, price source date, cost source
  date, and assumptions with every recommendation.
- [x] Change product wording from "Model Optimal" to "Experimental modeled
  scenario" until all release gates pass.

## Gate 1: Retrospective Biological and Economic Validation

- [x] Create a versioned completed-cycle export contract with farm, pond,
  observations, harvests, costs, and source timestamps.
- [ ] Extend the completed-cycle dataset with production system, season,
  stocking and seed provenance, measurement methods, interventions, and
  explicit realized price provenance.
- [x] Define canonical export units, null handling, and explicit placeholders
  for measurement methods and correction history.
- [ ] Populate actual measurement methods and correction history from farm
  operating procedures.
- [ ] Split evaluation data by complete cycle and farm; never randomly split
  daily rows from the same cycle across train and test sets.
- [x] Add a reproducible validation command with data-quality gating and
  per-cycle JSON reports.
- [x] Backtest growth baselines at DOC checkpoints and 7-, 14-, 21-, and
  30-day horizons.
- [x] Compare fixed 0.15 g/day against recent rolling ADG.
- [x] Compare survival and biomass persistence against trailing-trend baselines.
- [x] Aggregate metrics overall and by farm while retaining cycle and farm
  counts and reporting evidence insufficiency explicitly.
- [ ] Add no-partial-harvest and farmer-plan comparisons after the required
  historical decisions and counterfactual assumptions are defined.
- [x] Report ABW, survival, and biomass MAE, bias, and RMSE by horizon.
- [ ] Add harvest-date, contribution-margin, and agreed production-subgroup
  metrics after realized decision and context fields are available.
- [ ] Agree acceptance thresholds with an aquaculture domain owner before
  inspecting holdout results.

## Gate 2: Uncertainty Calibration

- [ ] Model uncertainty in growth, survival, feed conversion, price, and costs.
- [ ] Separate predictive uncertainty sampling from deterministic feasible
  management actions.
- [ ] Measure empirical interval coverage and width on unseen cycles.
- [ ] Report expected contribution margin, downside outcome, uncertainty range,
  and the assumptions driving each scenario.
- [ ] Add a downside-risk objective, such as CVaR, only after stakeholders agree
  its operational meaning.

## Gate 3: Decision Validation

- [ ] Replay completed cycles against hindsight-feasible strategies.
- [ ] Have farm operators reject operationally or biologically infeasible
  scenarios before any live recommendation.
- [ ] Run recommendations in shadow mode and record predicted versus actual
  decisions and outcomes.
- [ ] Define prospective safety constraints and intervention ownership.
- [ ] Run a limited paired-pond or stepped-rollout evaluation where safe.
- [ ] Measure decision regret or realized contribution-margin improvement
  against the documented baseline.

## Release Gate

- [ ] Gate 0 invariants pass in CI.
- [ ] A farm-level holdout beats agreed baselines without severe subgroup
  failure.
- [ ] Advertised uncertainty intervals are empirically calibrated.
- [ ] Shadow-mode recommendations pass domain review.
- [ ] Prospective evidence shows acceptable safety and decision value.
- [ ] Only after all items above pass, restore prescriptive "optimal" wording or
  allow Mnemon to present the output as advice.
