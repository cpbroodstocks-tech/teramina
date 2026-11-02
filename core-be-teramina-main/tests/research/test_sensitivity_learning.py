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
from teramina.research import sensitivity_learning as sensitivity
from teramina.research.artificial_worlds import digest
from teramina.research.farm_model_worlds import ACTIONS, FarmContext
from teramina.research.temporal_learning import TemporalInvestigator


def identified(arm, observations=2):
    agent = sensitivity.SensitivityInvestigator(FarmContext(12, 100000, .85), arm=arm, seed=2)
    truth = next(h for h in agent.hypotheses if h.mechanism == "water_adjusted" and h.context == agent.context and h.protein == 40)
    agent.log_prior[:] = -1000
    agent.log_prior[agent.hypotheses.index(truth)] = 0
    for action in ACTIONS[:observations]:
        agent.observe(action, truth.predict(action))
    assert agent.belief()["status"] == "identified"
    return agent, truth


@pytest.mark.parametrize("arm", ["scratch_active", "scope_active"])
def test_existing_controls_are_exactly_preserved(arm):
    world = learning.generate_worlds(172, "novel", 2)[0]
    memory = {"counts": {}, "contrasts": {}}
    previous = learning.investigate(world, memory, arm, 2, investigator_class=TemporalInvestigator)
    current = learning.investigate(world, memory, arm, 2, investigator_class=sensitivity.SensitivityInvestigator)
    assert current == previous


def test_signal_check_preserves_active_selection_before_identification():
    context = FarmContext(12, 100000, .85)
    baseline = learning.Investigator(context, seed=2)
    candidate = sensitivity.SensitivityInvestigator(context, arm="signal_retry", seed=2)
    assert candidate.choose() == baseline.choose()
    assert candidate.finding()["temporal_check"]["attempts"] == 0
    assert candidate.belief()["status"] == "unresolved"


def test_signal_and_variance_controls_separate_response_size_from_disagreement():
    chosen = {}
    for arm in ("triggered_variance", "triggered_signal"):
        agent, _ = identified(arm)
        agent.log_prior[:] = np.array([0 if h.mechanism == "water_adjusted" else -1000 for h in agent.hypotheses])
        agent.squared_errors[:] = 0
        agent.table[:] = 3
        weak = ACTIONS.index((0, 20.0, 2.75, 1.0))
        strong = ACTIONS.index((0, 30.0, 5.0, .1))
        agent.table[weak] += np.linspace(-2, 2, len(agent.hypotheses))
        agent.table[strong] = 100
        agent.table[ACTIONS.index((14, 30.0, 5.0, .1))] = 120
        chosen[arm] = agent.choose()
    assert chosen["triggered_variance"] == (0, 20.0, 2.75, 1.0)
    assert chosen["triggered_signal"] == (0, 30.0, 5.0, .1)


@pytest.mark.parametrize("present,days,completed", [
    ([False, False, True, True], [0, 14, 0, 14], True),
    ([False, False, False, False], [0, 14, 0, 0], False),
    ([True, False, False, True], [0, 14, 14, 14], True),
    ([True, True], [0, 14], True),
])
def test_missing_endpoint_retries_are_charged_bounded_and_hold_water_fixed(present, days, completed):
    agent, truth = identified("signal_retry")
    actions = []
    for available in present:
        action = agent.choose()
        actions.append(action)
        agent.observe(action, truth.predict(action) if available else None)
    assert [action[0] for action in actions] == days
    assert len({action[1:] for action in actions}) == 1
    assert actions[0][2:] == (5.0, .1)
    check = agent.finding()["temporal_check"]
    assert check["attempts"] == len(present) and check["completed"] is completed
    agent.choose()
    assert agent.finding()["selection_trace"][-1]["reason"] == "active"
    assert agent.finding()["temporal_check"] == check


def test_signal_control_never_retries_and_late_identification_cannot_add_budget():
    agent, _ = identified("triggered_signal")
    for _ in range(2):
        agent.observe(agent.choose(), None)
    agent.choose()
    assert agent.finding()["selection_trace"][-1]["reason"] == "active"
    assert agent.finding()["temporal_check"]["attempts"] == 2
    late, _ = identified("signal_retry", observations=7)
    late.choose()
    assert late.finding()["temporal_check"]["attempts"] == 0


def test_memory_and_evaluation_grades_cannot_change_the_selector(monkeypatch):
    world = learning.generate_worlds(901, "novel", 2)[0]
    first = learning.investigate(world, {"counts": {}, "contrasts": {}}, "signal_retry", 2,
                                 investigator_class=sensitivity.SensitivityInvestigator)
    actual = learning.evaluate_state
    monkeypatch.setattr(learning, "evaluate_state", lambda agent, world: {**actual(agent, world), "loss": 10000})
    poisoned = {"counts": {"dpi": 100000}, "contrasts": {"oxygen": {"dpi": {"mean": 10000, "variance": 0}}}}
    second = learning.investigate(world, poisoned, "signal_retry", 2, investigator_class=sensitivity.SensitivityInvestigator)
    assert first["finding"] == second["finding"]
    assert first["metrics"]["post_evidence_loss"] != second["metrics"]["post_evidence_loss"]


def diagnostic_fixture():
    baseline = {"post_evidence_loss": 1, "queries_to_accuracy_capped": 3,
                "false_confidence_fraction": .2, "final_false_identification": .1,
                "correct_identification": .9, "novel_rejection": .5}
    candidate = {**baseline, "novel_rejection": .7}
    summary = {cohort: {arm: copy.deepcopy(candidate if arm == "signal_retry" else baseline)
                       for arm in sensitivity.ARMS} for cohort in learning.COHORTS}
    return {"summary": summary, "replications": [{"cohorts": copy.deepcopy(summary)} for _ in range(3)],
            "transfer_gate_passed": False, "limitations": []}


@pytest.mark.parametrize("cohort,metric,value,passed", [
    ("familiar", "post_evidence_loss", 1.05, True),
    ("familiar", "post_evidence_loss", 1.051, False),
    ("shifted", "queries_to_accuracy_capped", 3.01, False),
    ("novel", "false_confidence_fraction", .22, False),
    ("familiar", "correct_identification", .89, False),
    ("novel", "final_false_identification", .11, False),
    ("novel", "novel_rejection", .53, False),
])
def test_diagnostic_gain_cannot_hide_regressions_or_replace_the_transfer_gate(monkeypatch, cohort, metric, value, passed):
    fixture = diagnostic_fixture()
    fixture["summary"][cohort]["signal_retry"][metric] = value
    for replication in fixture["replications"]:
        replication["cohorts"][cohort]["signal_retry"][metric] = value
    monkeypatch.setattr(sensitivity, "run_experiment", lambda **options: copy.deepcopy(fixture))
    result = sensitivity.run_sensitivity_experiment()
    assert result["novelty_gate"]["passed"] is passed
    assert result["transfer_gate_passed"] is False


def test_runner_has_no_training_and_preserves_frozen_inputs_and_eight_attempts(monkeypatch):
    def unwanted_training(*args, **kwargs):
        raise AssertionError("This selection-only experiment must not acquire memory")
    monkeypatch.setattr(learning, "acquire_memory", unwanted_training)
    events = []
    options = dict(phase="development", seed=831, replicates=2, cohort_worlds=2)
    result = sensitivity.run_sensitivity_experiment(**options, emit=lambda event: events.append(copy.deepcopy(event)))
    assert sensitivity.run_sensitivity_experiment(**options) == result
    assert result["counts"]["training_worlds"] == result["counts"]["acquisition_queries"] == 0
    assert result["counts"]["evaluation_investigations"] == 60
    assert result["counts"]["evaluation_queries"] == 480
    kinds = [event["kind"] for event in events]
    assert kinds.count("memory_frozen") == 2
    assert max(i for i, kind in enumerate(kinds) if kind == "memory_frozen") < kinds.index("evaluation")
    for event in events:
        if event["kind"] == "evaluation":
            assert event["metrics"]["queries"] == len(event["finding"]["observations"]) == 8
    assert not result["automatic_operational_promotion"]


def test_cli_archives_the_fixed_protocol_and_refuses_overwrite_or_unused_training(tmp_path):
    output = tmp_path / "trial.json"
    command = [sys.executable, "-m", "teramina.research.cumulative_learning_cli", "--strategy", "sensitivity",
               "--phase", "development", "--replicates", "2", "--cohort-worlds", "2", "--output", str(output)]
    run = subprocess.run(command, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    report = json.loads(output.read_text())
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    assert manifest.pop("hash") == report["manifest_hash"] == digest(manifest)
    assert {"research/sensitivity_learning.py", "research/temporal_learning.py"} <= set(manifest["sources"])
    assert manifest["strategy"] == "sensitivity" and report["request"]["seed"] == 314159
    assert "Signal strength and measurement completion" in manifest["protocol"]
    journal = output.with_suffix(".events.jsonl.gz")
    assert hashlib.sha256(journal.read_bytes()).hexdigest() == report["journal_hash"]
    with gzip.open(journal, "rt") as stream:
        assert {json.loads(line)["arm"] for line in stream if '"kind":"evaluation"' in line} == set(sensitivity.ARMS)
    for extra in ([], ["--training-worlds", "3"]):
        repeated = subprocess.run(command + extra, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=10)
        assert repeated.returncode != 0
        assert ("unused" if not extra else "training") in repeated.stderr
