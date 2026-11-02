from copy import deepcopy
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from ninja.testing import TestClient
from pydantic import ValidationError

from teramina.research.comparisons import compare_cycle_reviews, comparison_period
from teramina.research.controllers import router
from teramina.research.inputs import map_observations
from teramina.research.models import CycleComparison, CycleReview, DatasetSnapshot, ResearchSource
from teramina.research.reviews import build_cycle_review
from teramina.research.schemas import CycleComparisonRequest, CycleReviewRequest, Mapping, SnapshotRequest
from teramina.research.services import commit_snapshot, create_cycle_comparison, create_cycle_review, save_source


@pytest.fixture(autouse=True)
def clean_comparisons():
    for model in (CycleComparison, CycleReview, DatasetSnapshot, ResearchSource):
        model.drop_collection()
    yield
    for model in (CycleComparison, CycleReview, DatasetSnapshot, ResearchSource):
        model.drop_collection()


def tables(rows=None):
    rows = rows if rows is not None else [
        ["a", 1, 0, 0, "measured", "measured"],
        ["a", 2, 100, 2, "estimated", "measured"],
        ["a", 4, 6, 4, "measured", "measured"],
        ["b", 1, 10, 0, "measured", "measured"],
        ["b", 3, 200, 3, "estimated", "measured"],
        ["b", 4, 19, 5, "measured", "measured"],
    ]
    return [{"name": "Records", "rows": [[{"value": value} for value in row] for row in
            [["Cycle", "Day", "Weight", "Feed", "Weight status", "Feed status"], *rows]]}]


def mapping(**kwargs):
    return Mapping(sheet="Records", columns={"cycle_id": "A", "doc": "B", "abw_g": "C", "feed_given_kg": "D"},
                   status_columns={"abw_g": "E", "feed_given_kg": "F"}, **kwargs)


def request(**kwargs):
    return CycleComparisonRequest(**{"left_snapshot_id": "version", "right_snapshot_id": "version",
                                    "left_cycle_id": "a", "right_cycle_id": "b", **kwargs})


def side_reviews(data=None, settings=None, **kwargs):
    settings = settings or mapping(feed_basis="daily")
    preview = map_observations(data or tables(), settings)
    assert not preview["blocked"], preview["errors"]
    selected = request(**kwargs)
    period = comparison_period(preview["records"], preview["records"], selected)
    return [build_cycle_review(preview["records"], settings.model_dump(), CycleReviewRequest(
        snapshot_id="version", cycle_id=cycle, measured_only=selected.measured_only, **period)) for cycle in ("a", "b")]


def freeze(data=None, settings=None, owner="owner"):
    source = save_source(owner, "records.xlsx", "excel", "excel:records.xlsx", data or tables())
    return commit_snapshot(owner, SnapshotRequest(source_id=source.id, name="Records", mapping=settings or mapping()))


def test_only_shared_included_days_supply_changes_and_original_source_cells():
    result = compare_cycle_reviews(*side_reviews())
    assert result["period"] == {"start_day": 1, "end_day": 4}
    assert [row["doc"] for row in result["paired_weights"]] == [1, 4]
    assert result["weight"] == {"matched_days": 2, "first_day": 1, "last_day": 4, "elapsed_days": 3,
        "left_change_g": 6, "right_change_g": 9, "difference_in_change_g": 3,
        "left_average_daily_change_g": 2, "right_average_daily_change_g": 3,
        "difference_in_average_daily_change_g": 1, "last_difference_g": 13,
        "left_unmatched_days": 1, "right_unmatched_days": 1}
    first, last = result["paired_weights"]
    assert first["left"]["value"] == 0
    assert first["left"]["source"] == "'Records'!C2"
    assert first["right"]["source"] == "'Records'!C5"
    assert last["right"]["day_source"] == "'Records'!B7"
    assert last["right"]["record_id"] == "b:4"
    assert any("not biological performance or causal effects" in text for text in result["limitations"])


def test_common_endpoints_can_be_inside_requested_window_without_using_other_endpoints():
    data = tables([["a", d, w, None, "unknown", "unknown"] for d, w in [(1, 0), (2, 2), (3, None), (4, 6), (5, 8)]] +
                  [["b", d, w, None, "unknown", "unknown"] for d, w in [(1, None), (2, 12), (3, 14), (4, 19), (5, None)]])
    left, right = side_reviews(data)
    assert left["weight"]["change_g"] == 8
    result = compare_cycle_reviews(left, right)
    assert result["weight"]["left_change_g"] == 4
    assert result["weight"]["right_change_g"] == 7
    assert result["weight"]["elapsed_days"] == 2
    assert result["weight"]["difference_in_change_g"] == 3
    assert result["weight"]["left_unmatched_days"] == 2
    assert result["weight"]["right_unmatched_days"] == 1
    assert any("do not cover the full requested period" in text for text in result["limitations"])
    assert all(point[side]["status"] == "unknown" for point in result["paired_weights"] for side in ("left", "right"))


@pytest.mark.parametrize("right_days,matched,last_difference", [([2, 4], 0, None), ([1, 4], 1, 10)])
def test_overlapping_ranges_with_fewer_than_two_shared_observations_withhold_change(right_days, matched, last_difference):
    data = tables([["a", d, 0, None, "unknown", "unknown"] for d in (1, 3)] +
                  [["b", d, 10, None, "unknown", "unknown"] for d in right_days])
    result = compare_cycle_reviews(*side_reviews(data))
    assert result["weight"]["matched_days"] == matched
    assert result["weight"]["difference_in_change_g"] is None
    assert result["weight"]["difference_in_average_daily_change_g"] is None
    assert result["weight"]["last_difference_g"] == last_difference
    assert any("Fewer than two common" in text for text in result["limitations"])


def test_single_day_comparison_reports_recorded_difference_without_a_growth_rate():
    result = compare_cycle_reviews(*side_reviews(start_day=1, end_day=1))
    assert result["weight"]["last_difference_g"] == 10
    assert result["weight"]["elapsed_days"] is None
    assert result["weight"]["left_change_g"] is None
    assert result["feed"]["comparable"]
    assert result["feed"]["difference_kg"] == 0


def test_measured_filter_pairs_labels_without_treating_them_as_independently_verified():
    result = compare_cycle_reviews(*side_reviews(measured_only=True))
    assert [point["doc"] for point in result["paired_weights"]] == [1, 4]
    assert result["weight"]["difference_in_change_g"] == 3
    assert result["weight"]["left_unmatched_days"] == 0
    assert any("not independently verified" in text for text in result["limitations"])


def test_unknown_histories_and_cached_formulas_do_not_supply_measured_only_endpoints():
    data = tables()
    for row in data[0]["rows"][1:]:
        row[4]["value"] = "unknown"
    result = compare_cycle_reviews(*side_reviews(data, measured_only=True))
    assert result["weight"]["matched_days"] == 0
    assert result["weight"]["difference_in_change_g"] is None
    data = tables()
    data[0]["rows"][-1][2]["formula"] = "=10+9"
    result = compare_cycle_reviews(*side_reviews(data, mapping(feed_basis="daily", acknowledge_cached_formulas=True), measured_only=True))
    assert result["weight"]["matched_days"] == 1
    assert result["weight"]["difference_in_change_g"] is None


@pytest.mark.parametrize("change", ["period", "measured_only"])
def test_different_review_windows_or_filters_cannot_be_compared(change):
    left, right = side_reviews()
    right[change] = {"start_day": 2, "end_day": 4} if change == "period" else True
    with pytest.raises(ValueError, match="same range and measurement filter"):
        compare_cycle_reviews(left, right)


@pytest.mark.parametrize("kwargs", [{"start_day": 0}, {"start_day": 4, "end_day": 1}, {"right_cycle_id": "a"}])
def test_invalid_days_and_exact_self_comparisons_are_rejected(kwargs):
    with pytest.raises(ValidationError):
        request(**kwargs)


@pytest.mark.parametrize("kwargs", [{"start_day": 1}, {"end_day": 7}, {"start_day": 5, "end_day": 6}])
def test_requested_window_must_fit_actual_shared_culture_day_bounds(kwargs):
    left = [{"cycle_id": "a", "doc": day} for day in (1, 4)]
    right = [{"cycle_id": "b", "doc": day} for day in (2, 6)]
    with pytest.raises(ValueError, match="within the shared culture days 2–4"):
        comparison_period(left, right, request(**kwargs))


def test_no_overlap_and_unknown_cycles_do_not_shift_day_origins_to_create_a_match():
    left = [{"cycle_id": "a", "doc": day} for day in (1, 4)]
    right = [{"cycle_id": "b", "doc": day} for day in (10, 14)]
    with pytest.raises(ValueError, match="no overlapping culture-day"):
        comparison_period(left, right, request())
    with pytest.raises(ValueError, match="Cycle is not present"):
        comparison_period(left, right, request(left_cycle_id="absent"))
    assert comparison_period(left, [{"cycle_id": "b", "doc": day} for day in (2, 6)], request()) == {"start_day": 2, "end_day": 4}


@pytest.mark.parametrize("basis", ["unknown", "cumulative"])
def test_unknown_or_cumulative_feed_is_never_compared_even_with_full_rows(basis):
    left, right = side_reviews(start_day=1, end_day=1)
    right = side_reviews(settings=mapping(feed_basis=basis), start_day=1, end_day=1)[1]
    result = compare_cycle_reviews(left, right)
    assert not result["feed"]["comparable"]
    assert result["feed"]["difference_kg"] is None


def test_partial_daily_feed_sums_and_filtered_feed_cannot_be_compared():
    left, right = side_reviews()
    assert left["feed"]["total_kg"] == 6
    assert right["feed"]["total_kg"] == 8
    assert compare_cycle_reviews(left, right)["feed"]["difference_kg"] is None
    data = tables([["a", 1, 0, 0, "measured", "measured"], ["b", 1, 10, 0, "measured", "unknown"]])
    result = compare_cycle_reviews(*side_reviews(data, measured_only=True))
    assert not result["feed"]["comparable"]
    assert result["feed"]["difference_kg"] is None


def test_missing_feed_and_recorded_zero_are_distinct():
    data = tables([["a", 1, 0, 0, "measured", "measured"], ["b", 1, 10, None, "measured", "measured"]])
    left, right = side_reviews(data)
    assert left["feed"]["total_kg"] == 0
    assert right["feed"]["total_kg"] is None
    assert compare_cycle_reviews(left, right)["feed"]["difference_kg"] is None


def test_complete_daily_feed_including_zero_has_signed_right_minus_left_difference():
    data = tables([[cycle, day, day, feed, "measured", "measured"]
                   for cycle, feeds in (("a", [0, 0, 0]), ("b", [0, 2, 3])) for day, feed in enumerate(feeds, 1)])
    left, right = side_reviews(data)
    assert compare_cycle_reviews(left, right)["feed"]["difference_kg"] == 5
    assert compare_cycle_reviews(right, left)["feed"]["difference_kg"] == -5


def test_same_cycle_across_versions_is_allowed_and_saved_comparison_history_is_preserved():
    original = freeze()
    corrected = tables()
    corrected[0]["rows"][3][2]["value"] = 9
    updated = freeze(corrected)
    selected = request(left_snapshot_id=original.id, right_snapshot_id=updated.id, right_cycle_id="a")
    first = create_cycle_comparison("owner", selected)
    assert create_cycle_comparison("owner", selected).id == first.id
    assert first.result["weight"]["difference_in_change_g"] == 3
    before = deepcopy(first.result)
    corrected[0]["rows"][3][2]["value"] = 10
    latest = freeze(corrected)
    second = create_cycle_comparison("owner", selected.model_copy(update={"right_snapshot_id": latest.id}))
    assert second.id != first.id
    assert second.result["weight"]["difference_in_change_g"] == 4
    assert first.reload().result == before
    assert first.provenance["left_review_hash"] == CycleReview.objects.get(id=first.left_review_id).content_hash
    assert "comparisons.py" in first.provenance["source_hashes"]


@pytest.mark.parametrize("changed", ["source", "snapshot", "loaded_code", "cached_review"])
def test_changed_inputs_code_or_cached_review_cannot_supply_a_new_comparison(changed):
    snapshot = freeze()
    selected = request(left_snapshot_id=snapshot.id, right_snapshot_id=snapshot.id)
    if changed == "source":
        source = ResearchSource.objects.get(id=snapshot.source_id)
        source.tables[0]["rows"][1][2]["value"] = 99
        source.save()
    elif changed == "snapshot":
        snapshot.records[0]["abw_g"] = 99
        snapshot.save()
    elif changed == "cached_review":
        review = create_cycle_review("owner", CycleReviewRequest(snapshot_id=snapshot.id, cycle_id="a", start_day=1, end_day=4))
        review.result["observations"][0]["abw_g"]["value"] = 99
        review.save()
    with patch("teramina.research.services.code_hashes", return_value={}) if changed == "loaded_code" else nullcontext():
        with pytest.raises(ValueError, match="changed"):
            create_cycle_comparison("owner", selected)
    assert CycleComparison.objects.count() == 0


def test_comparison_api_reopens_full_evidence_and_keeps_private_results_scoped():
    snapshot = freeze()
    foreign = freeze(owner="other")
    selected = request(left_snapshot_id=snapshot.id, right_snapshot_id=snapshot.id)
    client = TestClient(router)
    headers = {"Authorization": "Bearer test"}
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="owner")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="owner"):
        response = client.post("/comparisons", json=selected.model_dump(), headers=headers)
        assert response.status_code == 200
        saved = response.json()["payload"]
        assert saved["result"]["weight"]["difference_in_change_g"] == 3
        assert saved["left_review"]["provenance"]["snapshot_hash"] == snapshot.content_hash
        assert saved["right_review"]["result"]["observations"][-1]["abw_g"]["source"] == "'Records'!C7"
        assert client.get(f"/comparisons/{saved['id']}", headers=headers).json()["payload"] == saved
        assert client.post("/comparisons", json=selected.model_dump(), headers=headers).json()["payload"]["id"] == saved["id"]
        assert client.get("/workspace", headers=headers).json()["payload"]["comparisons"][0]["id"] == saved["id"]
        assert client.post("/comparisons", json={**selected.model_dump(), "right_cycle_id": "a"}, headers=headers).status_code == 422
        assert client.post("/comparisons", json={**selected.model_dump(), "right_snapshot_id": foreign.id}, headers=headers).status_code == 400
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="other")), \
         patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="other"):
        assert client.get(f"/comparisons/{saved['id']}", headers=headers).status_code == 400
        assert client.post("/comparisons", json=selected.model_dump(), headers=headers).status_code == 400
        assert client.post("/comparisons", json={**selected.model_dump(), "left_snapshot_id": foreign.id}, headers=headers).status_code == 400
        assert client.get("/workspace", headers=headers).json()["payload"]["comparisons"] == []
