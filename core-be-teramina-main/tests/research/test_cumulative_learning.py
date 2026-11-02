import copy
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from teramina.research import cumulative_learning as learning
from teramina.research.artificial_worlds import digest
from teramina.research.cumulative_learning import Investigator, acquire_memory, candidates, generate_worlds, investigate, run_experiment
from teramina.research.farm_model_worlds import FarmContext, MECHANISMS


def test_hidden_parameters_and_noise_are_reproducible_and_library_contains_truth():
    worlds = generate_worlds(103, "familiar", 3)
    for world in worlds:
        assert any(h.mechanism == world.world.mechanism and h.context == world.world.context and h.protein == world.world.protein
                   for h in candidates(world.nominal))
        values = [world.measure(learning.BASE, step) for step in range(1, 21)]
        assert values == [world.measure(learning.BASE, step) for step in range(1, 21)]
        assert any(value is None for value in values)
    assert {world.world.seed for world in worlds}.isdisjoint(world.world.seed for world in generate_worlds(103, "training", 3))


def test_missing_observations_consume_attempts_without_updating_evidence():
    agent = Investigator(FarmContext(10, 100000, .85))
    before = agent.weights().copy()
    agent.observe(learning.BASE, None)
    assert len(agent.observations) == 1
    assert np.array_equal(before, agent.weights())
    assert agent.belief()["valid_observations"] == 0


def test_claim_needs_distinct_observed_contexts_even_with_strong_prior():
    agent = Investigator(FarmContext(10, 100000, .85), arm="frequency_active",
                         memory={"counts": {"dpi": 100000}, "contrasts": {}})
    assert agent.belief()["status"] == "unresolved"
    value = next(h for h in agent.hypotheses if h.mechanism == "dpi").predict(learning.BASE)
    agent.observe(learning.BASE, value)
    agent.observe(learning.BASE, value)
    assert agent.belief()["status"] == "unresolved"


def test_bad_fit_rejects_library_and_records_counterexample():
    agent = Investigator(FarmContext(10, 100000, .85))
    agent.observe(learning.BASE, 10000)
    assert agent.belief()["status"] == "rejected_library"
    assert agent.finding()["observations"][0]["counterexample_to_predictive_band"]


def test_learned_contrast_changes_selection_without_changing_family_prior():
    memory = {"counts": {"dpi": 10000}, "contrasts": {"oxygen": {
        name: {"mean": -.5 if name == "water_adjusted" else 0, "variance": .001} for name in MECHANISMS}}}
    agent = Investigator(FarmContext(10, 100000, .85), arm="structural_memory", memory=memory, seed=2)
    assert all(value == pytest.approx(1 / 3) for value in agent.belief()["probabilities"].values())
    assert agent.choose() == learning.BASE
    assert agent.choose() == learning.CONTRASTS["oxygen"][1]
    assert agent.visits["oxygen"] == 1


def test_memory_labels_come_from_observations_not_host_metadata(monkeypatch):
    original = acquire_memory(613, 3, lambda event: None)
    monkeypatch.setattr(learning.HiddenFarm, "describe", lambda self: {"mechanism": "POISONED_LABEL"})
    assert acquire_memory(613, 3, lambda event: None) == original


def test_evaluator_cannot_change_experiments_or_evidence(monkeypatch):
    world = generate_worlds(923, "familiar", 2)[0]
    memory = {"counts": {}, "contrasts": {}}
    first = investigate(world, memory, "scratch_active", 12, budget=4)
    actual = learning.evaluate_state
    def altered(agent, world):
        result = actual(agent, world)
        return {**result, "loss": 100.0}
    monkeypatch.setattr(learning, "evaluate_state", altered)
    second = investigate(world, memory, "scratch_active", 12, budget=4)
    assert first["finding"] == second["finding"]
    assert first["metrics"]["post_evidence_loss"] != second["metrics"]["post_evidence_loss"]


def test_primary_score_excludes_initial_predictions():
    world = generate_worlds(82, "familiar", 2)[0]
    result = investigate(world, {"counts": {}, "contrasts": {}}, "scratch_active", 23, budget=3)
    assert result["metrics"]["post_evidence_loss"] == pytest.approx((result["curve"][2]["loss"] + result["curve"][3]["loss"]) / 2)


def test_all_memory_frozen_before_evaluation_and_replay_matches():
    events = []
    options = dict(phase="development", seed=9031, replicates=2, training_worlds=3, cohort_worlds=2)
    first = run_experiment(**options, emit=lambda event: events.append(copy.deepcopy(event)))
    assert run_experiment(**options) == first
    kinds = [event["kind"] for event in events]
    assert max(i for i, kind in enumerate(kinds) if kind == "memory_frozen") < kinds.index("evaluation")
    assert first["counts"]["evaluation_queries"] == 2 * 3 * 2 * 4 * 8
    for cohort in first["summary"].values():
        assert all(row["queries"] == 8 for row in cohort.values())
    assert not first["automatic_operational_promotion"]


@pytest.mark.parametrize("options", [{"phase": "unknown"}, {"replicates": 100}, {"training_worlds": 1000}])
def test_trial_limits(options):
    with pytest.raises(ValueError):
        run_experiment(**options)


def test_cli_archives_source_and_compressed_evidence(tmp_path):
    output = tmp_path / "trial.json"
    command = [sys.executable, "-m", "teramina.research.cumulative_learning_cli", "--phase", "development", "--seed", "419",
               "--replicates", "2", "--training-worlds", "3", "--cohort-worlds", "2", "--output", str(output)]
    run = subprocess.run(command, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    report = json.loads(output.read_text())
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    recorded = manifest.pop("hash")
    assert digest(manifest) == report["manifest_hash"] == recorded
    journal = output.with_suffix(".events.jsonl.gz")
    assert hashlib.sha256(journal.read_bytes()).hexdigest() == report["journal_hash"]
    with gzip.open(journal, "rt") as stream:
        assert any(json.loads(line)["kind"] == "memory_frozen" for line in stream)
