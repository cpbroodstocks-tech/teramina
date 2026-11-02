"""Historical features must use observations, not retrospective completion."""
from datetime import datetime
from math import isnan
from types import SimpleNamespace
from unittest.mock import patch
from io import StringIO

import pandas as pd
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData
from teramina.cycle_data.services.cycle_data_service import CycleService
from teramina.feeding.services.feeding_ml_service import FeedingMLService
from teramina.feeding.models.feeding_ml_model import FeedingModelArtifact
from teramina.pond.models.pond_model import Pond
from teramina.farm.models.farm_model import Farm


@pytest.fixture
def crop():
    pond = Pond(name="Feature observation test", size=1000).save()
    cycle = Cycle(pond_id=str(pond.id), start_date=datetime(2026, 9, 1)).save()
    yield str(cycle.id)
    CycleData.objects(cycle_id=str(cycle.id)).delete()
    cycle.delete()
    pond.delete()


def completed_rows(future_abw, future_stocking):
    frame = pd.DataFrame({
        "doc": range(1, 21), "date": pd.date_range("2026-09-01", periods=20),
        "abw": [1] + [None] * 18 + [future_abw],
        "initial_stocking": [None] * 19 + [future_stocking],
        "do": [None] * 19 + [6], "temperature": [None] * 19 + [28],
        "nh3": [None] * 19 + [.1], "sr": [1] + [None] * 19,
    })
    return persisted_rows(frame)


def persisted_rows(frame):
    service = CycleService()
    service._source_type = "csv"
    records = service._CycleService__completing_data(frame).to_dict("records")
    # Import attaches captured source metadata after running the numeric pipeline.
    for row, metadata in zip(records, service._observation_metadata):
        row["measurement_metadata"] = metadata
    return records


@pytest.mark.parametrize("future_abw,future_stocking", [(20, 100000), (40, 200000)])
def test_future_samples_cannot_supply_predecision_features(crop, future_abw, future_stocking):
    CycleData(cycle_id=crop, result_data=completed_rows(future_abw, future_stocking)).save()
    features = FeedingMLService.extract_features(crop, 12)
    assert features is not None  # Ten earlier rows; the sufficiency guard cannot mask leakage.
    assert features["abw_current"] == 1
    assert features["adg_last_7d"] == 0
    assert isnan(features["stocking_density"])
    assert isnan(features["do_avg_3d"])
    assert isnan(features["temp_avg_3d"])
    assert isnan(features["nh3_avg_3d"])
    assert features["do_stress_days_7d"] == 0
    assert features["nh3_stress_days_7d"] == 0


def test_recorded_csv_aliases_are_used_without_imputed_repetitions(crop):
    # A genuine earlier sample; incomplete neighboring days are not observations.
    frame = pd.DataFrame({
        "doc": range(1, 21), "date": pd.date_range("2026-09-01", periods=20),
        "abw": [1] + [None] * 18 + [20],
        "initial_stocking": [1000] + [None] * 19,
        "population": [1000] + [None] * 19,
        "do": [6] + [None] * 8 + [4.5] + [None] * 10,
        "temperature": [28] + [None] * 8 + [29] + [None] * 10,
        "nh3": [.1] + [None] * 8 + [0] + [None] * 10,
        "feed_given": [None] * 9 + [3] + [None] * 10,
        "sr": [1] + [None] * 19,
    })
    rows = persisted_rows(frame)
    CycleData(cycle_id=crop, result_data=rows).save()
    features = FeedingMLService.extract_features(crop, 12)
    assert features is not None
    assert features["abw_current"] == 1
    assert features["do_avg_3d"] == 4.5
    assert features["temp_avg_3d"] == 29
    assert features["nh3_avg_3d"] == 0
    assert features["fcr_current"] == 3


def test_previous_feature_contract_cannot_predict_with_changed_inputs(crop):
    artifact = SimpleNamespace(model_bytes=b"previous-model", metrics={"feature_contract": "pre-decision-v2"})
    with patch("teramina.feeding.services.feeding_ml_service.FeedingModelArtifact") as models, \
            patch.object(FeedingMLService, "extract_features", return_value=None) as extract:
        models.objects.return_value.first.return_value = artifact
        assert FeedingMLService.predict(crop, 60) is None
        extract.assert_not_called()


def test_future_dated_sample_cannot_hide_behind_earlier_doc(crop):
    rows = [{"doc": day, "date": f"2026-09-{day:02d}", "abw": 1} for day in range(1, 11)]
    rows.append({"doc": 11, "date": "2026-09-20", "abw": 99})
    CycleData(cycle_id=crop, result_data=rows).save()
    features = FeedingMLService.extract_features(crop, 12)
    assert features is not None
    assert features["abw_current"] == 1


def test_feature_dates_use_the_farm_calendar(crop):
    farm = Farm(name="Timezone feature test", timezone="America/New_York").save()
    pond = Pond.objects(id=Cycle.objects(id=crop).first().pond_id).first()
    pond.farm_id = str(farm.id)
    pond.save()
    try:
        rows = [{"doc": day, "date": f"2026-09-{day:02d}", "abw": 1} for day in range(1, 10)]
        # UTC September11 is still September10 in this farm's calendar.
        rows.append({"doc": 10, "date": "2026-09-11T03:00:00+00:00", "abw": 2})
        CycleData(cycle_id=crop, result_data=rows).save()
        features = FeedingMLService.extract_features(crop, 12)
        assert features is not None
        assert features["abw_current"] == 2
    finally:
        farm.delete()


@pytest.mark.parametrize("contract,compatible", [
    ("pre-decision-v2", False), ("pre-decision-v3-observations", True),
])
def test_model_selection_uses_current_contract_without_activating(contract, compatible):
    artifact = FeedingModelArtifact(version=f"observation-test-{contract}",
                                    metrics={"feature_contract": contract}, is_active=False).save()
    try:
        output = StringIO()
        if compatible:
            call_command("select_feeding_model", artifact.version, stdout=output)
            assert "Experimental comparison" in output.getvalue()
        else:
            with pytest.raises(CommandError, match="compatible"):
                call_command("select_feeding_model", artifact.version, stdout=output)
        artifact.reload()
        assert artifact.is_active is False
    finally:
        artifact.delete()
