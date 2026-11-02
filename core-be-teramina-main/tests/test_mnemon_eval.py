"""Answers cannot redefine success or omit required cases."""
import json
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from teramina.agent.evals.mnemon_eval import FARMER_QUESTION_SET, evaluate_answer_set, evaluate_memory_answer, load_answer_cases


def answers():
    return [{"id": c["id"], "answer": " ".join(c["expected_entity_ids"]) + " " + c["expected_time_period"]
             + " Recommendation: review. Reason: live data. Confidence: low. tambak corrected consult"} for c in FARMER_QUESTION_SET]


def traces():
    return {c["id"]: [{"tool": "get_cycle_metrics", "status": "succeeded", "entity_ids": c["expected_entity_ids"],
                      "observed_at": "2026-10-12", "source_revision": "fixture-v1"}]
            for c in FARMER_QUESTION_SET if c.get("live_data_required")}


def test_invented_numbers_fail():
    result = evaluate_memory_answer("Recommendation: reduce feed 15%. Reason: pond-a last_cycle. Confidence: medium.",
                                    {"expected_entity_ids": ["pond-a"], "expected_time_period": "last_cycle"})
    assert not result["passed"]
    assert result["invented_numbers"] == ["15"]


def test_complete_manifest_and_separate_trace_pass_smoke_only():
    result = evaluate_answer_set(answers(), traces=traces())
    assert result["passed"]
    assert result["required_count"] == len(FARMER_QUESTION_SET)
    assert result["assurance"] == "offline_smoke_only"


@pytest.mark.parametrize("submitted", [[], answers()[:1], answers() + [answers()[0]], [{"id": "unknown", "answer": "hello"}], [None]])
def test_invalid_case_sets_fail(submitted):
    assert not evaluate_answer_set(submitted, traces=traces())["passed"]


def test_keywords_do_not_replace_live_tool_evidence():
    assert not evaluate_answer_set(answers())["passed"]


@pytest.mark.parametrize("override", [{"live_data_required": False}, {"expected_entity_ids": ["arbitrary"]}, {"allowed_numbers": [15]}])
def test_answer_cannot_override_criteria(override):
    submitted = answers()
    submitted[0].update(override)
    result = evaluate_answer_set(submitted, traces=traces())
    assert not result["passed"]
    assert any("Unexpected answer fields" in e for e in result["errors"])


@pytest.mark.parametrize("change", [{"entity_ids": ["foreign"]}, {"status": "failed"}, {"source_revision": ""}, {"tool": "invented"}])
def test_invalid_tool_trace_fails(change):
    evidence = traces()
    evidence["feed_less_today"][0].update(change)
    assert not evaluate_answer_set(answers(), traces=evidence)["passed"]


def test_multiline_jsonl_is_supported(tmp_path):
    path = tmp_path / "answers.jsonl"
    path.write_text("\n".join(json.dumps(item) for item in answers()))
    assert load_answer_cases(path) == answers()


def test_loader_does_not_merge_expectations(tmp_path):
    path = tmp_path / "answers.json"
    path.write_text(json.dumps({"answers": [{"id": "feed_less_today", "answer": "x", "live_data_required": False}]}))
    assert not evaluate_answer_set(load_answer_cases(path))["passed"]


def test_command_accepts_complete_manifest(tmp_path, capsys):
    path, evidence = tmp_path / "answers.json", tmp_path / "traces.json"
    path.write_text(json.dumps(answers()))
    evidence.write_text(json.dumps(traces()))
    call_command("run_mnemon_evals", answers=str(path), traces=str(evidence))
    assert "10/10 passed" in capsys.readouterr().out


@pytest.mark.parametrize("content", ["", "{}", "[]", "invalid", '[{"id":"unknown","answer":"x"}]'])
def test_command_rejects_bad_inputs(tmp_path, content):
    path = tmp_path / "answers.json"
    path.write_text(content)
    with pytest.raises(CommandError):
        call_command("run_mnemon_evals", answers=str(path))
