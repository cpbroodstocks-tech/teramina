import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from ninja.testing import TestClient
from pydantic import ValidationError

from teramina.research.controllers import router
from teramina.research.models import DatasetSnapshot, ExperimentRun, ResearchAgentVersion, ResearchSource
from teramina.research.rsi import acceptance, assess_agent, charged_tokens, run_rsi, task_suite
from teramina.research.rsi_agents import agent_id, ai_successors, local_successors
from teramina.research.schemas import AgentGenome, ForecastPolicy, Mapping, RSIRequest, SnapshotRequest
from teramina.research.services import commit_snapshot, create_run, execute_run, owned, retry_run, save_source


@pytest.fixture(autouse=True)
def clean():
    for model in (DatasetSnapshot, ExperimentRun, ResearchAgentVersion, ResearchSource):
        model.drop_collection()
    yield
    for model in (DatasetSnapshot, ExperimentRun, ResearchAgentVersion, ResearchSource):
        model.drop_collection()


def records(cycles=9, days=100):
    return [{"cycle_id": f"crop-{cycle}", "doc": day, "abw_g": 2 + day * 0.04 + day * day * 0.002,
             "cells": {"abw_g": {"cell": f"'Observations'!C{cycle * days + day + 1}"}}}
            for cycle in range(cycles) for day in range(1, days + 1)]


def dataset(owner="owner"):
    rows = [[{"value": item} for item in ["Cycle", "Day", "Weight"]]]
    rows += [[{"value": row[key]} for key in ("cycle_id", "doc", "abw_g")] for row in records()]
    source = save_source(owner, "rsi.xlsx", "excel", "excel:rsi.xlsx", [{"name": "Observations", "rows": rows}])
    return commit_snapshot(owner, SnapshotRequest(source_id=source.id, name="RSI", mapping=Mapping(
        sheet="Observations", columns={"cycle_id": "A", "doc": "B", "abw_g": "C"}, evidence_kind="synthetic")))


def test_whole_cycles_are_disjoint_and_reordering_does_not_change_split():
    request = RSIRequest(snapshot_id="fixture")
    suite, excluded = task_suite(records(), request)
    sets = {key: {task["id"] for task in tasks} for key, tasks in suite.items()}
    assert not excluded
    assert all(len(tasks) == 3 for tasks in sets.values())
    assert not (sets["development"] & sets["selection"] or sets["selection"] & sets["test"] or sets["development"] & sets["test"])
    reordered, _ = task_suite(list(reversed(records())), request)
    assert {key: [task["id"] for task in tasks] for key, tasks in suite.items()} == {key: [task["id"] for task in tasks] for key, tasks in reordered.items()}
    for tasks in suite.values():
        for task in tasks:
            assert max(row["target_day"] for row in task["train"]) <= min(row["cutoff"] for row in task["score"])


def test_sparse_or_single_cycle_cannot_be_claimed_as_rsi_transfer():
    with pytest.raises(ValueError, match="at least six"):
        run_rsi(records(cycles=1), RSIRequest(snapshot_id="fixture"))


def test_rsi_preserves_status_and_respects_measured_only_filter():
    data = records()
    for row in data:
        row["cells"]["abw_g"]["measurement_status"] = "interpolated"
    result = run_rsi(data, RSIRequest(snapshot_id="fixture", generations=1))
    assert result["evaluation_evidence"]["mode"] == "recorded_series"
    assert set(result["evaluation_evidence"]["target_status_counts"]["test"]) == {"interpolated"}
    for task in result["final_test"]["recursive"]["tasks"]:
        assert all(row["measurement_status"] == "interpolated" for row in task["predictions"])
    with pytest.raises(ValueError, match="at least six"):
        task_suite(data, RSIRequest(snapshot_id="fixture", measured_only=True))


def test_accepted_successor_is_the_next_proposer_and_controls_keep_seed():
    request = RSIRequest(snapshot_id="fixture", generations=3, candidates_per_generation=2, plateau_generations=3)
    with patch("teramina.research.rsi.local_successors", wraps=local_successors) as proposer:
        result = run_rsi(records(), request)
    calls = proposer.call_args_list
    assert len(calls) == 6
    assert agent_id(calls[0].args[0]) == agent_id(request.initial_agent)
    assert agent_id(calls[2].args[0]) != agent_id(request.initial_agent)
    assert all(agent_id(calls[index].args[0]) == agent_id(request.initial_agent) for index in (1, 3, 5))
    first = [entry for entry in result["archive"] if entry["arm"] == "recursive" and entry["generation"] == 0 and entry["accepted"]]
    assert first
    assert any(entry["parent_id"] == first[-1]["id"] for entry in result["archive"] if entry["arm"] == "recursive" and entry["generation"] == 1)
    assert all("window_step" in entry["changes"] for entry in first)
    assert result["budget"]["matched_candidate_slots"]
    assert len({arm["policy_evaluations"] for arm in result["budget"]["arms"].values()}) == 1
    assert result["automatic_operational_promotion"] is False


def test_final_tasks_are_not_used_for_candidate_selection():
    request = RSIRequest(snapshot_id="fixture", generations=2)
    data = records()
    suite, _ = task_suite(data, request)
    withheld = {task["id"] for task in suite["test"]}
    altered = [{**row, "abw_g": row["abw_g"] + 1000} if row["cycle_id"] in withheld else row for row in data]
    before, after = run_rsi(data, request), run_rsi(altered, request)
    assert before["archive"] == after["archive"]
    assert before["selected_agents"] == after["selected_agents"]
    assert before["final_test"] != after["final_test"]


def test_one_protected_task_regression_blocks_an_average_gain():
    request = RSIRequest(snapshot_id="fixture")
    before = {"loss": 10, "tasks": [{"task_id": "a", "loss": 1}, {"task_id": "b", "loss": 19}]}
    after = {"loss": 5, "tasks": [{"task_id": "a", "loss": 2}, {"task_id": "b", "loss": 8}]}
    accepted, decision = acceptance(before, after, request)
    assert not accepted
    assert decision["reason"] == "protected_regression"
    assert decision["regressed_tasks"] == ["a"]


def test_plateau_stops_all_arms_together_and_no_gain_is_reported():
    data = [{**row, "abw_g": 3} for row in records()]
    result = run_rsi(data, RSIRequest(snapshot_id="fixture", generations=5, plateau_generations=1))
    assert result["generations_completed"] == 1
    assert result["stop_reason"] == "plateau"
    assert not result["beats_seed"]
    assert not result["recursion_advantage_observed"]
    assert result["budget"]["matched_candidate_slots"]


def test_replay_preserves_agents_and_numerical_results():
    request = RSIRequest(snapshot_id="fixture")
    first, second = run_rsi(records(), request), run_rsi(records(), request)
    assert first["archive"] == second["archive"]
    assert first["final_test"] == second["final_test"]


@pytest.mark.parametrize("extra", [{"code": "open('/etc/passwd')"}, {"evaluator": {"passed": True}}, {"max_seconds": 9999}])
def test_agent_cannot_change_code_evaluator_or_budget(extra):
    with pytest.raises(ValidationError):
        AgentGenome.model_validate({**AgentGenome().model_dump(), **extra})


def test_four_tools_are_enforced_independent_of_agent_preferences():
    with pytest.raises(ValidationError):
        AgentGenome(portfolio=[ForecastPolicy()] * 5)


def test_agent_uses_training_labels_only_to_select_tools():
    request = RSIRequest(snapshot_id="fixture")
    suite, _ = task_suite(records(), request)
    task = suite["test"][0]
    after = {**task, "score": [{**row, "actual": row["actual"] * 100} for row in task["score"]]}
    assert assess_agent(request.initial_agent, [task], request)["tasks"][0]["selected_policy"] == assess_agent(request.initial_agent, [after], request)["tasks"][0]["selected_policy"]


def test_versions_persist_and_can_seed_continuation_or_rollback():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id, generations=2))
    execute_run(run.id)
    execute_run(run.id)
    assert run.reload().status == "completed"
    assert run.attempts == 1
    accepted = ResearchAgentVersion.objects(run_id=run.id, arm="recursive", status="accepted_selection").first()
    assert accepted
    continued = create_run("owner", RSIRequest(snapshot_id=run.snapshot_id, seed_agent_id=accepted.id))
    assert continued.request["initial_agent"] == accepted.genome
    seed = ResearchAgentVersion.objects(run_id=run.id, status="seed").first()
    rollback = create_run("owner", RSIRequest(snapshot_id=run.snapshot_id, seed_agent_id=seed.id))
    assert rollback.request["initial_agent"] == RSIRequest(snapshot_id="x").initial_agent.model_dump()
    execute_run(continued.id)
    assert not continued.reload().result["fresh_holdout"]


def test_foreign_or_tampered_seed_is_rejected():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    execute_run(run.id)
    version = ResearchAgentVersion.objects(run_id=run.id, status="seed").first()
    with pytest.raises(ValueError, match="not found"):
        owned(ResearchAgentVersion, "other", version.id)
    version.genome["window_step"] = 10
    version.save()
    with pytest.raises(ValueError, match="version changed"):
        create_run("owner", RSIRequest(snapshot_id=run.snapshot_id, seed_agent_id=version.id))


def test_worker_loaded_before_a_code_edit_cannot_mislabel_a_new_run():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    with patch("teramina.research.services.code_hashes", return_value={"edited": "new-hash"}):
        execute_run(run.id)
    assert run.reload().status == "failed"
    assert "restart the API/worker" in run.error


def test_changed_scoring_rule_is_rejected_before_improvement():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    run.request["min_relative_gain"] = 0
    run.save()
    execute_run(run.id)
    assert run.reload().status == "failed"
    assert "request changed" in run.error
    assert not run.result


def test_corrupt_saved_budget_fails_without_leaving_a_queued_run():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    run.request["generations"] = 5000
    run.save()
    execute_run(run.id)
    assert run.reload().status == "failed"
    assert "Invalid saved" in run.error


def test_cancelled_rsi_run_cannot_write_results():
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    actual = run_rsi
    def cancel(records, request, checkpoint, **kwargs):
        ExperimentRun.objects(id=run.id).update_one(set__status="cancelled", set__lease="")
        return actual(records, request, checkpoint=checkpoint, **kwargs)
    with patch("teramina.research.services.run_rsi", side_effect=cancel):
        execute_run(run.id)
    assert run.reload().status == "cancelled"
    assert not run.result


def test_token_reservations_survive_retry_and_settlement_does_not_double_count():
    events = [{"kind": "rsi_provider_reservation", "call_id": "a", "reserved_tokens": 900},
              {"kind": "rsi_provider_usage", "call_id": "a", "input_tokens": 100, "output_tokens": 200},
              {"kind": "rsi_provider_reservation", "call_id": "b", "reserved_tokens": 800}]
    assert charged_tokens(events) == 1100
    run = create_run("owner", RSIRequest(snapshot_id=dataset().id))
    run.status, run.progress = "failed", events
    run.save()
    retry_run("owner", run.id)
    assert run.reload().progress == events


def test_ai_uses_current_successor_instruction_and_records_invalid_response_cost():
    client = MagicMock()
    client.messages.count_tokens.return_value = SimpleNamespace(input_tokens=100)
    client.with_options.return_value = client
    client.messages.create.return_value = SimpleNamespace(content=[SimpleNamespace(type="text", text="not json")],
                                                         usage=SimpleNamespace(input_tokens=100, output_tokens=20))
    events = []
    genome = AgentGenome(proposal_instruction="Use shorter history when proposals plateau.")
    with patch("anthropic.Anthropic", return_value=client):
        with pytest.raises(json.JSONDecodeError):
            ai_successors(genome, 2, {"loss": 1}, "configured-model", 512, 10, 1024, events.append)
    assert genome.proposal_instruction in client.messages.create.call_args.kwargs["system"]
    assert [event["kind"] for event in events] == ["rsi_provider_reservation", "rsi_provider_usage"]
    assert charged_tokens(events) == 120


def test_ai_token_cap_blocks_dispatch():
    client = MagicMock()
    client.messages.count_tokens.return_value = SimpleNamespace(input_tokens=1000)
    with patch("anthropic.Anthropic", return_value=client), pytest.raises(ValueError, match="token budget"):
        ai_successors(AgentGenome(), 2, {"loss": 1}, "model", 512, 10, 1024)
    client.messages.create.assert_not_called()


def test_ai_proposer_sees_only_development_feedback():
    def proposed(parent, count, feedback, model, max_tokens, timeout, remaining_tokens, record_usage):
        assert set(feedback) == {"loss", "task_count", "selected_policies"}
        assert "crop-" not in str(feedback)
        return local_successors(parent, count, 0, 17), {}
    with patch("teramina.research.rsi.ai_successors", side_effect=proposed):
        run_rsi(records(), RSIRequest(snapshot_id="fixture", proposer="anthropic", generations=1))


def test_ollama_proposer_uses_the_declared_model_per_arm():
    seen = []
    def proposed(parent, count, feedback, model, max_tokens, timeout, remaining_tokens, record_usage):
        seen.append(model)
        return local_successors(parent, count, 0, 17), {}
    with patch("teramina.research.rsi.local_genome_successors", side_effect=proposed):
        run_rsi(records(), RSIRequest(snapshot_id="fixture", proposer="ollama", generations=1),
                model={"recursive": "gpt-oss:20b", "frozen_proposer": "qwen3.5:4b"})
    assert set(seen) == {"gpt-oss:20b", "qwen3.5:4b"}
    assert seen[0] == "gpt-oss:20b"


def test_ollama_proposer_rejects_a_missing_arm_model():
    def proposed(parent, count, feedback, model, max_tokens, timeout, remaining_tokens, record_usage):
        return local_successors(parent, count, 0, 17), {}
    with patch("teramina.research.rsi.local_genome_successors", side_effect=proposed), \
         pytest.raises(ValueError, match="arm recursive"):
        run_rsi(records(), RSIRequest(snapshot_id="fixture", proposer="ollama", generations=1),
                model={"frozen_proposer": "qwen3.5:4b"})


def test_api_rsi_persists_before_queue_and_auth_is_required():
    assert TestClient(router).post("/rsi", json={"snapshot_id": "x"}).status_code == 401
    data = dataset()
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="owner")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="owner"), \
         patch("teramina.research.controllers.execute_experiment.apply_async") as queued:
        response = TestClient(router).post("/rsi", json={"snapshot_id": data.id}, headers={"Authorization": "Bearer test"})
    assert response.status_code == 200
    run_id = response.json()["payload"]["id"]
    assert ExperimentRun.objects.get(id=run_id).kind == "rsi"
    queued.assert_called_once_with(args=[run_id], retry=False)
