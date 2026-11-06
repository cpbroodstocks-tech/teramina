"""Validate numerical answers and recommendation cards against this turn's evidence."""
import json
import re
from pydantic import BaseModel, Field, ValidationError


class Evidence(BaseModel):
    tool: str
    source: str
    value: float = Field(allow_inf_nan=False)


class Answer(BaseModel):
    response: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)


class RecommendationCard(BaseModel):
    state: str = Field(min_length=1)
    risk: str = Field(min_length=1)
    action: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    tradeoff: str = Field(min_length=1)
    next_check: str = Field(min_length=1)
    success_signal: str = Field(min_length=1)
    assumptions: list[str]
    evidence: list[Evidence] = Field(min_length=1)


def metric_nodes(value):
    if isinstance(value, dict):
        if "source" in value and "value" in value:
            yield value
        for nested in value.values():
            yield from metric_nodes(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from metric_nodes(nested)


def validate_recommendation(text, traces, language="en"):
    fallback = ("Data belum cukup untuk rekomendasi. Mohon perbarui pengukuran kolam dan tanyakan kembali."
                if language == "id" else "Current evidence is insufficient for a recommendation. Update the pond measurements and ask again.")
    try:
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return fallback, []
        card = None if payload.get("recommendation") is None else RecommendationCard.model_validate(payload["recommendation"])
        answer = card or Answer.model_validate(payload)
        for evidence in answer.evidence:
            nodes = [node for trace in traces if trace["tool"] == evidence.tool for node in metric_nodes(trace["result"])]
            if not any(node.get("source") == evidence.source and node.get("value") == evidence.value
                       and node.get("freshness") == "fresh" for node in nodes):
                return fallback, []
        allowed = {evidence.value for evidence in answer.evidence}
        fields = ([card.state, card.risk, card.action, card.reason, card.tradeoff, card.next_check,
                   card.success_signal, *card.assumptions] if card else [answer.response])
        for field in fields:
            numbers = re.findall(r"(?<!\w)[+-]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?", field.replace("−", "-"))
            if any(float(number.replace(",", "")) not in allowed for number in numbers):
                return fallback, []
        if not card:
            return answer.response, []
        result = card.model_dump()
        result.update(experimental=True, uncertainty="uncalibrated", outcome_evidence="unverified")
        # Render validated fields only; free-form model text cannot bypass the card.
        return "\n\n".join(f"{key.replace('_', ' ').title()}: {result[key]}" for key in
                            ("state", "risk", "action", "reason", "tradeoff", "next_check", "success_signal")), [result]
    except (ValueError, KeyError, TypeError, ValidationError):
        return fallback, []
