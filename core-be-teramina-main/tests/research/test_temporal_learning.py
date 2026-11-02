import copy
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from teramina.research.artificial_worlds import digest
from teramina.research import cumulative_learning as learning
from teramina.research.farm_model_worlds import ACTIONS, FarmContext, MECHANISMS
from teramina.research.temporal_learning import ARMS, TemporalInvestigator, run_temporal_experiment


def memory():
    return {"counts": {"dpi": 10000}, "contrasts": {"oxygen": {
        family: {"mean": -.5 if family == "water_adjusted" else 0, "variance": .001} for family in MECHANISMS}}}


@pytest.mark.parametrize("arm", ["scope_active", "hybrid_memory"])
def test_temporal_pair_holds_environment_fixed_even_if_first_measurement_missing(arm):
    agent = TemporalInvestigator(FarmContext(12, 100000, .85), arm=arm, memory=memory())
    start = agent.choose()
    agent.observe(start, None)
    end = agent.choose()
    assert start[0] == 0 and end == (14, *start[1:])
    agent.observe(end, None)
    assert agent.belief()["valid_observations"] == 0
    assert [row["reason"] for row in agent.finding()["selection_trace"]] == ["temporal_start", "temporal_end"]
    assert all(p == pytest.approx(1 / 3) for p in agent.belief()["probabilities"].values())


def test_unchanged_active_baseline_matches_previous_researcher():
    world = learning.generate_worlds(382, "familiar", 2)[0]
    previous = learning.investigate(world, memory(), "scratch_active", 90)
    current = learning.investigate(world, memory(), "scratch_active", 90, investigator_class=TemporalInvestigator)
    assert current["finding"].pop("selection_trace") == []
    assert current == previous


def test_bounded_memory_can_change_ranking_but_not_overrule_large_variance_gap():
    agent = TemporalInvestigator(FarmContext(12, 100000, .85), arm="hybrid_no_scope", memory=memory(), seed=2)
    shape = np.linspace(-1, 1, len(agent.hypotheses))
    agent.table = np.tile(shape * .1, (len(ACTIONS), 1))
    best, preferred = 0, ACTIONS.index((0, 26.0, 2.75, .1))
    agent.table[best] = shape
    agent.table[preferred] = shape * np.sqrt(.9)
    assert agent.choose() == ACTIONS[preferred]
    agent.table[preferred] = shape * np.sqrt(.7)
    assert agent.choose() == ACTIONS[best]


def test_empty_memory_is_identical_to_scope_control():
    world = learning.generate_worlds(218, "shifted", 2)[0]
    empty = {"counts": {}, "contrasts": {}}
    first = learning.investigate(world, empty, "scope_active", 2, investigator_class=TemporalInvestigator)
    second = learning.investigate(world, empty, "hybrid_memory", 2, investigator_class=TemporalInvestigator)
    assert first == second


def test_evaluation_scores_do_not_enter_new_selector(monkeypatch):
    world = learning.generate_worlds(551, "novel", 2)[0]
    first = learning.investigate(world, memory(), "hybrid_memory", 2, investigator_class=TemporalInvestigator)
    original = learning.evaluate_state
    def poisoned(agent, world):
        return {**original(agent, world), "loss": 10000}
    monkeypatch.setattr(learning, "evaluate_state", poisoned)
    second = learning.investigate(world, memory(), "hybrid_memory", 2, investigator_class=TemporalInvestigator)
    assert first["finding"] == second["finding"]


def test_new_runner_freezes_memory_and_preserves_matched_budgets_and_gate():
    events = []
    options = dict(phase="development", seed=882, replicates=2, training_worlds=3, cohort_worlds=2)
    result = run_temporal_experiment(**options, emit=lambda event: events.append(copy.deepcopy(event)))
    assert run_temporal_experiment(**options) == result
    kinds = [row["kind"] for row in events]
    assert max(i for i, kind in enumerate(kinds) if kind == "memory_frozen") < kinds.index("evaluation")
    assert result["counts"]["evaluation_investigations"] == 48
    assert result["counts"]["evaluation_queries"] == 384
    for cohort in result["summary"].values():
        assert set(cohort) == set(ARMS)
        assert all(row["queries"] == 8 for row in cohort.values())
    assert result["transfer_gate_passed"] == (result["prediction_and_safety_gate_passed"] and result["speed_gate_passed"])
    assert set(result["comparisons"]) == {"scratch_active", "scope_active"}
    assert not result["automatic_operational_promotion"]


def test_cli_archives_new_strategy_and_refuses_overwrite(tmp_path):
    output = tmp_path / "trial.json"
    command = [sys.executable, "-m", "teramina.research.cumulative_learning_cli", "--strategy", "temporal",
               "--phase", "development", "--replicates", "2", "--training-worlds", "3", "--cohort-worlds", "2", "--output", str(output)]
    run = subprocess.run(command, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    report = json.loads(output.read_text())
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    assert manifest.pop("hash") == report["manifest_hash"] == digest(manifest)
    assert "research/temporal_learning.py" in manifest["sources"]
    assert manifest["strategy"] == "temporal" and report["request"]["seed"] == 271829
    assert "Temporal checks" in manifest["protocol"]
    journal = output.with_suffix(".events.jsonl.gz")
    assert hashlib.sha256(journal.read_bytes()).hexdigest() == report["journal_hash"]
    with gzip.open(journal, "rt") as stream:
        assert {json.loads(line)["arm"] for line in stream if '"kind":"evaluation"' in line} == set(ARMS)
    repeated = subprocess.run(command, cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=10)
    assert repeated.returncode != 0 and "unused" in repeated.stderr
