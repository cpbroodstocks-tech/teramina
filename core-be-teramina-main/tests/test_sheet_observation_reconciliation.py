"""Sheets observations reconcile against real document models, with Google calls mocked."""
from datetime import datetime
from unittest.mock import MagicMock

import pytest

from tests.conftest import _build_sheets_service
from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData, ResultData
from teramina.feeding.models.feed_realization_model import FeedRealization
from teramina.feeding.schemas.feed_schema import FeedDataSchema, FeedUpdateSchema
from teramina.feeding.services.feed_realization_service import FeedRealizationService
from teramina.google_sheets.services import sheet_service as sheets


def daily(feed="10", row_id="daily-one", date="2024-01-01", delete=""):
    return [date, "", "5", "7", "", "28", "30", "", "", "", "", "", "", feed, "1", "", "", "", "", "", row_id, delete]


@pytest.fixture
def sync(monkeypatch):
    for model in (Cycle, CycleData, FeedRealization, ResultData):
        model.drop_collection()
    cycle = Cycle(start_date=datetime(2024, 1, 1)).save()
    cycle_id = str(cycle.id)
    integration = MagicMock(spreadsheet_id="sheet-one", rows_synced=0)
    model = MagicMock()
    model.objects.return_value.first.return_value = integration
    monkeypatch.setattr(sheets, "SheetIntegration", model)
    monkeypatch.setattr(sheets, "SheetSyncLog", MagicMock())

    def run(rows, *, abw=None, mortality=None, dry_run=False):
        service = _build_sheets_service({"DAILY_LOG": rows, "ABW_SAMPLING": abw or [], "MORTALITY": mortality or []})
        monkeypatch.setattr(sheets, "_get_sheets_service", lambda: service)
        return sheets.SheetService.sync_cycle(cycle_id, dry_run=dry_run)

    run.cycle_id = cycle_id
    yield run
    for model in (Cycle, CycleData, FeedRealization, ResultData):
        model.drop_collection()


def raw(sync):
    return CycleData.objects(cycle_id=sync.cycle_id).get().result_data


def feeds(sync):
    return list(FeedRealization.objects(cycle_id=sync.cycle_id))


def test_explicit_zero_do_is_validated_without_substituting_average(sync):
    row = daily()
    row[4] = "0"
    result = sync([row])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert any(issue["field"] == "do_avg" and issue["raw_value"] == "0.0" for issue in result["rejected_rows"])
    assert CycleData.objects(cycle_id=sync.cycle_id).count() == 0


def test_explicit_zero_temperature_is_validated_without_substitution(sync):
    row = daily()
    row[7] = "0"
    result = sync([row])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert any(issue["field"] == "temp_avg" and issue["raw_value"] == "0.0" for issue in result["rejected_rows"])
    assert CycleData.objects(cycle_id=sync.cycle_id).count() == 0
    assert feeds(sync) == []


def test_zero_correction_updates_owned_feed_without_changing_recommendation(sync):
    sync([daily()])
    feed = feeds(sync)[0]
    feed.feed_ration = 4.25
    feed.save()
    sync([daily("0")])
    sync([daily("0")])
    assert raw(sync)[0]["feed_given_kg"] == 0
    assert len(feeds(sync)) == 1
    assert feeds(sync)[0].feed_given == 0
    assert feeds(sync)[0].feed_ration == 4.25
    assert getattr(feeds(sync)[0], "source", None) == "google_sheets"
    assert getattr(feeds(sync)[0], "sheet_row_id", None) == "daily-one"


def test_new_feed_total_does_not_become_a_recommendation(sync):
    sync([daily()])
    assert feeds(sync)[0].feed_ration is None


@pytest.mark.parametrize("blank", ["", None, "N/A", "-"])
def test_blank_clears_owned_feed_instead_of_leaving_old_total(sync, blank):
    sync([daily()])
    sync([daily(blank)])
    assert raw(sync)[0].get("feed_given_kg") is None
    assert feeds(sync) == []


def test_missing_whole_row_is_not_a_deletion(sync):
    sync([daily()])
    sync([])
    assert raw(sync)[0]["feed_given_kg"] == 10
    assert feeds(sync)[0].feed_given == 10


@pytest.mark.parametrize("ration", [0, 1])
def test_unowned_feed_collision_is_rejected_without_guessing_ownership(sync, ration):
    manual = FeedRealization(cycle_id=sync.cycle_id, doc=1, ration_number=ration, feed_given=12, feed_ration=3).save()
    result = sync([daily("0")])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert any("feed_source_conflict" in issue["reason"] for issue in result["rejected_rows"])
    assert manual.reload().feed_given == 12
    assert manual.feed_ration == 3
    assert CycleData.objects(cycle_id=sync.cycle_id).count() == 0


def test_owned_total_with_manual_ration_rejects_numeric_correction_but_blank_preserves_manual(sync):
    sync([daily()])
    manual = FeedRealization(cycle_id=sync.cycle_id, doc=1, ration_number=1, feed_given=2, feed_ration=3).save()
    result = sync([daily("0")])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert raw(sync)[0]["feed_given_kg"] == 10
    sync([daily("")])
    assert len(feeds(sync)) == 1
    assert feeds(sync)[0].id == manual.id
    assert feeds(sync)[0].feed_given == 2


def test_daily_delete_preserves_same_day_sampling_and_mortality(sync):
    abw = [["2024-01-01", "1", "10", "20", "2", "", "", "", "", "", "abw-one", ""]]
    mortality = [["2024-01-01", "1", "3", "", "mortality-one", ""]]
    sync([daily()], abw=abw, mortality=mortality)
    manual = FeedRealization(cycle_id=sync.cycle_id, doc=1, ration_number=1, feed_given=2).save()
    sync([daily(delete="Y")])
    assert raw(sync)[0]["abw"] == 2
    assert raw(sync)[0]["mortality_count"] == 3
    assert raw(sync)[0].get("do_avg") is None
    assert raw(sync)[0].get("feed_given_kg") is None
    assert len(feeds(sync)) == 1 and feeds(sync)[0].id == manual.id


def test_row_date_move_removes_old_contribution_and_moves_owned_feed(sync):
    sync([daily()])
    original_id = feeds(sync)[0].id
    sync([daily("7", date="2024-01-02")])
    assert len(feeds(sync)) == 1
    assert feeds(sync)[0].id == original_id
    assert feeds(sync)[0].doc == 2 and feeds(sync)[0].feed_given == 7
    assert len(raw(sync)) == 1
    assert raw(sync)[0]["date"] == "2024-01-02"


def test_dry_run_reconciliation_does_not_write(sync):
    sync([daily()])
    before = raw(sync)
    sync([daily("0")], dry_run=True)
    sync([daily(delete="Y")], dry_run=True)
    assert raw(sync) == before
    assert feeds(sync)[0].feed_given == 10


def test_duplicate_row_identity_is_rejected_without_partial_changes(sync):
    result = sync([daily(), daily("20", date="2024-01-02")])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 2
    assert CycleData.objects(cycle_id=sync.cycle_id).count() == 0
    assert feeds(sync) == []


@pytest.mark.parametrize("value", ["ten", "NaN", "inf"])
def test_invalid_feed_is_rejected_not_treated_as_blank(sync, value):
    sync([daily()])
    result = sync([daily(value)])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert raw(sync)[0]["feed_given_kg"] == 10
    assert feeds(sync)[0].feed_given == 10


@pytest.mark.parametrize("alias", ["do", "temperature", "feed_given"])
@pytest.mark.parametrize("date", ["2024-01-01", datetime(2024, 1, 1)])
def test_legacy_alias_collision_is_rejected_without_overwriting_observation(sync, alias, date):
    CycleData(cycle_id=sync.cycle_id, result_data=[{"date": date, "doc": 1, alias: 9}]).save()
    result = sync([daily("")])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 1
    assert raw(sync)[0][alias] == 9
    assert raw(sync)[0].get("feed_given_kg") is None


def test_two_daily_rows_cannot_create_overlapping_feed_totals_for_one_doc(sync):
    first, second = daily(row_id="first"), daily(row_id="second", date="2024-01-02")
    first[1] = second[1] = "1"
    result = sync([first, second])
    assert result["summary"]["DAILY_LOG"]["rejected"] == 2
    assert feeds(sync) == []


@pytest.mark.parametrize("tab", ["abw", "mortality"])
def test_sampling_or_mortality_delete_preserves_daily_water_and_feed(sync, tab):
    abw = ["2024-01-01", "1", "10", "20", "2", "", "", "", "", "", "abw-one", ""]
    mortality = ["2024-01-01", "1", "3", "", "mortality-one", ""]
    sync([daily()], abw=[abw], mortality=[mortality])
    if tab == "abw":
        abw[-1] = "Y"
        sync([], abw=[abw])
        assert raw(sync)[0].get("abw") is None
        assert raw(sync)[0]["mortality_count"] == 3
    else:
        mortality[-1] = "Y"
        sync([], mortality=[mortality])
        assert raw(sync)[0].get("mortality_count") is None
        assert raw(sync)[0]["abw"] == 2
    assert raw(sync)[0]["do_avg"] == 6
    assert raw(sync)[0]["feed_given_kg"] == 10
    assert feeds(sync)[0].feed_given == 10


def test_sheet_metadata_distinguishes_measured_and_derived_and_preserves_other_tabs(sync):
    row = daily()
    row[7] = "31"
    abw = [["2024-01-01", "1", "10", "20", "2", "", "", "", "", "", "abw-one", ""]]
    sync([row], abw=abw)
    metadata = raw(sync)[0]["measurement_metadata"]
    assert metadata["do_avg"] == {"is_observation": True, "value": 6, "observed_at": "2024-01-01", "provenance": "derived", "source": "google_sheets"}
    assert metadata["temp_avg"]["provenance"] == "measured"
    assert metadata["abw"]["value"] == 2
    row[13] = ""
    sync([row])
    metadata = raw(sync)[0]["measurement_metadata"]
    assert metadata["abw"]["value"] == 2
    assert metadata["feed_given_kg"]["is_observation"] is False
    assert metadata["feed_given_kg"]["value"] is None
    sync([daily(delete="Y")])
    assert raw(sync)[0]["measurement_metadata"] == {"abw": metadata["abw"]}


@pytest.mark.parametrize("dry_run", [False, True])
def test_legacy_merged_row_deletion_is_visibly_rejected(sync, dry_run):
    original = {"date": "2024-01-01", "doc": 1, "do_avg": 6, "feed_given_kg": 10, "abw": 2, "sheet_row_id": "abw-one"}
    CycleData(cycle_id=sync.cycle_id, result_data=[original]).save()
    abw = [["2024-01-01", "1", "", "", "", "", "", "", "", "", "abw-one", "Y"]]
    result = sync([], abw=abw, dry_run=dry_run)
    assert "Ambiguous legacy row deletion" in result["summary"]["ABW_SAMPLING"]["error"]
    assert raw(sync) == [original]


@pytest.mark.parametrize("action", ["add", "edit_sheet", "edit_manual"])
def test_sheet_managed_day_rejects_manual_mutation_before_any_write(sync, monkeypatch, action):
    sync([daily()])
    sheet_feed = feeds(sync)[0]
    manual = FeedRealization(cycle_id=sync.cycle_id, doc=1, ration_number=1, feed_given=2, feed_ration=2).save()
    ResultData(cycle_id=sync.cycle_id, result_data=[{"doc": 1, "biomass_kg": 100}]).save()
    generator = MagicMock()
    monkeypatch.setattr(FeedRealizationService, "_FeedRealizationService__generate_update_data", generator)
    models = (CycleData, FeedRealization, ResultData)
    before = [list(model.objects(cycle_id=sync.cycle_id).as_pymongo()) for model in models]
    service = FeedRealizationService(sync.cycle_id)
    if action == "add":
        code, body = service.add_feed_data(FeedDataSchema(ration_number=2, feed_given=2, date="01/01/2024"))
    else:
        target = sheet_feed if action == "edit_sheet" else manual
        code, body = service.edit_feed_data(str(target.id), FeedUpdateSchema(feed_given=4))
    assert code == 400 and "Edit the source Sheet" in body.message
    assert [list(model.objects(cycle_id=sync.cycle_id).as_pymongo()) for model in models] == before
    generator.assert_not_called()


def test_sheet_aggregate_does_not_block_manual_feed_on_another_doc(sync, monkeypatch):
    sync([daily()])
    ResultData(cycle_id=sync.cycle_id, result_data=[{"doc": 1, "biomass_kg": 100}, {"doc": 2, "biomass_kg": 100}]).save()
    monkeypatch.setattr(FeedRealizationService, "_FeedRealizationService__generate_update_data", lambda self: None)
    service = FeedRealizationService(sync.cycle_id)
    code, body = service.add_feed_data(FeedDataSchema(ration_number=1, feed_given=2, date="01/02/2024"))
    assert code == 200
    code, _ = service.edit_feed_data(body.payload["ration_id"], FeedUpdateSchema(feed_given=4))
    assert code == 200
    assert FeedRealization.objects(cycle_id=sync.cycle_id, doc=2).get().feed_given == 4
    assert FeedRealization.objects(cycle_id=sync.cycle_id, doc=1).get().feed_ration is None


def test_clearing_sheet_feed_allows_switch_to_manual_entry(sync, monkeypatch):
    sync([daily()])
    sync([daily("")])
    ResultData(cycle_id=sync.cycle_id, result_data=[{"doc": 1, "biomass_kg": 100}]).save()
    monkeypatch.setattr(FeedRealizationService, "_FeedRealizationService__generate_update_data", lambda self: None)
    code, _ = FeedRealizationService(sync.cycle_id).add_feed_data(FeedDataSchema(ration_number=1, feed_given=2, date="01/01/2024"))
    assert code == 200
    assert len(feeds(sync)) == 1
    assert feeds(sync)[0].source == ""
    assert feeds(sync)[0].feed_ration == 2
