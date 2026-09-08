import json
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
