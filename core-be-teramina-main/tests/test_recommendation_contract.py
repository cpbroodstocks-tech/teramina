import json
import pytest
from teramina.agent.services.recommendation_contract import validate_recommendation


def test_card_requires_exact_fresh_tool_evidence():
    card = dict(state="Declining DO", risk="Review needed", action="Recheck DO", reason="Decline",
                tradeoff="Time to sample", next_check="Now", success_signal="Confirmed reading", assumptions=[],
                evidence=[dict(tool="get_cycle_metrics", source="row1", value=3)])
    text = json.dumps({"recommendation": card})
    trace = [{"tool": "get_cycle_metrics", "result": {"value": 3, "source": "row1", "freshness": "fresh"}}]
    assert len(validate_recommendation(text, trace)[1]) == 1
    trace[0]["result"]["freshness"] = "stale"
    assert validate_recommendation(text, trace)[1] == []
    assert validate_recommendation(text, [])[1] == []


def test_malformed_recommendation_becomes_data_request():
    text, cards = validate_recommendation("Recommendation: feed 99 kg", [])
    assert "99" not in text
    assert cards == []


def test_unstructured_prescription_is_not_displayed():
    text, cards = validate_recommendation("Feed 99 kg now", [])
    assert "99" not in text and not cards


def test_plain_response_cannot_bypass_numerical_evidence():
    answer = "Increase feed to 999 kg today; expected growth is 42 g tomorrow."
    text, cards = validate_recommendation(json.dumps({"response": answer, "recommendation": None}), [])
    assert "999" not in text and "42" not in text and not cards


@pytest.mark.parametrize("freshness", ["fresh", "stale", "unknown"])
def test_plain_numerical_answer_requires_matching_fresh_citation(freshness):
    answer = "Recorded DO is 3 mg/L."
    payload = {"response": answer, "recommendation": None,
               "evidence": [{"tool": "get_cycle_metrics", "source": "row1", "value": 3}]}
    trace = [{"tool": "get_cycle_metrics", "result": {"value": 3, "source": "row1", "freshness": freshness}}]
    assert (validate_recommendation(json.dumps(payload), trace)[0] == answer) == (freshness == "fresh")
    payload["evidence"][0]["source"] = "invented-row"
    assert validate_recommendation(json.dumps(payload), trace)[0] != answer


@pytest.mark.parametrize("field", ["next_check", "success_signal", "assumptions"])
def test_all_visible_card_fields_require_numerical_evidence(field):
    card = dict(state="DO is 3", risk="Review needed", action="Recheck DO", reason="Decline",
                tradeoff="Time to sample", next_check="Now", success_signal="Confirmed reading", assumptions=[],
                evidence=[dict(tool="get_cycle_metrics", source="row1", value=3)])
    card[field] = ["999 g"] if field == "assumptions" else "999 g"
    trace = [{"tool": "get_cycle_metrics", "result": {"value": 3, "source": "row1", "freshness": "fresh"}}]
    text, cards = validate_recommendation(json.dumps({"recommendation": card}), trace)
    assert "999" not in text and not cards


@pytest.mark.parametrize("answer,value,accepted", [("Change is -3 g", 3, False), ("Change is -3 g", -3, True),
                                                  ("Recorded value is 3e2", 3, False), ("Recorded value is .3", 0.3, True)])
def test_numeric_sign_and_notation_are_checked(answer, value, accepted):
    payload = {"response": answer, "recommendation": None,
               "evidence": [{"tool": "get_cycle_metrics", "source": "row1", "value": value}]}
    trace = [{"tool": "get_cycle_metrics", "result": {"value": value, "source": "row1", "freshness": "fresh"}}]
    assert (validate_recommendation(json.dumps(payload), trace)[0] == answer) == accepted


def test_greeting_needs_no_metrics_and_non_object_json_falls_back():
    assert validate_recommendation('{"response":"Hello","recommendation":null}', []) == ("Hello", [])
    for raw in ("[]", "null", "3"):
        text, cards = validate_recommendation(raw, [])
        assert "insufficient" in text and not cards
