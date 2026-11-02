"""File observation provenance survives model completion and persistence."""
from datetime import datetime, timezone
from unittest.mock import patch

import pandas as pd
import pytest

from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData, ResultData
from teramina.cycle_data.models.upload_log_model import DataUploadLog
from teramina.cycle_data.services.cycle_data_service import CycleService
from teramina.cycle_data.services.cycle_state import get_cycle_state, observation_row, build_cycle_state
from teramina.helpers.constant_column import Column
from teramina.user.models.user_model import User


@pytest.fixture
def imported_crop():
    user = User(name="Import", email="observation-import@test.com").save()
    cycle = Cycle(start_date=datetime(2026, 9, 18)).save()
    yield str(cycle.id), str(user.id)
    for model in (CycleData, ResultData, DataUploadLog):
        model.objects(cycle_id=str(cycle.id)).delete()
    cycle.delete()
    user.delete()


def import_file(tmp_path, imported_crop, extension, future_abw=2, separate_costs=False):
    cid, uid = imported_crop
    frame = pd.DataFrame({"doc": [1, 10], "date": ["2026-09-18", "2026-09-27"],
        "do": [5, None], "temperature": [28, None], "nh3": [0.01, None], "abw": [1, future_abw],
        "sr": [90, 80], "initial_stocking": [100000, None], "fr": [3, 3]})
    for name in Column.cost_columns:
        frame[name] = 0
    path = tmp_path / f"observations.{extension}"
    if extension == "csv":
        frame.to_csv(path, index=False)
    else:
        with pd.ExcelWriter(path) as writer:
            if separate_costs:
                frame = frame.drop(columns=Column.cost_columns)
                pd.DataFrame({"kategori": ["feed"], "bahan": ["pellets"], "harga_satuan": [2]}).to_excel(writer, sheet_name="cost_item", index=False)
                pd.DataFrame({"pellets": [1] * 10}).to_excel(writer, sheet_name="cost_spending", index=False)
            frame.to_excel(writer, sheet_name="daily_data", index=False)
    module = "teramina.cycle_data.services.cycle_data_service"
    def model_data(data):
        result = data.copy()
        result["category"] = "historical"
        result["population"] = 90000 + future_abw
        result["biomass_kg"] = result["abw"] * result["population"] / 1000
        return result
    def save_historical(cycle_id, data):
        ResultData.objects(cycle_id=cycle_id).update_one(set__result_data=data.to_dict("records"), upsert=True)
    with patch(f"{module}.CombinedDataGenerator") as generator, \
         patch(f"{module}.waterquality_columns_checker", return_value=[]), \
         patch(f"{module}.update_historical_data_result", side_effect=save_historical), \
         patch(f"{module}.combine_with_df", side_effect=lambda cycle_id, df: df), \
         patch(f"{module}.PineconeIndexing") as indexing, \
         patch(f"{module}.update_forecast_combined_data_result"), patch(f"{module}.set_last_updated"):
        generator.return_value.generate_data.side_effect = model_data
        indexing.return_value.create_index.return_value = []
        code, result = CycleService().add_cycle_data(cid, str(path), uid, source_type=extension)
    assert code == 200, result.message
    return CycleData.objects(cycle_id=cid).first().result_data


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_old_sensor_is_not_a_fresh_observation_after_import(tmp_path, imported_crop, extension):
    rows = import_file(tmp_path, imported_crop, extension)
    assert rows[-1]["do"] == 5  # Model consumers retain their completed frame.
    state = get_cycle_state(imported_crop[0], now=datetime(2026, 9, 27, 12, tzinfo=timezone.utc))
    assert state["metrics"]["do_avg"]["observed_at"] == "2026-09-18"
    assert state["metrics"]["do_avg"]["age_days"] == 9
    assert state["metrics"]["do_avg"]["freshness"] == "stale"
    assert rows[-1]["measurement_metadata"]["do_avg"]["value"] is None
    assert rows[0]["measurement_metadata"]["do_avg"]["provenance"] == "measured"


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_future_sample_cannot_change_earlier_operational_state(tmp_path, imported_crop, extension):
    states = []
    for future in (2, 3):
        import_file(tmp_path, imported_crop, extension, future_abw=future)
        states.append(get_cycle_state(imported_crop[0], doc=5, now=datetime(2026, 9, 27, 12, tzinfo=timezone.utc)))
    for state in states:
        assert state["metrics"]["abw"]["value"] == 1
        assert state["metrics"]["abw"]["observed_at"] == "2026-09-18"
        assert state["metrics"]["population"]["value"] is None
        assert state["metrics"]["biomass"]["value"] is None
        assert any(issue["code"] == "unverified_derived_lineage" for issue in state["data_quality"])
    assert states[0]["metrics"] == states[1]["metrics"]


def test_xlsx_separate_cost_sheets_preserve_observation_contract(tmp_path, imported_crop):
    rows = import_file(tmp_path, imported_crop, "xlsx", separate_costs=True)
    assert rows[0]["feeding_cost"] == 2
    assert observation_row(rows[-1])["do"] is None
    assert observation_row(rows[0])["do"] == 5


def test_completion_preserves_actual_dates_and_original_sr():
    frame = pd.DataFrame({"doc": [1, 3], "date": ["2026-09-18", "2026-09-22"],
        "do": [5, 0], "temperature": [28, 29], "nh3": [0, 0], "abw": [1, 2],
        "sr": [80, 90], "initial_stocking": [100, None]})
    service = CycleService()
    completed = service._CycleService__completing_data(frame)
    assert completed.iloc[-1]["date"].date().isoformat() == "2026-09-22"
    assert completed.iloc[-1]["sr"] == 0.8
    rows = completed.to_dict("records")
    for row, metadata in zip(rows, service._observation_metadata):
        row["measurement_metadata"] = metadata
    assert observation_row(rows[-1])["sr"] == 90
    assert observation_row(rows[-1])["do"] == 0
    assert observation_row(rows[1])["initial_stocking"] is None
    state = build_cycle_state(rows, cycle_id="test", start_date=datetime(2026, 9, 18), now=datetime(2026, 9, 27, tzinfo=timezone.utc))
    assert any(issue["code"] == "date_doc_conflict" for issue in state["data_quality"])
