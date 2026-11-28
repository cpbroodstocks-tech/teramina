import json
from unittest.mock import patch

import pytest

from teramina.research.code_rsi import run_code_rsi
from teramina.research.code_seed import SEED_SOURCE
from teramina.research.local_proposer import _extract_sources
from teramina.research.schemas import CodeRSIRequest


def sources(*items):
    return '{"sources": [' + ", ".join(json.dumps(item) for item in items) + "]}"


def test_extract_accepts_bare_array_and_wrapper_and_fences():
    body = sources("a = 1", "b = 2")
    assert _extract_sources(body, 2) == ["a = 1", "b = 2"]
    assert _extract_sources('["a = 1", "b = 2"]', 2) == ["a = 1", "b = 2"]
    assert _extract_sources("```json\n" + body + "\n```", 2) == ["a = 1", "b = 2"]


def test_extract_unwraps_source_items_and_truncates_extras():
    body = sources({"source": "a = 1"}, {"source": "b = 2"}, "c = 3")
    assert _extract_sources(body, 2) == ["a = 1", "b = 2"]


def test_extract_finds_nested_sources_wrapper():
    body = json.dumps({"result": {"sources": ["a = 1", "b = 2"]}})
    assert _extract_sources(body, 2) == ["a = 1", "b = 2"]


def test_local_codes_uses_structured_output_primary():
    from teramina.research import local_proposer
    agent = ('def solve(task):\n return {"value": 0}\n'
             'def propose(source, feedback, count, generation, seed):\n return {"sources":[source]*count,"instruction":"keep"}')
    good = json.dumps({"sources": [agent, agent]})
    events = []
    with patch.object(local_proposer, "_call_structured",
                      return_value=(good, {"input_tokens": 10, "output_tokens": 300},
                                    [{"endpoint": "/api/chat", "format": "json_schema"}])) as structured, \
         patch.object(local_proposer, "_call") as lenient:
        values = local_proposer.local_codes("parent", {"instruction": "keep"}, {"loss": 0.5}, 2, "model",
                                            CodeRSIRequest(max_seconds=7200), 100000, 60,
                                            lambda event: events.append(event))
    assert len(values) == 2
    structured.assert_called_once()
    lenient.assert_not_called()
    usage = [event for event in events if event["kind"] == "rsi_provider_usage"]
    assert len(usage) == 1
    assert usage[0]["attempts"][0]["proposal_attempt"] == 1


def test_local_codes_falls_back_to_lenient_endpoint_on_parse_failure():
    from teramina.research import local_proposer
    agent = ('def solve(task):\n return {"value": 0}\n'
             'def propose(source, feedback, count, generation, seed):\n return {"sources":[source]*count,"instruction":"keep"}')
    good = json.dumps({"sources": [agent, agent]})
    events = []
    with patch.object(local_proposer, "_call_structured", side_effect=ValueError("no content")), \
         patch.object(local_proposer, "_call",
                      return_value=(good, {"input_tokens": 10, "output_tokens": 300},
                                    [{"endpoint": "/v1/chat/completions"}], {})):
        values = local_proposer.local_codes("parent", {"instruction": "keep"}, {"loss": 0.5}, 2, "model",
                                            CodeRSIRequest(max_seconds=7200), 100000, 60,
                                            lambda event: events.append(event))
    assert len(values) == 2
    usage = [event for event in events if event["kind"] == "rsi_provider_usage"]
    assert len(usage) == 1
    assert usage[0]["attempts"][0]["proposal_attempt"] == 2


def test_extract_rejects_empty_and_short_content():
    with pytest.raises(ValueError, match="Local proposal"):
        _extract_sources("", 2)
    with pytest.raises(ValueError, match="Local proposal"):
        _extract_sources(sources("a = 1"), 2)
    with pytest.raises(ValueError, match="Local proposal"):
        _extract_sources('{"unrelated": true}', 2)
    with pytest.raises(ValueError, match="Local proposal"):
        _extract_sources(sources("", ""), 2)


def test_ollama_arm_routes_to_local_proposer_and_archives_candidates():
    children = [SEED_SOURCE, SEED_SOURCE.replace("WINDOW = 14", "WINDOW = 20")]
    with patch("teramina.research.code_rsi.local_codes", return_value=children) as proposer:
        result = run_code_rsi(CodeRSIRequest(proposer="ollama", generations=1), model="fake-local")
    assert proposer.call_count == 2  # recursive and frozen arms
    assert result["archive"]
    assert {entry["arm"] for entry in result["archive"]} == {"recursive", "frozen_proposer", "random_search"}
    assert result["budget"]["arms"]["recursive"]["proposal_calls"] == 1
    assert result["budget"]["arms"]["frozen_proposer"]["proposal_calls"] == 1


def test_ollama_requires_a_model_name():
    with pytest.raises(ValueError, match="requires a local model name"):
        run_code_rsi(CodeRSIRequest(proposer="ollama", generations=1))


def test_ollama_proposal_failures_crash_the_run_and_are_not_silently_accepted():
    with patch("teramina.research.code_rsi.local_codes", side_effect=ValueError("model emitted only reasoning")):
        with pytest.raises(ValueError, match="emitted only reasoning"):
            run_code_rsi(CodeRSIRequest(proposer="ollama", generations=1), model="fake-local")


def test_extract_genomes_accepts_wrapper_and_validates_members():
    from teramina.research.local_proposer import _extract_genomes
    from teramina.research.schemas import AgentGenome
    genomes = [AgentGenome(proposal_instruction=f"instruction {i}") for i in range(3)]
    body = json.dumps({"successors": [g.model_dump() for g in genomes]})
    assert _extract_genomes(body, 3) == genomes
    assert _extract_genomes("```json\n" + body + "\n```", 3) == genomes


def test_extract_genomes_rejects_wrong_count_and_invalid_members():
    from teramina.research.local_proposer import _extract_genomes
    from teramina.research.schemas import AgentGenome
    genomes = [AgentGenome().model_dump() for _ in range(2)]
    with pytest.raises(ValueError, match="requested number"):
        _extract_genomes(json.dumps({"successors": genomes}), 3)
    broken = [AgentGenome().model_dump(), AgentGenome().model_dump(), {**AgentGenome().model_dump(), "window_step": 999}]
    with pytest.raises(ValueError):
        _extract_genomes(json.dumps({"successors": broken}), 3)


def test_local_genome_successors_uses_structured_output_primary():
    from teramina.research import local_proposer
    from teramina.research.schemas import AgentGenome
    good = json.dumps({"successors": [AgentGenome(proposal_instruction=f"instruction {i}").model_dump() for i in range(3)]})
    events = []
    with patch.object(local_proposer, "_call_structured_genomes",
                      return_value=(good, {"input_tokens": 10, "output_tokens": 300},
                                    [{"endpoint": "/api/chat", "format": "json_schema"}])) as structured, \
         patch.object(local_proposer, "_call") as lenient:
        children, _ = local_proposer.local_genome_successors(
            AgentGenome(), 3, {"loss": 0.1}, "model", 2048, 60, 100000, lambda event: events.append(event))
    assert len(children) == 3
    structured.assert_called_once()
    lenient.assert_not_called()
    usage = [event for event in events if event["kind"] == "rsi_provider_usage"]
    assert len(usage) == 1
    assert usage[0]["attempts"][0]["proposal_attempt"] == 1


def test_local_genome_successors_falls_back_to_lenient_endpoint():
    from teramina.research import local_proposer
    from teramina.research.schemas import AgentGenome
    good = json.dumps({"successors": [AgentGenome(proposal_instruction=f"instruction {i}").model_dump() for i in range(3)]})
    events = []
    with patch.object(local_proposer, "_call_structured_genomes", side_effect=ValueError("no content")), \
         patch.object(local_proposer, "_call",
                      return_value=(good, {"input_tokens": 10, "output_tokens": 300},
                                    [{"endpoint": "/v1/chat/completions"}], {})):
        children, _ = local_proposer.local_genome_successors(
            AgentGenome(), 3, {"loss": 0.1}, "model", 2048, 60, 100000, lambda event: events.append(event))
    assert len(children) == 3
    usage = [event for event in events if event["kind"] == "rsi_provider_usage"]
    assert len(usage) == 1
    assert usage[0]["attempts"][0]["proposal_attempt"] == 2
