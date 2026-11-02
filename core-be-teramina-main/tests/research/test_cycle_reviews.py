from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from ninja.testing import TestClient
from pydantic import ValidationError

from teramina.research.controllers import router
from teramina.research.inputs import fingerprint, map_observations
from teramina.research.models import CycleReview, DatasetSnapshot, ResearchSource
from teramina.research.reviews import build_cycle_review
from teramina.research.schemas import CycleReviewRequest, Mapping, SnapshotRequest
from teramina.research.services import commit_snapshot, create_cycle_review, prepare_snapshot, save_source


@pytest.fixture(autouse=True)
def clean_reviews():
    for model in (CycleReview, DatasetSnapshot, ResearchSource):
        model.drop_collection()
    yield
    for model in (CycleReview, DatasetSnapshot, ResearchSource):
        model.drop_collection()


def tables():
    return [{"name": "Records", "rows": [[{"value": value} for value in row] for row in [
        ["Cycle", "Day", "Weight", "Feed", "Weight status"],
        ["a", 1, 0, 0, "measured"],
        ["a", 3, None, None, "unknown"],
        ["a", 4, 0.6, 2, "estimated"],
        ["b", 1, 10, 100, "measured"],
    ]]}]


def mapping(**kwargs):
    return Mapping(sheet="Records", columns={"cycle_id": "A", "doc": "B", "abw_g": "C", "feed_given_kg": "D"}, **kwargs)


def review(settings=None, **kwargs):
    settings = settings or mapping(feed_basis="daily")
    records = map_observations(tables(), settings)["records"]
    return build_cycle_review(records, settings.model_dump(), CycleReviewRequest(snapshot_id="test", cycle_id="a", **kwargs))


def freeze(settings=None, data=None):
    source = save_source("owner", "records.xlsx", "excel", "excel:records.xlsx", data or tables())
    return commit_snapshot("owner", SnapshotRequest(source_id=source.id, name="Records", mapping=settings or mapping()))


def test_elapsed_days_zero_and_missing_values_keep_their_meaning():
    result = review()
    assert result["coverage"]["missing_days"] == 1
    assert result["coverage"]["recorded_days"] == 3
    assert result["weight"]["change_g"] == pytest.approx(0.6)
    assert result["weight"]["average_daily_change_g"] == pytest.approx(0.2)
    assert result["weight"]["elapsed_days"] == 3
    assert result["weight"]["missing_rows"] == 1
    assert result["weight"]["first"]["value"] == 0
    assert result["weight"]["intervals"][0]["source_cells"] == ["'Records'!C2", "'Records'!C4"]
    assert result["feed"]["total_kg"] == 2
    assert not result["feed"]["complete_daily_coverage"]
    assert result["feed"]["source_cells"] == ["'Records'!D2", "'Records'!D4"]
    assert [row["record_id"] for row in result["observations"]] == ["a:1", "a:3", "a:4"]


@pytest.mark.parametrize("basis", ["unknown", "cumulative"])
def test_feed_entries_require_daily_semantics_for_summing(basis):
    result = review(mapping(feed_basis=basis))
    assert result["feed"]["total_kg"] is None
    assert not result["feed"]["complete_daily_coverage"]
    assert any("not summed" in text for text in result["limitations"])


def test_zero_total_is_distinct_from_no_feed_values():
    result = review(start_day=1, end_day=1)
    assert result["feed"]["total_kg"] == 0
    assert result["feed"]["complete_daily_coverage"]
    missing = review(start_day=3, end_day=3)
    assert missing["feed"]["total_kg"] is None
    assert missing["weight"]["change_g"] is None


def test_unknown_provenance_does_not_block_descriptive_review():
    result = review()
    assert result["weight"]["statuses"]["unknown"] == 2
    assert result["weight"]["used_count"] == 2
    assert result["observations"][0]["abw_g"]["status"] == "unknown"
    assert any("histories are unknown" in text for text in result["limitations"])


def test_mixed_measurement_status_is_preserved_and_filterable():
    settings = mapping(feed_basis="daily", status_columns={"abw_g": "E"}, measurement_statuses={"feed_given_kg": "measured"})
    result = review(settings, measured_only=True)
    assert result["weight"]["recorded_count"] == 2
    assert result["weight"]["used_count"] == 1
    assert result["weight"]["change_g"] is None
    assert result["weight"]["statuses"]["estimated"] == 1
    assert result["observations"][-1]["abw_g"]["status_source"] == "'Records'!E4"
    assert not result["observations"][-1]["abw_g"]["included"]
    assert result["feed"]["total_kg"] == 2


def test_formula_result_cannot_be_labelled_measured():
    data = tables()
    data[0]["rows"][3][2]["formula"] = "=0.3*2"
    settings = mapping(measurement_statuses={"abw_g": "measured"}, acknowledge_cached_formulas=True)
    preview = map_observations(data, settings)
    assert not preview["blocked"]
    record = preview["records"][2]
    assert record["cells"]["abw_g"]["measurement_status"] == "calculated"
    result = build_cycle_review(preview["records"], settings.model_dump(), CycleReviewRequest(snapshot_id="test", cycle_id="a", measured_only=True))
    assert result["weight"]["used_count"] == 1


@pytest.mark.parametrize("status_cell", [{"value": "probably measured"}, {"value": "measured", "formula": "=E1"}, {"value": None, "error": True}])
def test_invalid_status_cells_block_import_at_their_source(status_cell):
    data = tables()
    data[0]["rows"][1][4] = status_cell
    preview = map_observations(data, mapping(status_columns={"abw_g": "E"}))
    assert preview["blocked"]
    assert preview["errors"][0]["cell"] == "'Records'!E2"


@pytest.mark.parametrize("kwargs", [
    {"status_columns": {"abw_g": "C"}},
    {"measurement_statuses": {"biomass_kg": "measured"}},
    {"measurement_statuses": {"abw_g": "probably"}},
    {"status_columns": {"abw_g": "not-a-column"}},
])
def test_invalid_status_mapping_is_rejected(kwargs):
    with pytest.raises(ValidationError):
        mapping(**kwargs)


def test_status_source_must_exist_in_the_sheet():
    with pytest.raises(ValueError, match="missing from the header"):
        map_observations(tables(), mapping(status_columns={"abw_g": "F"}))


def test_selected_range_controls_all_calculations_and_coverage():
    result = review(start_day=2, end_day=4)
    assert result["period"] == {"start_day": 2, "end_day": 4}
    assert result["coverage"]["recorded_days"] == 2
    assert result["coverage"]["missing_days"] == 1
    assert result["weight"]["used_count"] == 1
    assert result["weight"]["change_g"] is None
    assert result["feed"]["source_cells"] == ["'Records'!D4"]


def test_measured_only_change_uses_elapsed_days_between_included_samples():
    data = tables()
    data[0]["rows"][2][2]["value"] = 100
    data[0]["rows"][3][4]["value"] = "measured"
    settings = mapping(status_columns={"abw_g": "E"})
    records = map_observations(data, settings)["records"]
    result = build_cycle_review(records, settings.model_dump(), CycleReviewRequest(snapshot_id="test", cycle_id="a", measured_only=True))
    assert result["weight"]["recorded_count"] == 3
    assert result["weight"]["used_count"] == 2
    assert result["weight"]["average_daily_change_g"] == pytest.approx(0.2)
    assert not result["observations"][1]["abw_g"]["included"]


def test_unmapped_metrics_are_distinguished_from_missing_observations():
    settings = Mapping(sheet="Records", columns={"cycle_id": "A", "doc": "B", "abw_g": "C"})
    result = review(settings)
    assert not result["feed"]["mapped"]
    assert any("Feed was not mapped" in text for text in result["limitations"])


def test_missing_cycle_empty_range_and_reversed_range_are_explicit():
    with pytest.raises(ValueError, match="Cycle is not present"):
        build_cycle_review([], {}, CycleReviewRequest(snapshot_id="test", cycle_id="missing"))
    with pytest.raises(ValueError, match="No records"):
        review(start_day=5)
    with pytest.raises(ValidationError, match="Start day"):
        CycleReviewRequest(snapshot_id="test", cycle_id="a", start_day=4, end_day=1)


def test_saved_review_is_idempotent_and_preserves_corrected_input_history():
    original = freeze(mapping(feed_basis="daily"))
    request = CycleReviewRequest(snapshot_id=original.id, cycle_id="a")
    first = create_cycle_review("owner", request)
    assert create_cycle_review("owner", request).id == first.id
    before = deepcopy(first.result)
    corrected = tables()
    corrected[0]["rows"][3][2]["value"] = 0.9
    updated = freeze(mapping(feed_basis="daily"), corrected)
    second = create_cycle_review("owner", request.model_copy(update={"snapshot_id": updated.id}))
    assert second.id != first.id
    assert second.result["weight"]["change_g"] == pytest.approx(0.9)
    assert first.reload().result == before
    assert first.provenance["snapshot_hash"] == original.content_hash
    assert "reviews.py" in first.provenance["source_hashes"]


def test_status_correction_creates_new_dataset_and_review():
    original = freeze()
    updated = freeze(mapping(measurement_statuses={"abw_g": "measured"}))
    assert original.id != updated.id
    first = create_cycle_review("owner", CycleReviewRequest(snapshot_id=original.id, cycle_id="a", measured_only=True))
    second = create_cycle_review("owner", CycleReviewRequest(snapshot_id=updated.id, cycle_id="a", measured_only=True))
    assert first.result["weight"]["used_count"] == 0
    assert second.result["weight"]["used_count"] == 2


def test_status_corrections_are_counted_in_the_import_preview():
    original = freeze()
    request = SnapshotRequest(source_id=original.source_id, name="Records", mapping=mapping(measurement_statuses={"abw_g": "measured"}))
    _, preview = prepare_snapshot("owner", request)
    assert preview["changes"] == {"added": 0, "changed": 3, "deleted": 0}


def test_legacy_snapshot_defaults_to_unknown_without_rewriting_it():
    snapshot = freeze()
    source = ResearchSource.objects.get(id=snapshot.source_id)
    for row in snapshot.records:
        for cell in row["cells"].values():
            cell.pop("measurement_status", None)
    for field in ("measurement_statuses", "status_columns", "feed_basis"):
        snapshot.mapping.pop(field, None)
    snapshot.content_hash = fingerprint({"source": source.content_hash, "mapping": snapshot.mapping, "records": snapshot.records})
    snapshot.save()
    before = deepcopy(snapshot.records)
    result = create_cycle_review("owner", CycleReviewRequest(snapshot_id=snapshot.id, cycle_id="a"))
    assert result.result["weight"]["statuses"]["unknown"] == 2
    assert result.result["feed"]["total_kg"] is None
    assert snapshot.reload().records == before


def test_changed_snapshot_source_and_code_are_not_mislabelled():
    snapshot = freeze()
    request = CycleReviewRequest(snapshot_id=snapshot.id, cycle_id="a")
    with patch("teramina.research.services.code_hashes", return_value={}):
        with pytest.raises(ValueError, match="code changed"):
            create_cycle_review("owner", request)
    source = ResearchSource.objects.get(id=snapshot.source_id)
    source.tables[0]["rows"][1][2]["value"] = 5
    source.save()
    with pytest.raises(ValueError, match="source changed"):
        create_cycle_review("owner", request)


def test_review_api_persists_reopens_and_scopes_private_results():
    snapshot = freeze(mapping(feed_basis="daily"))
    client = TestClient(router)
    headers = {"Authorization": "Bearer test"}
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="owner")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="owner"):
        response = client.post("/reviews", json={"snapshot_id": snapshot.id, "cycle_id": "a"}, headers=headers)
        assert response.status_code == 200
        saved = response.json()["payload"]
        assert client.get(f"/reviews/{saved['id']}", headers=headers).json()["payload"] == saved
        workspace = client.get("/workspace", headers=headers).json()["payload"]
        assert workspace["reviews"][0]["id"] == saved["id"]
        assert workspace["snapshots"][0]["cycle_ids"] == ["a", "b"]
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="other")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="other"):
        assert client.get(f"/reviews/{saved['id']}", headers=headers).status_code == 400
        assert client.post("/reviews", json={"snapshot_id": snapshot.id, "cycle_id": "a"}, headers=headers).status_code == 400
        assert client.get("/workspace", headers=headers).json()["payload"]["reviews"] == []
