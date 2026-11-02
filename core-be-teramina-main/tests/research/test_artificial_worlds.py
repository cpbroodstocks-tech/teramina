import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from teramina.research import artificial_worlds as host
from teramina.research.artificial_worlds import World, investigate, run_trial, seed_for, worlds
from teramina.research.world_researcher import ACTIONS, HYPOTHESES, MECHANISMS, NOISE_BOUND, Researcher, learn


def test_independent_simulator_matches_planted_hypotheses_and_noise_is_bounded():
    for hypothesis in HYPOTHESES:
        world = World(hypothesis.mechanism, hypothesis.gain, hypothesis.offset, 17)
        for action in ACTIONS:
            assert world.response(action) == pytest.approx(hypothesis.predict(action))
            assert abs(world.measure(action, 1) - world.response(action)) <= NOISE_BOUND
            assert world.measure(action, 1) == world.measure(action, 1)


def test_contradiction_overrides_strong_memory_and_preserves_counterexample():
    researcher = Researcher({"linear": 10000, "saturation": 0, "oxygen_interaction": 0})
    researcher.observe((1.0, 0.25), 0.25)
    finding = researcher.finding()
    assert finding["mechanisms"] == ["oxygen_interaction"]
    assert finding["observations"][0]["before"]["probabilities"]["linear"] > 0.99
    assert any(name.startswith("linear:") for name in finding["observations"][0]["eliminated"])
    assert finding["observations"][0]["prediction_before_measurement"] > 0.9


def test_observational_equivalence_remains_unresolved():
    researcher = Researcher()
    researcher.observe((0.0, 1.0), 0.0)
    assert researcher.belief()["status"] == "unresolved"
    assert set(researcher.belief()["mechanisms"]) == set(MECHANISMS)
    empty = {name: 0 for name in MECHANISMS}
    assert learn(empty, researcher.finding()) == empty


def test_inadequate_library_is_rejected_without_inventing_an_explanation():
    researcher = Researcher()
    researcher.observe((1.0, 1.0), 0.0)
    assert researcher.belief()["status"] == "rejected_library"
    assert researcher.predict([(0.5, 0.5)]) is None
    assert researcher.finding()["explanations"] == {}


def test_known_world_truth_is_never_eliminated():
    for hypothesis in HYPOTHESES:
        researcher = Researcher()
        world = World(hypothesis.mechanism, hypothesis.gain, hypothesis.offset, 723)
        for step, action in enumerate(ACTIONS, 1):
            researcher.observe(action, world.measure(action, step))
            assert hypothesis in researcher.alive


def test_memory_is_inferred_from_evidence_and_does_not_mutate_input():
    original = {name: 0 for name in MECHANISMS}
    researcher = Researcher(original)
    researcher.observe((1.0, 0.25), 0.25)
    updated = learn(original, researcher.finding())
    assert updated == {"linear": 0, "saturation": 0, "oxygen_interaction": 1}
    assert original == {name: 0 for name in MECHANISMS}
    assert all(value > 0 for value in Researcher(updated).prior.values())


def test_splits_withhold_gain_and_novel_mechanisms():
    training = worlds(17, "training", 18)
    familiar = worlds(17, "familiar", 12)
    novel = worlds(17, "novel", 12)
    assert {world.gain for world in training} == {0.6, 1.0}
    assert {world.gain for world in familiar} == {1.4}
    assert {world.mechanism for world in novel}.isdisjoint(MECHANISMS)
    assert {world.seed for world in training}.isdisjoint(world.seed for world in familiar + novel)


def test_evaluation_changes_cannot_change_agent_experiments_or_findings(monkeypatch):
    world = World("oxygen_interaction", 1.4, 0, 18)
    original = investigate(world, None, active=True, seed=123, budget=6)
    monkeypatch.setattr(host, "PROBES", ((-99, 99),))
    changed = investigate(world, None, active=True, seed=123, budget=6)
    assert changed["finding"] == original["finding"]
    assert changed["metrics"]["learning_curve_loss"] != original["metrics"]["learning_curve_loss"]
    assert investigate(world, None, active=True, seed=123, budget=6, evaluate=False)["finding"] == original["finding"]


def test_trial_replays_freezes_memory_and_matches_intervention_budgets():
    events = []
    request = dict(seed=73, replicates=2, training_worlds=3, cohort_worlds=2, budget=3)
    first = run_trial(**request, checkpoint=lambda event: events.append(copy.deepcopy(event)))
    assert first == run_trial(**request)
    assert len([event for event in events if event["kind"] == "evaluation"]) == 2 * 3 * 2 * 4
    for replicate in first["replications"]:
        frozen = next(event for event in events if event["kind"] == "memory_frozen" and event["replicate"] == replicate["replicate"])
        assert frozen["counts"] == replicate["memory"]
        assert replicate["training_interventions"] == 9
        for arms in replicate["cohorts"].values():
            assert all(score["interventions"] == 3 for score in arms.values())
    assert first["comparisons"]["familiar"]["replicates"] == 2
    assert first["automatic_operational_promotion"] is False


def test_scoring_uses_host_truth_and_penalizes_abstention():
    researcher = Researcher()
    researcher.observe((1.0, 0.25), 0.25)
    assert host.score(researcher, World("linear", 1, 0, 17))["false_identification"]
    researcher.observe((1.0, 1.0), 500)
    grade = host.score(researcher, World("linear", 1, 0, 17))
    assert grade["abstained"] and grade["loss"] == 2.0
    assert not grade["confidently_wrong"]


def test_novel_worlds_can_be_falsified_by_available_interventions():
    for world in worlds(seed_for(1729, 0), "novel", 2):
        researcher = Researcher()
        for step, action in enumerate(ACTIONS, 1):
            researcher.observe(action, world.measure(action, step))
        assert researcher.belief()["status"] == "rejected_library"


@pytest.mark.parametrize("options", [{"replicates": 1}, {"budget": 0}, {"budget": 21}, {"cohort_worlds": 1000}])
def test_limits_reject_unbounded_or_invalid_trials(options):
    with pytest.raises(ValueError, match="Trial limits"):
        run_trial(**options)


def test_cli_runs_without_django_and_preserves_results(tmp_path):
    output = tmp_path / "trial.json"
    command = [sys.executable, "-m", "teramina.research.artificial_worlds_cli", "--output", str(output),
               "--replicates", "2", "--training-worlds", "3", "--cohort-worlds", "2", "--budget", "2"]
    backend = Path(__file__).resolve().parents[2]
    result = subprocess.run(command, cwd=backend, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    manifest_hash = manifest.pop("hash")
    assert host.digest(manifest) == report["manifest_hash"] == manifest_hash
    assert "world_researcher.py" in manifest["sources"]
    assert output.with_suffix(".events.jsonl").stat().st_size > 0
    before = output.read_bytes()
    repeated = subprocess.run(command, cwd=backend, capture_output=True, text=True, timeout=30)
    assert repeated.returncode != 0
    assert output.read_bytes() == before
