from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from teramina.farm.models.farm_model import Farm
from teramina.pond.models.pond_model import Pond
from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData, ResultData
from teramina.feeding.models.feeding_recommendation_model import FeedingRecommendation
from teramina.feeding.services.feeding_recommendation_service import FeedingRecommendationService
from teramina.agent.models.agent_model import ControlLoopRecord, WorkflowTask, AgentMemory
from teramina.agent.schemas.agent_schema import ControlLoopCreateSchema, ControlLoopOutcomeSchema
from teramina.agent.services.agent_service import AgentService


@pytest.fixture
def crop():
    farm = Farm(name="Integrity", user_id="integrity-user").save()
    pond = Pond(farm_id=str(farm.id), name="P1").save()
    cycle = Cycle(pond_id=str(pond.id), start_date=datetime.now() - timedelta(days=44)).save()
    cid = str(cycle.id)
    yield farm, pond, cycle
    for model in (CycleData, ResultData, FeedingRecommendation, ControlLoopRecord, WorkflowTask, AgentMemory):
        model.objects(cycle_id=cid).delete()
    cycle.delete()
    pond.delete()
    farm.delete()


def test_real_reader_uses_biomass_and_preserves_corrected_history(crop):
    _, _, cycle = crop
    cid = str(cycle.id)
    raw = CycleData(cycle_id=cid, result_data=[{"doc": 45, "abw": 10, "population": 100000, "do_avg": 6, "nh3": 0}]).save()
    code, first = FeedingRecommendationService.get_recommendation(cid, 45)
    assert code == 200
    assert first.payload["input_snapshot"]["biomass"]["value"] == 1000
    assert first.payload["recommended_ration_kg"] > 15
    _, cached = FeedingRecommendationService.get_recommendation(cid, 45)
    assert cached.payload["id"] == first.payload["id"]
    raw.result_data[0]["population"] = 50000
    raw.save()
    _, corrected = FeedingRecommendationService.get_recommendation(cid, 45)
    assert corrected.payload["id"] != first.payload["id"]
    assert corrected.payload["recommended_ration_kg"] < first.payload["recommended_ration_kg"]
    assert FeedingRecommendation.objects(cycle_id=cid).count() == 2


def test_missing_inputs_only_generate_explicit_scenarios(crop):
    _, _, cycle = crop
    cid = str(cycle.id)
    _, missing = FeedingRecommendationService.get_recommendation(cid, 45)
    assert missing.payload["status"] == "needs_measurement"
    assumptions = dict(abw=10, population=100000, do_avg=6, nh3=0)
    _, scenario = FeedingRecommendationService.get_recommendation(cid, 45, assumptions=assumptions)
    assert scenario.payload["status"] == "assumed_scenario"
    assert scenario.payload["assumptions"] == assumptions
    assert CycleData.objects(cycle_id=cid).count() == 0
    assert WorkflowTask.objects(cycle_id=cid).count() == 0


def test_retry_and_unknown_outcome_do_not_duplicate_or_close(crop):
    farm, pond, cycle = crop
    data = ControlLoopCreateSchema(farm_id=str(farm.id), pond_id=str(pond.id), cycle_id=str(cycle.id),
        request_id="retry-test", action="Recheck DO", next_check_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat())
    _, first = AgentService.create_control_loop("integrity-user", data)
    _, second = AgentService.create_control_loop("integrity-user", data)
    assert first.payload["id"] == second.payload["id"]
    assert WorkflowTask.objects(cycle_id=str(cycle.id)).count() == 1
    _, unknown = AgentService.record_control_loop_outcome("integrity-user", first.payload["id"],
        ControlLoopOutcomeSchema(outcome="Need another reading", outcome_status="unknown"))
    assert unknown.payload["status"] == "awaiting_outcome"
    with patch("teramina.agent.services.agent_service.index_agent_memory"):
        for _ in range(2):
            AgentService.record_control_loop_outcome("integrity-user", first.payload["id"],
                ControlLoopOutcomeSchema(outcome="Reading confirmed", outcome_status="worked"))
    assert AgentMemory.objects(cycle_id=str(cycle.id)).count() == 1
    code, _ = AgentService.record_control_loop_outcome("other", first.payload["id"], ControlLoopOutcomeSchema(outcome="wrong"))
    assert code == 400


def test_scenario_endpoint_rejects_other_owner_and_invalid_inputs(crop):
    from types import SimpleNamespace
    from pydantic import ValidationError
    from teramina.feeding.controllers.feeding_recommendation_controller import create_scenario
    from teramina.feeding.schemas.feeding_recommendation_schema import FeedingScenarioSchema
    _, _, cycle = crop
    with patch("teramina.feeding.controllers.feeding_recommendation_controller.get_signed_in_user", return_value=SimpleNamespace(id="other")):
        code, _ = create_scenario(None, str(cycle.id), FeedingScenarioSchema(doc=45, abw=10))
    assert code == 401
    with pytest.raises(ValidationError):
        FeedingScenarioSchema(doc=45, population=-1)


def test_advisory_snapshot_is_owned_and_immutable(crop):
    from teramina.advisory.schemas.advisory_schema import AdvisoryCaseCreateSchema
    from teramina.advisory.services.advisory_service import AdvisoryService
    from teramina.advisory.models.advisory_model import AdvisoryCase
    _, _, cycle = crop
    cid = str(cycle.id)
    raw = CycleData(cycle_id=cid, result_data=[{"doc": 45, "do_avg": 6}]).save()
    request = AdvisoryCaseCreateSchema(case_type="farm_diagnostic", cycle_id=cid)
    code, _ = AdvisoryService.create_case("other", request)
    assert code == 401
    code, response = AdvisoryService.create_case("integrity-user", request)
    assert code == 200
    case = AdvisoryCase.objects(id=response.payload["case"]["id"]).first()
    raw.result_data[0]["do_avg"] = 2
    raw.save()
    case.reload()
    assert case.evidence_snapshot["state"]["metrics"]["do_avg"]["value"] == 6
    assert case.farm_id
    case.delete()


def test_ml_features_exclude_the_decision_day_and_missing_leftover(crop):
    import math
    from teramina.feeding.services.feeding_ml_service import FeedingMLService
    _, _, cycle = crop
    rows = [{"doc": doc, "abw": 10, "population": 10000, "initial_stocking": 10000,
             "feed_given_kg": 1, "do_avg": 6, "temp_avg": 28, "nh3": 0} for doc in range(1, 12)]
    rows.append({"doc": 12, "feed_given_kg": 99999, "abw": 99})
    CycleData(cycle_id=str(cycle.id), result_data=rows).save()
    features = FeedingMLService.extract_features(str(cycle.id), 12)
    assert features["abw_current"] == 10
    assert features["fcr_current"] == .11
    assert math.isnan(features["leftover_ratio_avg_3d"])
