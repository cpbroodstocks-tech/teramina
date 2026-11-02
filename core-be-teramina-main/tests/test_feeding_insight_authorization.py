"""Authorization regressions using actual ownership and persistence boundaries."""

import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from bson import ObjectId

from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData, ForecastData, ResultData
from teramina.farm.models.farm_model import Farm
from teramina.feeding.controllers.feed_controller import edit_feed_tray_data
from teramina.feeding.models.feed_realization_model import FeedRealization
from teramina.feeding.schemas.feed_schema import FeedUpdateSchema
from teramina.feeding.services.feed_realization_service import FeedRealizationService
from teramina.pond.models.pond_model import Pond
from teramina.summarize.controllers.insight_controller import stream_insight
from teramina.summarize.services import insight_service


@pytest.fixture
def crops():
    records = []
    for owner in ("authorization-owner", "authorization-other"):
        farm = Farm(name=owner, user_id=owner).save()
        pond = Pond(name="Pond", farm_id=str(farm.id)).save()
        cycle = Cycle(pond_id=str(pond.id), start_date=datetime(2026, 9, 1)).save()
        cid = str(cycle.id)
        feed = FeedRealization(cycle_id=cid, doc=1, feed_given=10, feed_ration=1).save()
        for model in (CycleData, ResultData, ForecastData):
            model(cycle_id=cid, result_data=[{"doc": 1, "biomass_kg": 1000, "fr": 1}]).save()
        records.append((owner, farm, pond, cycle, feed))
    yield records
    for _, farm, pond, cycle, _ in records:
        for model in (CycleData, ResultData, ForecastData, FeedRealization):
            model.objects(cycle_id=str(cycle.id)).delete()
        cycle.delete()
        pond.delete()
        farm.delete()


@pytest.mark.parametrize("target", ["foreign", "missing"])
def test_feed_edit_rejects_unrelated_ration_before_any_effect(crops, target):
    owner, _, _, cycle, _ = crops[0]
    ration_id = str(crops[1][4].id) if target == "foreign" else str(ObjectId())
    models = (CycleData, ResultData, ForecastData, FeedRealization)
    ids = [str(record[3].id) for record in crops]
    before = [list(model.objects(cycle_id__in=ids).as_pymongo()) for model in models]
    with patch("teramina.feeding.controllers.feed_controller.get_signed_in_user", return_value=SimpleNamespace(id=owner)), \
         patch.object(FeedRealizationService, "_FeedRealizationService__generate_update_data", side_effect=ValueError("recompute failed")) as regenerate, \
         patch.object(FeedRealizationService, "_FeedRealizationService__update_fr_cycle_data") as update_raw:
        code, _ = edit_feed_tray_data(None, str(cycle.id), ration_id, FeedUpdateSchema(feed_given=99))
    assert code == 400
    assert [list(model.objects(cycle_id__in=ids).as_pymongo()) for model in models] == before
    update_raw.assert_not_called()
    regenerate.assert_not_called()


def test_feed_edit_owned_ration_keeps_update_and_recompute(crops):
    owner, _, _, cycle, feed = crops[0]
    with patch("teramina.feeding.controllers.feed_controller.get_signed_in_user", return_value=SimpleNamespace(id=owner)), \
         patch.object(FeedRealizationService, "_FeedRealizationService__generate_update_data") as regenerate:
        code, response = edit_feed_tray_data(None, str(cycle.id), str(feed.id), FeedUpdateSchema(feed_given=20, feed_leftover=0))
    assert code == 200
    assert response.payload == {"feed_given": 20, "feed_leftover": 0}
    feed.reload()
    assert (feed.feed_given, feed.feed_ration, feed.feed_leftover) == (20, 2, 0)
    assert CycleData.objects(cycle_id=str(cycle.id)).first().result_data[0]["fr"] == 2
    regenerate.assert_called_once_with()
    assert crops[1][4].reload().feed_given == 10


@pytest.mark.parametrize("name", list(insight_service._INSIGHT_TOOL_REGISTRY))
@pytest.mark.parametrize("tool_input", [{"cycle_id": "foreign"}, {}, {"cycle_id": None}, {"cycle_id": ["owned"]}, None, []])
def test_insight_dispatch_rejects_out_of_scope_and_malformed_inputs(name, tool_input):
    tool = Mock(return_value={"private": "foreign data"})
    with patch.dict(insight_service._INSIGHT_TOOL_REGISTRY, {name: tool}):
        result = insight_service._run_insight_tool(name, tool_input, authorized_cycle_id="owned")
    assert "error" in json.loads(result)
    tool.assert_not_called()


def test_insight_dispatch_preserves_authorized_tool_arguments():
    tool = Mock(return_value={"average_do": 5})
    with patch.dict(insight_service._INSIGHT_TOOL_REGISTRY, {"get_water_quality": tool}):
        result = insight_service._run_insight_tool("get_water_quality", {"cycle_id": "owned", "days": 3}, authorized_cycle_id="owned")
    assert json.loads(result) == {"average_do": 5}
    tool.assert_called_once_with(cycle_id="owned", days=3)


def test_insight_dispatch_reads_real_owned_cycle_metrics(crops):
    owned, foreign = [str(record[3].id) for record in crops]
    CycleData.objects(cycle_id=owned).update(set__result_data=[{"doc": 1, "abw": 10}])
    CycleData.objects(cycle_id=foreign).update(set__result_data=[{"doc": 1, "abw": 42}])
    result = insight_service._run_insight_tool("get_growth_metrics", {"cycle_id": owned}, authorized_cycle_id=owned)
    assert json.loads(result)["latest_abw_g"] == 10


def test_stream_binds_model_tool_requests_to_controller_authorized_cycle(crops):
    owner, _, _, cycle, _ = crops[0]
    foreign_cycle = str(crops[1][3].id)
    tool = Mock(return_value={"private": "foreign-secret-value"})
    block = SimpleNamespace(type="tool_use", name="get_growth_metrics", input={"cycle_id": foreign_cycle}, id="call-1")
    client = Mock()
    client.messages.create.side_effect = [
        SimpleNamespace(stop_reason="tool_use", content=[block]),
        SimpleNamespace(stop_reason="stop_sequence", content=[SimpleNamespace(text="No authorized measurements")]),
    ]
    with patch("teramina.summarize.controllers.insight_controller.get_signed_in_user", return_value=SimpleNamespace(id=owner)), \
         patch.object(insight_service, "_get_client", return_value=client), \
         patch.dict(insight_service._INSIGHT_TOOL_REGISTRY, {"get_growth_metrics": tool}):
        response = stream_insight(None, str(cycle.id))
        events = b"".join(response.streaming_content).decode()
    tool.assert_not_called()
    messages = client.messages.create.call_args_list[1].kwargs["messages"]
    tool_result = json.loads(messages[-1]["content"][0]["content"])
    assert "error" in tool_result
    assert "foreign-secret-value" not in str(messages)
    assert "foreign-secret-value" not in events
    assert '"type": "done"' in events


def test_stream_controller_rejects_foreign_cycle_before_model_call(crops):
    with patch("teramina.summarize.controllers.insight_controller.get_signed_in_user", return_value=SimpleNamespace(id=crops[0][0])), \
         patch.object(insight_service, "_get_client") as client:
        response = stream_insight(None, str(crops[1][3].id))
        events = b"".join(response.streaming_content).decode()
    assert "Unauthorized" in events
    client.assert_not_called()
