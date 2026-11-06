from datetime import datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from ninja.testing import TestClient
from openpyxl import Workbook
from pydantic import ValidationError
from teramina.research.controllers import router
from teramina.research.experiments import build_examples, predict, run_experiment
from teramina.research.inputs import map_observations, read_excel, read_google_sheet
from teramina.research.models import DatasetSnapshot, ExperimentRun, ResearchReference, ResearchSource
from teramina.research.schemas import ExperimentRequest, ForecastPolicy, Mapping, SnapshotRequest
from teramina.research.services import commit_snapshot, create_run, execute_run, owned, prepare_snapshot, retry_run, save_source


@pytest.fixture(autouse=True)
def clean_research():
    for model in (DatasetSnapshot, ExperimentRun, ResearchReference, ResearchSource):
        model.drop_collection()
    yield
    for model in (DatasetSnapshot, ExperimentRun, ResearchReference, ResearchSource):
        model.drop_collection()


def table(length=120):
    return [{"name": "Observations", "rows": [[{"value": v} for v in ["Cycle", "Day", "Weight", "Feed"]]]
             + [[{"value": "cycle-a"}, {"value": day}, {"value": 1 + day * 0.2}, {"value": 0}]
                for day in range(1, length + 1)]}]


def mapping(**kwargs):
    return Mapping(sheet="Observations", columns={"cycle_id": "A", "doc": "B", "abw_g": "C", "feed_given_kg": "D"}, **kwargs)


def snapshot(user="owner", name="Trial", tables=None):
    source = save_source(user, "trial.xlsx", "excel", "excel:trial.xlsx", tables or table())
    return commit_snapshot(user, SnapshotRequest(source_id=source.id, name=name, mapping=mapping()))


def workbook(rows):
    book = Workbook()
    book.active.title = "Observations"
    for row in rows:
        book.active.append(row)
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def test_excel_preserves_zero_blank_and_cell_reference():
    tables = read_excel(workbook([["Cycle", "Day", "Weight", "Feed"], ["a", 1, 0, None]]), "test.xlsx")
    result = map_observations(tables, mapping())
    assert not result["errors"]
    assert result["records"][0]["abw_g"] == 0
    assert result["records"][0]["feed_given_kg"] is None
    assert result["records"][0]["cells"]["abw_g"]["cell"] == "'Observations'!C2"


def test_formula_without_cache_blocks_import():
    tables = read_excel(workbook([["Cycle", "Day", "Weight", "Feed"], ["a", 1, "=1+1", 0]]), "test.xlsx")
    result = map_observations(tables, mapping(acknowledge_cached_formulas=True))
    assert result["blocked"]
    assert "cached result" in result["errors"][0]["reason"]


def test_cached_formula_requires_acknowledgement():
    tables = table(1)
    tables[0]["rows"][1][2]["formula"] = "=1+0.2"
    assert map_observations(tables, mapping())["blocked"]
    result = map_observations(tables, mapping(acknowledge_cached_formulas=True))
    assert not result["blocked"]
    assert result["warnings"]
    assert result["records"][0]["cells"]["abw_g"]["provenance"] == "derived"


@pytest.mark.parametrize("value", [True, "1,234.56", "one", -1, float("inf"), "NaN"])
def test_invalid_measurements_block_import(value):
    tables = table(1)
    tables[0]["rows"][1][2]["value"] = value
    assert map_observations(tables, mapping())["blocked"]


def test_explicit_decimal_and_unit_conversion():
    tables = table(1)
    tables[0]["rows"][1][2]["value"] = "0,002"
    result = map_observations(tables, mapping(decimal_separator=",", scales={"abw_g": 1000}))
    assert result["records"][0]["abw_g"] == 2


def test_duplicate_cycle_day_is_rejected():
    tables = table(2)
    tables[0]["rows"][2][1]["value"] = 1
    assert map_observations(tables, mapping())["blocked"]


def test_reordering_preserves_record_identity():
    tables = table(5)
    before = map_observations(tables, mapping())["records"]
    tables[0]["rows"][1:] = reversed(tables[0]["rows"][1:])
    after = map_observations(tables, mapping())["records"]
    assert {r["record_id"] for r in before} == {r["record_id"] for r in after}


def test_google_reads_formula_and_value_together():
    service = MagicMock()
    service.spreadsheets().get().execute.return_value = {"sheets": [{"properties": {"title": "Observations"}, "data": [{
        "rowData": [{"values": [{"userEnteredValue": {"formulaValue": "=1+1"}, "effectiveValue": {"numberValue": 2}}]}]
    }]}]}
    result = read_google_sheet("sheet-id", "Observations", service)
    assert result[0]["rows"][0][0] == {"value": 2, "formula": "=1+1", "error": False}
    assert service.spreadsheets().get.call_args.kwargs["ranges"] == ["'Observations'!A1:AF5001"]


def test_idempotent_snapshot_and_immutable_history():
    first = snapshot()
    assert snapshot().id == first.id
    original_hash = first.content_hash
    tables = table()
    tables[0]["rows"][1][2]["value"] = 4
    source = save_source("owner", "trial.xlsx", "excel", "excel:trial.xlsx", tables)
    request = SnapshotRequest(source_id=source.id, name="Trial", mapping=mapping())
    _, preview = prepare_snapshot("owner", request)
    assert preview["changes"] == {"added": 0, "changed": 1, "deleted": 0}
    assert commit_snapshot("owner", request).id != first.id
    assert first.reload().content_hash == original_hash
    assert first.records[0]["abw_g"] == 1.2


def test_deletions_are_previewed():
    snapshot()
    source = save_source("owner", "trial.xlsx", "excel", "excel:trial.xlsx", table(119))
    _, preview = prepare_snapshot("owner", SnapshotRequest(source_id=source.id, name="Trial", mapping=mapping()))
    assert preview["changes"]["deleted"] == 1


def test_foreign_data_denied():
    data = snapshot()
    with pytest.raises(ValueError, match="not found"):
        owned(DatasetSnapshot, "other", data.id)
    with pytest.raises(ValueError, match="not found"):
        commit_snapshot("other", SnapshotRequest(source_id=data.source_id, name="x", mapping=mapping()))


def test_purged_splits_and_trailing_predictions():
    parts = build_examples(snapshot().records, "abw_g", 7)
    for examples in parts.values():
        assert all(max(day for day, _ in e["history"]) == e["cutoff"] for e in examples)
    assert max(e["target_day"] for e in parts["development"]) <= min(e["cutoff"] for e in parts["selection"])
    assert max(e["target_day"] for e in parts["selection"]) <= min(e["cutoff"] for e in parts["test"])
    assert predict([(1, 1.0), (2, 1.2)], 7, ForecastPolicy(), "abw_g") == pytest.approx(2.6)


def test_policy_search_replays_and_improves_synthetic_linear_series():
    data = snapshot()
    request = ExperimentRequest(snapshot_id=data.id, generations=3)
    result = run_experiment(data.records, request)
    assert result["selected_test"] == run_experiment(data.records, request)["selected_test"]
    assert result["selected_test"]["mae"] < 1e-10
    assert result["baseline_test"]["mae"] == pytest.approx(1.4)
    assert result["meets_gain_threshold"]
    assert result["promotion"] == "research_comparison_only"


def test_interpolated_series_gain_is_labelled_as_recorded_agreement():
    dataset = snapshot()
    data = dataset.records
    for row in data:
        row["cells"]["abw_g"]["measurement_status"] = "interpolated"
    result = run_experiment(data, ExperimentRequest(snapshot_id="fixture"))
    assert result["meets_gain_threshold"]  # Agreement with an interpolated line is easy.
    assert result["evaluation_evidence"]["mode"] == "recorded_series"
    assert result["evaluation_evidence"]["biological_validation"] is False
    assert "recorded series" in result["evaluation_evidence"]["warning"]
    assert result["evaluation_evidence"]["target_status_counts"]["test"] == {"interpolated": result["selected_test"]["count"]}
    assert all(row["measurement_status"] == "interpolated" for row in result["selected_test"]["predictions"])


def test_measured_only_excludes_interpolation_from_history_and_targets():
    dataset = snapshot()
    data = dataset.records
    for row in data:
        row["cells"]["abw_g"]["measurement_status"] = "measured" if row["doc"] % 2 == 0 else "interpolated"
    parts = build_examples(data, "abw_g", 2, measured_only=True)
    for examples in parts.values():
        assert examples
        for example in examples:
            assert example["measurement_status"] == "measured" and example["target_day"] % 2 == 0
            assert all(day % 2 == 0 for day, _ in example["history"])
            assert set(example["history_statuses"]) == {"measured"}
    result = run_experiment(data, ExperimentRequest(snapshot_id="fixture", horizon=2, measured_only=True))
    assert result["evaluation_evidence"]["mode"] == "measured_only"
    assert result["evaluation_evidence"]["biological_validation"] is False


@pytest.mark.parametrize("status,formula", [("unknown", None), ("estimated", None), ("interpolated", None),
                                          ("calculated", None), ("measured", "=1+1")])
def test_unmeasured_targets_cannot_enter_measured_only_forecasts(status, formula):
    dataset = snapshot()
    data = dataset.records
    for row in data:
        row["cells"]["abw_g"].update(measurement_status=status, formula=formula)
    with pytest.raises(ValueError, match="measured"):
        run_experiment(data, ExperimentRequest(snapshot_id="fixture", measured_only=True))


def test_sparse_data_fails_explicitly():
    with pytest.raises(ValueError, match="Insufficient"):
        run_experiment(snapshot(tables=table(8)).records, ExperimentRequest(snapshot_id="x"))


def test_run_provenance_and_duplicate_delivery():
    data = snapshot()
    run = create_run("owner", ExperimentRequest(snapshot_id=data.id))
    execute_run(run.id)
    execute_run(run.id)
    run.reload()
    assert run.status == "completed"
    assert run.attempts == 1
    assert run.provenance["snapshot_hash"] == data.content_hash
    assert run.progress[-1]["kind"] == "finished"
    again = create_run("owner", ExperimentRequest(snapshot_id=data.id))
    execute_run(again.id)
    assert not again.reload().result["fresh_holdout"]


def test_measured_filter_survives_execution_and_does_not_reset_exposed_holdouts():
    tables = table()
    tables[0]["rows"][0].append({"value": "Status"})
    for day, row in enumerate(tables[0]["rows"][1:], start=1):
        row.append({"value": "measured" if day % 2 == 0 else "interpolated"})
    source = save_source("owner", "mixed.xlsx", "excel", "excel:mixed.xlsx", tables)
    data = commit_snapshot("owner", SnapshotRequest(source_id=source.id, name="Mixed",
        mapping=mapping(status_columns={"abw_g": "E"})))
    first = create_run("owner", ExperimentRequest(snapshot_id=data.id, horizon=2))
    execute_run(first.id)
    assert first.reload().status == "completed"
    filtered = create_run("owner", ExperimentRequest(snapshot_id=data.id, horizon=2, measured_only=True))
    execute_run(filtered.id)
    assert filtered.reload().status == "completed"
    assert filtered.request["measured_only"] is True
    assert not filtered.result["fresh_holdout"]
    assert filtered.result["evaluation_evidence"]["mode"] == "measured_only"
    assert all(row["measurement_status"] == "measured" and row["target_day"] % 2 == 0
               for row in filtered.result["selected_test"]["predictions"])


def test_cancelled_run_does_not_execute():
    run = create_run("owner", ExperimentRequest(snapshot_id=snapshot().id))
    ExperimentRun.objects(id=run.id).update_one(set__status="cancelled")
    execute_run(run.id)
    assert run.reload().status == "cancelled"
    assert not run.result


def test_renaming_or_extending_dataset_does_not_reset_exposed_holdout():
    first = create_run("owner", ExperimentRequest(snapshot_id=snapshot().id))
    execute_run(first.id)
    copied = snapshot(name="Renamed", tables=table(125))
    again = create_run("owner", ExperimentRequest(snapshot_id=copied.id))
    execute_run(again.id)
    assert again.reload().status == "completed"
    assert not again.result["fresh_holdout"]


def test_environment_drift_blocks_mislabelled_execution():
    from teramina.research.services import engine_provenance
    run = create_run("owner", ExperimentRequest(snapshot_id=snapshot().id))
    environment = {**engine_provenance(), "python": "different-version"}
    with patch("teramina.research.services.engine_provenance", return_value=environment):
        execute_run(run.id)
    assert run.reload().status == "failed"
    assert "environment changed" in run.error


def test_retry_recovers_expired_lease_only():
    run = create_run("owner", ExperimentRequest(snapshot_id=snapshot().id))
    run.status, run.lease = "running", "old"
    run.lease_expires_at = datetime.utcnow() + timedelta(minutes=2)
    run.save()
    with pytest.raises(ValueError):
        retry_run("owner", run.id)
    run.lease_expires_at = datetime.utcnow() - timedelta(seconds=1)
    run.save()
    retry_run("owner", run.id)
    execute_run(run.id)
    assert run.reload().status == "completed"


def test_changed_code_blocks_mislabelled_replay():
    run = create_run("owner", ExperimentRequest(snapshot_id=snapshot().id))
    with patch("teramina.research.services.engine_provenance", return_value={"source_hashes": {}}):
        execute_run(run.id)
    assert run.reload().status == "failed"
    assert "code changed" in run.error


def test_candidate_code_and_excessive_budget_rejected():
    with pytest.raises(ValidationError):
        ForecastPolicy.model_validate({"method": "trailing_trend", "code": "print('oops')"})
    with pytest.raises(ValidationError):
        ExperimentRequest(snapshot_id="x", generations=1000)


def test_api_owner_boundary():
    data = snapshot()
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="other")), patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="other"):
        response = TestClient(router).get(f"/snapshots/{data.id}", headers={"Authorization": "Bearer test"})
    assert response.status_code == 400
    assert "records" not in response.json()


def test_api_queues_persisted_run():
    data = snapshot()
    with patch("teramina.research.controllers.get_signed_in_user", return_value=SimpleNamespace(id="owner")), patch("teramina.authentication.auth_bearer.AuthBearer.authenticate", return_value="owner"), \
         patch("teramina.research.controllers.execute_experiment.apply_async") as queued:
        response = TestClient(router).post("/runs", json={"snapshot_id": data.id}, headers={"Authorization": "Bearer test"})
    assert response.status_code == 200
    run_id = response.json()["payload"]["id"]
    queued.assert_called_once_with(args=[run_id], retry=False)
    assert ExperimentRun.objects.get(id=run_id).snapshot_id == data.id


def test_snapshot_tampering_fails_before_execution():
    data = snapshot()
    run = create_run("owner", ExperimentRequest(snapshot_id=data.id))
    data.records[0]["abw_g"] = 900
    data.save()
    execute_run(run.id)
    assert run.reload().status == "failed"
    assert "snapshot changed" in run.error


def test_mutation_of_future_targets_does_not_change_earlier_forecasts():
    data = snapshot()
    original = build_examples(data.records, "abw_g", 7)["development"][0]
    data.records[-1]["abw_g"] = 9999
    altered = build_examples(data.records, "abw_g", 7)["development"][0]
    assert original == altered


def test_constant_series_does_not_claim_gain():
    tables = table()
    for row in tables[0]["rows"][1:]:
        row[2]["value"] = 3
    data = snapshot(tables=tables)
    result = run_experiment(data.records, ExperimentRequest(snapshot_id=data.id))
    assert not result["meets_gain_threshold"]
    assert result["selected_policy"]["method"] == "persistence"


def test_mapped_missing_column_is_not_silently_missing_data():
    with pytest.raises(ValueError, match="missing from the header"):
        map_observations(table(), Mapping(sheet="Observations", columns={"cycle_id": "A", "doc": "B", "abw_g": "E"}))


def test_cancellation_during_work_does_not_publish_results():
    from teramina.research.experiments import run_experiment as actual_runner
    data = snapshot()
    run = create_run("owner", ExperimentRequest(snapshot_id=data.id))
    def cancelling_runner(records, request, checkpoint, fresh_holdout):
        ExperimentRun.objects(id=run.id).update_one(set__status="cancelled", set__lease="")
        return actual_runner(records, request, checkpoint, fresh_holdout)
    with patch("teramina.research.services.run_experiment", side_effect=cancelling_runner):
        execute_run(run.id)
    assert run.reload().status == "cancelled"
    assert not run.result


def test_ai_candidates_receive_development_metrics_only():
    data = snapshot()
    with patch("teramina.research.experiments.ai_proposals", return_value=([ForecastPolicy()], {"input_tokens": 20, "output_tokens": 30})) as proposer:
        result = run_experiment(data.records, ExperimentRequest(snapshot_id=data.id, proposer="anthropic"))
    feedback = proposer.call_args.args[2]
    assert set(feedback) == {"mae", "rmse", "bias", "count"}
    assert result["provider_usage"][0]["output_tokens"] == 30


def test_api_requires_authentication():
    assert TestClient(router).get("/workspace").status_code == 401
