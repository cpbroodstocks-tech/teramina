import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from ninja.testing import TestClient

from teramina.research.code_benchmark import benchmark_suite, grade
from teramina.research.code_rsi import code_id, run_code_rsi
from teramina.research.code_sandbox import run_agent, sandbox_provenance
from teramina.research.code_seed import SEED_SOURCE
from teramina.research.controllers import router
from teramina.research.models import ExperimentRun, ResearchAgentVersion
from teramina.research.schemas import CodeRSIRequest
from teramina.research.services import create_run, execute_run


def agent(body):
    return f"def solve(task):\n {body}\ndef propose(source, feedback, count, generation, seed):\n return {{'sources':[source]*count,'instruction':'Keep valid source citations'}}\n"


@pytest.fixture(autouse=True)
def clean():
    ExperimentRun.drop_collection()
    ResearchAgentVersion.drop_collection()
    yield
    ExperimentRun.drop_collection()
    ResearchAgentVersion.drop_collection()


def test_real_wasm_executes_source_and_reports_fuel():
    result, usage = run_agent(agent("return {'value':sum(task['values'])}"), "solve", [{"values": [0, 2, 3]}])
    assert result == [{"value": 5}]
    assert 0 < usage["fuel_used"] < 100000000
    assert sandbox_provenance()["host_filesystem"] is False


def test_guest_cannot_read_a_real_host_file(tmp_path):
    path = tmp_path / "private-sentinel.txt"
    path.write_text("HOST_SECRET_SENTINEL")
    with pytest.raises(ValueError, match="Sandbox"):
        run_agent(agent(f"return {{'value':open({str(path)!r}).read()}}"), "solve", [{}])


@pytest.mark.parametrize("body", ["import socket; return socket.socket()", "import host; return host.call('anything','{}')"])
def test_network_and_host_callbacks_are_unavailable(body):
    with pytest.raises(ValueError, match="Sandbox"):
        run_agent(agent(body), "solve", [{}])


def test_host_environment_is_not_inherited(monkeypatch):
    monkeypatch.setenv("RSI_PRIVATE_SENTINEL", "do-not-expose")
    source = agent("import os; return {'value':getattr(os,'getenv',lambda key: None)('RSI_PRIVATE_SENTINEL')}")
    answer, _ = run_agent(source, "solve", [{}])
    assert "do-not-expose" not in json.dumps(answer)


@pytest.mark.parametrize("body", ["while True: pass", "items=[]\n while True: items.append('x'*1000000)", "while True: print('x'*10000)"])
def test_cpu_memory_and_output_exhaustion_are_stopped(body):
    with pytest.raises(ValueError, match="Sandbox"):
        run_agent(agent(body), "solve", [{}], fuel=30000000)


def test_benchmark_replays_and_final_labels_are_not_in_input():
    first, second = benchmark_suite(17), benchmark_suite(18)
    assert first == benchmark_suite(17)
    assert first != second
    assert {task["id"] for task in first["development"]}.isdisjoint(task["id"] for task in first["test"])
    assert all("expected" not in task["input"] for tasks in first.values() for task in tasks)


def test_grounding_and_valid_zero_are_required():
    tasks = benchmark_suite(17)["test"]
    task = next(task for task in tasks if task["family"] == "grounded_calculation")
    assert grade(task, task["expected"]) == 0
    assert grade(task, {**task["expected"], "cells": []}) == 1
    assert grade(task, {**task["expected"], "cells": [0, "cell"]}) == 1
    assert grade(task, {**task["expected"], "value": True}) == 1


def test_recursive_source_becomes_next_proposer_and_final_tasks_stay_outside_loop():
    from teramina.research.code_sandbox import run_agent as actual
    calls = []
    def observed(source, operation, payload, **kwargs):
        if operation == "propose" and payload["feedback"]:
            calls.append((source, payload["generation"]))
        return actual(source, operation, payload, **kwargs)
    with patch("teramina.research.code_rsi.run_agent", side_effect=observed):
        result = run_code_rsi(CodeRSIRequest(generations=2))
    accepted = [entry for entry in result["archive"] if entry["arm"] == "recursive" and entry["generation"] == 0 and entry["accepted"]]
    assert accepted
    assert any(code_id(source) == accepted[-1]["id"] and generation == 1 for source, generation in calls)
    assert any(entry["parent_id"] == accepted[-1]["id"] for entry in result["archive"] if entry["generation"] == 1 and entry["arm"] == "recursive")
    assert result["budget"]["matched_candidate_slots"]
    assert result["benchmark"]["evidence_kind"] == "synthetic"
    assert result["automatic_operational_promotion"] is False


def test_bad_successors_are_retained_and_not_accepted():
    source = SEED_SOURCE.replace('return {"sources": choices[:count]', 'return {"sources": ["invalid source"] * count')
    result = run_code_rsi(CodeRSIRequest(initial_source=source, generations=1))
    recursive = [entry for entry in result["archive"] if entry["arm"] == "recursive"]
    assert all(not entry["accepted"] and entry["decision"]["reason"] == "invalid_agent" for entry in recursive)


def test_changing_final_expected_answers_does_not_change_selected_code():
    suite = benchmark_suite(17)
    for task in suite["test"]:
        if "value" in task["expected"]:
            task["expected"]["value"] += 1000
    original = run_code_rsi(CodeRSIRequest(generations=1))
    with patch("teramina.research.code_rsi.benchmark_suite", return_value=suite):
        altered = run_code_rsi(CodeRSIRequest(generations=1))
    assert original["selected_agents"] == altered["selected_agents"]
    assert [entry["decision"] for entry in original["archive"]] == [entry["decision"] for entry in altered["archive"]]
    assert original["final_test"]["recursive"]["loss"] != altered["final_test"]["recursive"]["loss"]


def test_real_celery_worker_consumes_a_saved_code_run():
    from celery.contrib.testing.worker import start_worker
    from teramina.celery import app
    from teramina.research.tasks import execute_experiment
    app.conf.update(broker_url="memory://", result_backend="cache+memory://", task_always_eager=False)
    run = create_run("owner", CodeRSIRequest(generations=1))
    with start_worker(app, perform_ping_check=False, pool="solo", loglevel="ERROR", shutdown_timeout=30):
        execute_experiment.apply_async(args=[run.id], retry=False).get(timeout=40)
    assert run.reload().status == "completed"


def test_run_needs_no_owner_snapshot_and_keeps_versions():
    run = create_run("owner", CodeRSIRequest(generations=1))
    execute_run(run.id)
    assert run.reload().status == "completed"
    assert run.provenance["evidence_kind"] == "synthetic"
    seed = ResearchAgentVersion.objects(run_id=run.id, status="seed").first()
    assert seed.artifact_kind == "code"
    continued = create_run("owner", CodeRSIRequest(seed_agent_id=seed.id, generations=1))
    assert continued.request["initial_source"] == seed.genome["source"]
    with pytest.raises(ValueError, match="not found"):
        create_run("other", CodeRSIRequest(seed_agent_id=seed.id))


def test_api_saves_code_run_before_queueing_without_data():
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="owner")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="owner"), \
         patch("teramina.research.controllers.execute_experiment.apply_async") as queued:
        response = TestClient(router).post("/code-rsi", json={"generations": 1}, headers={"Authorization": "Bearer test"})
    assert response.status_code == 200
    run = ExperimentRun.objects.get(id=response.json()["payload"]["id"])
    assert run.kind == "code_rsi"
    queued.assert_called_once_with(args=[run.id], retry=False)
