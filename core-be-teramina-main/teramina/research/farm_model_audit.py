"""Executable, bounded simulator-admission checks; no biological certification."""
import numpy as np

from .farm_model_worlds import ACTIONS, PROBES, FarmContext, FarmHypothesis, FarmWorld, make_model


def audit_farm_models():
    checks = []
    def require(name, condition, detail):
        if not condition:
            raise ValueError(f"Farm model admission failed: {name}")
        checks.append({"check": name, "passed": True, "detail": detail})

    context = FarmContext(10.0, 100000, 0.85)
    model = make_model(context, 29, 5, 0.1)
    stressed = make_model(context, 20, 2.75, 1.0)
    require("growth_path", np.allclose(model.weight, 10 + np.arange(15) * 0.15),
            "Real Growth.wt constructor path gives 0.15 g/day, not a fitted environmental response")
    require("no_environmental_growth_feedback", np.array_equal(model.weight, stressed.weight),
            "Changing temperature/DO/NH3 leaves this growth path unchanged; causal biological claims excluded")
    require("prescribed_population", np.allclose(model.get_population_values(), 85000)
            and np.array_equal(model.get_population_values(), stressed.get_population_values()),
            "Population follows the provided survival curve, independently of water inputs")
    require("biomass_units", np.allclose(model.get_biomass_values() / 1000, model.weight * 85000 / 1000),
            "Existing Biomass output is grams; adapter explicitly converts to kg")
    partial = make_model(context, 29, 5, 0.1, scenario="partial_harvest")
    require("partial_harvest_conservation", np.allclose(partial.get_population_values()
            + np.cumsum(partial.get_harvest_population_values()), 85000)
            and partial.get_harvest_population_values()[7] == 21250,
            "Day-offset 7 maps to legacy DOC 9 and removes 25% of initial living population")
    declining = make_model(context, 29, 5, 0.1, scenario="declining_survival")
    require("bounded_survival_schedule", np.allclose(declining.get_population_values(), np.linspace(85000, 65000, 15)),
            "Complete linear survival inputs avoid interpolation gaps and extrapolation")

    comparisons = 0
    maximum_error = 0.0
    for weight in (2.0, 10.0, 17.9):
        state = FarmContext(weight, 100000, 0.85)
        for mechanism in ("dpi", "temperature", "water_adjusted"):
            for protein in (32, 36, 40):
                world = FarmWorld(mechanism, protein, state, 17)
                hypothesis = FarmHypothesis(mechanism, protein, state)
                for action in ACTIONS + PROBES:
                    expected = hypothesis.predict(action)
                    actual = world.response(action)
                    maximum_error = max(maximum_error, abs(actual - expected))
                    comparisons += 1
    require("independent_equation_agreement", maximum_error < 1e-8,
            f"{comparisons} checks over boundary/interior weights and both grids; max absolute error {maximum_error:.3g} kg/day")

    # Reproduce an excluded legacy input instead of silently clipping its invalid result.
    excessive = make_model(context, 29, 5, 0.1, scenario="partial_harvest")
    excessive.ph[:] = 200000
    negative_population = float(excessive.get_population_values().min())
    return {"status": "admitted_with_restrictions", "biological_validation": "not_established",
            "checks": checks, "legacy_counterexample": {"excessive_partial_harvest_count": 200000,
            "minimum_population_count": negative_population, "included_in_experiment": False},
            "restrictions": ["Complete daily data, 15 outputs, horizon offsets 0–14 mapped explicitly to legacy DOC 2–16",
                             "Initial weight 2–17.9 g keeps forecast weights within the 2–20 g temperature table",
                             "No negative/nonfinite inputs, sparse data, survival extrapolation or unrestricted harvests",
                             "Water modifies the ration calculation, not growth or mortality",
                             "No cost/profit optimization, fitted Kalman state evolution, or inferred feeding efficacy"]}
