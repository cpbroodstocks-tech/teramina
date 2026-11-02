import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from teramina.formulas.feed.feed_formula import Feed
from teramina.formulas.biomass.biomass_formula_based_adg import Biomass
from teramina.formulas.population.population_formula_based_adg import Population
from teramina.formulas.weight.weight_adg import Growth
from teramina.research import farm_model_worlds as farm
from teramina.research.artificial_worlds import digest, run_trial
from teramina.research.farm_model_audit import audit_farm_models
from teramina.research.farm_model_worlds import FarmBenchmark, FarmContext, FarmHypothesis, FarmWorld, make_model
from teramina.research.world_researcher import Researcher


def test_admission_checks_real_stack_and_retains_excluded_counterexample():
    audit = audit_farm_models()
    assert audit["status"] == "admitted_with_restrictions"
    assert audit["biological_validation"] == "not_established"
    assert len(audit["checks"]) == 7 and all(row["passed"] for row in audit["checks"])
    assert audit["legacy_counterexample"]["minimum_population_count"] == -115000
    assert not audit["legacy_counterexample"]["included_in_experiment"]


def test_full_constructors_and_methods_are_used_without_bypassing_models(monkeypatch):
    calls = []
    for cls, method in ((Growth, "wt"), (Population, "get_population_values"), (Biomass, "get_biomass_values"), (Feed, "get_feed_given")):
        original = getattr(cls, method)
        def wrapper(self, *args, _original=original, _name=f"{cls.__name__}.{method}", **kwargs):
            calls.append(_name)
            return _original(self, *args, **kwargs)
        monkeypatch.setattr(cls, method, wrapper)
    world = FarmWorld("water_adjusted", 36, FarmContext(10, 100000, 0.85), 17)
    row = world.output((7, 29, 5, 0.1))
    assert set(calls) == {"Growth.wt", "Population.get_population_values", "Biomass.get_biomass_values", "Feed.get_feed_given"}
    assert row["weight_g"] == pytest.approx(11.05)
    assert row["population_count"] == 85000
    assert row["biomass_kg"] == pytest.approx(939.25)
    assert row["feed_kg_per_day"] == pytest.approx(35.071595)


def test_water_changes_ration_but_not_growth_or_population():
    world = FarmWorld("water_adjusted", 36, FarmContext(10, 100000, 0.85), 17)
    normal = world.output((14, 29, 5, 0.1))
    stress = world.output((14, 29, 2.75, 1.0))
    assert stress["feed_kg_per_day"] < normal["feed_kg_per_day"]
    for key in ("weight_g", "population_count", "biomass_kg"):
        assert normal[key] == stress[key]


@pytest.mark.parametrize("mechanism", farm.MECHANISMS)
def test_independent_hypotheses_match_real_models_under_noise(mechanism):
    context = FarmContext(16, 160000, 0.75)
    hypotheses = tuple(FarmHypothesis(name, protein, context) for name in farm.MECHANISMS for protein in (32, 36, 40))
    researcher = Researcher(hypotheses=hypotheses, actions=farm.ACTIONS, noise_bound=farm.NOISE_KG, explanations=farm.EXPLANATIONS)
    world = FarmWorld(mechanism, 40, context, 18)
    truth = FarmHypothesis(mechanism, 40, context)
    for step, action in enumerate(farm.ACTIONS, 1):
        researcher.observe(action, world.measure(action, step))
        assert truth in researcher.alive


def test_host_model_change_changes_world_but_not_candidate_equation(monkeypatch):
    context = FarmContext(10, 100000, 0.85)
    action = (7, 29, 5, 0.1)
    expected = FarmHypothesis("water_adjusted", 36, context).predict(action)
    original = Feed.get_feed_given
    monkeypatch.setattr(Feed, "get_feed_given", lambda self: 2 * original(self))
    assert FarmWorld("water_adjusted", 36, context, 1).response(action) == pytest.approx(2 * expected)
    assert FarmHypothesis("water_adjusted", 36, context).predict(action) == expected
    with pytest.raises(ValueError, match="independent_equation_agreement"):
        audit_farm_models()


def test_invalid_model_output_is_rejected_not_clipped(monkeypatch):
    monkeypatch.setattr(Feed, "get_feed_given", lambda self: -np.ones(15))
    world = FarmWorld("water_adjusted", 36, FarmContext(10, 100000, 0.85), 17)
    with pytest.raises(ValueError, match="invalid scenario"):
        world.response((7, 29, 5, 0.1))


def test_harvest_and_survival_novelty_use_existing_population_path():
    context = FarmContext(10, 100000, 0.85)
    harvest = FarmWorld("partial_harvest", 40, context, 17)
    assert harvest.output((6, 29, 5, 0.1))["population_count"] == 85000
    event = harvest.output((7, 29, 5, 0.1))
    assert event["harvested_count"] == 21250
    assert event["population_count"] == 63750
    decline = FarmWorld("declining_survival", 40, context, 17)
    assert decline.output((0, 29, 5, 0.1))["population_count"] == 85000
    assert decline.output((14, 29, 5, 0.1))["population_count"] == pytest.approx(65000)
    for world in (harvest, decline):
        hypotheses = tuple(FarmHypothesis(name, protein, context) for name in farm.MECHANISMS for protein in (32, 36, 40))
        researcher = Researcher(hypotheses=hypotheses, actions=farm.ACTIONS, explanations=farm.EXPLANATIONS)
        for step, action in enumerate(farm.ACTIONS, 1):
            researcher.observe(action, world.measure(action, step))
        assert researcher.belief()["status"] == "rejected_library"


@pytest.mark.parametrize("context", [(0, 100000, .85), (18, 100000, .85), (10, -1, .85), (10, 100000, 1.1), (float("nan"), 100000, .85)])
def test_unadmitted_context_is_rejected(context):
    with pytest.raises(ValueError, match="audited"):
        FarmContext(*context)


@pytest.mark.parametrize("water", [(40, 5, .1), (29, -1, .1), (29, 5, float("nan"))])
def test_unadmitted_water_is_rejected(water):
    with pytest.raises(ValueError, match="audited"):
        make_model(FarmContext(10, 100000, .85), *water)


def test_evaluation_probes_and_labels_do_not_change_researcher_behavior(monkeypatch):
    benchmark = FarmBenchmark()
    world = FarmWorld("water_adjusted", 40, FarmContext(12, 120000, .75), 17)
    original = benchmark.investigate(world, None, active=True, seed=9, budget=4)
    monkeypatch.setattr(farm, "PROBES", ((14, 32, 2.1, 2.0),))
    altered = benchmark.investigate(world, None, active=True, seed=9, budget=4)
    assert original["finding"] == altered["finding"]
    assert original["curve"] != altered["curve"]


def test_training_and_evaluation_contexts_are_disjoint():
    training = FarmBenchmark.worlds(17, "training", 20)
    final = FarmBenchmark.worlds(17, "familiar", 20)
    for attribute in ("initial_weight_g", "stocking_count", "survival_fraction"):
        assert {getattr(row.context, attribute) for row in training}.isdisjoint(getattr(row.context, attribute) for row in final)
    assert {row.protein for row in training}.isdisjoint(row.protein for row in final)


def test_farm_runner_replays_with_all_controls_and_frozen_memory():
    options = dict(seed=19, replicates=2, training_worlds=3, cohort_worlds=2, budget=3, benchmark=FarmBenchmark())
    first = run_trial(**options)
    assert run_trial(**options) == first
    assert first["version"] == farm.VERSION
    for cohort in first["summary"].values():
        assert set(cohort) == {"memory_active", "scratch_active", "memory_random", "scratch_random"}
        assert all(row["interventions"] == 3 for row in cohort.values())


def test_cli_archives_actual_farm_sources_tables_audit_and_packages(tmp_path):
    output = tmp_path / "farm.json"
    command = [sys.executable, "-m", "teramina.research.artificial_worlds_cli", "--world-family", "farm", "--output", str(output),
               "--replicates", "2", "--training-worlds", "3", "--cohort-worlds", "2", "--budget", "2"]
    result = subprocess.run(command, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    recorded_hash = manifest.pop("hash")
    assert digest(manifest) == recorded_hash == report["manifest_hash"]
    assert "formulas/feed/feed_formula.py" in manifest["sources"]
    assert "helpers/data_example/feed_table_temp.csv" in manifest["sources"]
    assert set(manifest["packages"]) == {"numpy", "pandas", "scipy"}
    assert manifest["model_audit"]["biological_validation"] == "not_established"
    assert report["result"]["version"] == farm.VERSION
    assert hashlib.sha256(output.with_suffix(".events.jsonl").read_bytes()).hexdigest() == report["journal_hash"]
