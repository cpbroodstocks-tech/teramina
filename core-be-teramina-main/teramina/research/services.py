import hashlib
import importlib.metadata
import os
import platform
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from mongoengine import NotUniqueError

from .comparisons import COMPARISON_VERSION, compare_cycle_reviews, comparison_period
from .experiments import ENGINE_VERSION, build_examples, run_experiment
from .code_benchmark import benchmark_suite
from .code_rsi import code_id, run_code_rsi
from .code_sandbox import sandbox_provenance, validate_source
from .code_seed import SEED_SOURCE
from .inputs import fingerprint, map_observations
from .models import CycleComparison, CycleReview, DatasetSnapshot, ExperimentRun, ResearchAgentVersion, ResearchSource
from .reviews import REVIEW_VERSION, build_cycle_review
from .rsi import run_rsi, task_suite
from .rsi_agents import agent_id
from .schemas import METRICS, AgentGenome, CodeRSIRequest, CycleComparisonRequest, CycleReviewRequest, ExperimentRequest, RSIRequest, SnapshotRequest


class ResearchError(ValueError):
    pass


def owned(model, user_id, record_id):
    record = model.objects(id=record_id, user_id=user_id).first()
    if record is None:
        raise ResearchError("Research record not found")
    return record


def source_summary(source):
    return {"id": source.id, "name": source.name, "kind": source.kind, "source_key": source.source_key,
            "content_hash": source.content_hash, "created_at": source.created_at.isoformat(),
            "tables": [{"name": t["name"], "row_count": len(t["rows"]), "preview": t["rows"][:6]} for t in source.tables]}


def save_source(user_id, name, kind, source_key, tables, content=None):
    digest = fingerprint(tables)
    source = ResearchSource.objects(user_id=user_id, source_key=source_key, content_hash=digest).first()
    if source:
        return source
    return ResearchSource(user_id=user_id, name=name, kind=kind, source_key=source_key,
                          content_hash=digest, tables=tables, original_file=content).save()


def prepare_snapshot(user_id, request: SnapshotRequest):
    source = owned(ResearchSource, user_id, request.source_id)
    preview = map_observations(source.tables, request.mapping)
    previous = DatasetSnapshot.objects(user_id=user_id, name=request.name).order_by("-created_at").first()
    def comparable(record):
        values = {key: value for key, value in record.items() if key != "cells"}
        values["measurement_statuses"] = {
            key: "calculated" if record.get("cells", {}).get(key, {}).get("formula")
            else record.get("cells", {}).get(key, {}).get("measurement_status", "unknown")
            for key in METRICS if record.get(key) is not None}
        return values
    before = {r["record_id"]: comparable(r) for r in previous.records} if previous else {}
    after = {r["record_id"]: comparable(r) for r in preview["records"]}
    preview["changes"] = {"added": len(after.keys() - before.keys()), "deleted": len(before.keys() - after.keys()),
                          "changed": sum(before[k] != after[k] for k in before.keys() & after.keys())}
    preview["previous_snapshot_id"] = previous.id if previous else None
    return source, preview


def commit_snapshot(user_id, request: SnapshotRequest):
    source, preview = prepare_snapshot(user_id, request)
    if preview["blocked"]:
        raise ResearchError("Resolve import errors before freezing the dataset")
    digest = fingerprint({"source": source.content_hash, "mapping": request.mapping.model_dump(), "records": preview["records"]})
    existing = DatasetSnapshot.objects(user_id=user_id, name=request.name, content_hash=digest).first()
    if existing:
        return existing
    try:
        return DatasetSnapshot(user_id=user_id, name=request.name, source_id=source.id,
                               content_hash=digest, mapping=request.mapping.model_dump(),
                               records=preview["records"], warnings=preview["warnings"]).save()
    except NotUniqueError:
        return DatasetSnapshot.objects.get(user_id=user_id, name=request.name, content_hash=digest)


def snapshot_summary(snapshot):
    return {"id": snapshot.id, "name": snapshot.name, "source_id": snapshot.source_id,
            "content_hash": snapshot.content_hash, "mapping": snapshot.mapping,
            "row_count": len(snapshot.records), "cycle_ids": sorted({row["cycle_id"] for row in snapshot.records}),
            "created_at": snapshot.created_at.isoformat()}


def code_hashes():
    root = Path(__file__).parent
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ("inputs.py", "schemas.py", "reviews.py", "comparisons.py", "experiments.py", "services.py", "models.py", "tasks.py", "rsi.py", "rsi_agents.py",
                         "code_benchmark.py", "code_rsi.py", "code_sandbox.py", "code_seed.py", "_wasm_worker.py")}


LOADED_CODE_HASHES = code_hashes()


def engine_provenance():
    packages = {}
    for name in ("Django", "mongoengine", "pydantic", "openpyxl", "anthropic", "micropython-wasm", "wasmtime"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = "not_installed"
    return {"engine_version": ENGINE_VERSION, "source_hashes": dict(LOADED_CODE_HASHES),
            "python": platform.python_version(), "packages": packages}


def create_cycle_review(user_id, request: CycleReviewRequest):
    snapshot = owned(DatasetSnapshot, user_id, request.snapshot_id)
    source = owned(ResearchSource, user_id, snapshot.source_id)
    digest = fingerprint({"source": source.content_hash, "mapping": snapshot.mapping, "records": snapshot.records})
    if digest != snapshot.content_hash or fingerprint(source.tables) != source.content_hash:
        raise ResearchError("Input snapshot or source changed; import and freeze a new version")
    provenance = {**engine_provenance(), "review_version": REVIEW_VERSION,
                  "snapshot_hash": snapshot.content_hash, "snapshot_name": snapshot.name,
                  "source_id": source.id, "source_name": source.name, "source_hash": source.content_hash,
                  "evidence_kind": snapshot.mapping.get("evidence_kind", "owner_observation")}
    if code_hashes() != provenance["source_hashes"]:
        raise ResearchError("Research code changed; restart the API before creating a review")
    review_hash = fingerprint({"snapshot_id": snapshot.id, "request": request.model_dump(), "provenance": provenance})
    existing = CycleReview.objects(user_id=user_id, content_hash=review_hash).first()
    if existing:
        return existing
    result = build_cycle_review(snapshot.records, snapshot.mapping, request)
    result["import_warnings"] = list(snapshot.warnings)
    try:
        return CycleReview(user_id=user_id, snapshot_id=snapshot.id, content_hash=review_hash,
                           request=request.model_dump(), provenance=provenance, result=result).save()
    except NotUniqueError:
        return CycleReview.objects.get(user_id=user_id, content_hash=review_hash)


def cycle_review_summary(review, detail=False):
    result = {"id": review.id, "snapshot_id": review.snapshot_id, "cycle_id": review.request["cycle_id"],
              "snapshot_name": review.provenance["snapshot_name"], "period": review.result["period"],
              "measured_only": review.request.get("measured_only", False), "content_hash": review.content_hash,
              "created_at": review.created_at.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds")}
    if detail:
        result.update(request=review.request, provenance=review.provenance, result=review.result)
    return result


def create_cycle_comparison(user_id, request: CycleComparisonRequest):
    left = owned(DatasetSnapshot, user_id, request.left_snapshot_id)
    right = owned(DatasetSnapshot, user_id, request.right_snapshot_id)
    period = comparison_period(left.records, right.records, request)
    reviews = [create_cycle_review(user_id, CycleReviewRequest(snapshot_id=snapshot.id, cycle_id=cycle_id,
               measured_only=request.measured_only, **period)) for snapshot, cycle_id in
               ((left, request.left_cycle_id), (right, request.right_cycle_id))]
    for snapshot, review in zip((left, right), reviews):
        expected = build_cycle_review(snapshot.records, snapshot.mapping, CycleReviewRequest(**review.request))
        expected["import_warnings"] = list(snapshot.warnings)
        if review.result != expected:
            raise ResearchError("Saved cycle review changed; restore its original result before comparing")
    provenance = {**engine_provenance(), "comparison_version": COMPARISON_VERSION,
                  "left_review_hash": reviews[0].content_hash, "right_review_hash": reviews[1].content_hash,
                  "left_snapshot_name": left.name, "right_snapshot_name": right.name}
    digest = fingerprint({"request": request.model_dump(), "provenance": provenance})
    existing = CycleComparison.objects(user_id=user_id, content_hash=digest).first()
    if existing:
        return existing
    result = compare_cycle_reviews(reviews[0].result, reviews[1].result)
    try:
        return CycleComparison(user_id=user_id, left_review_id=reviews[0].id, right_review_id=reviews[1].id,
                               content_hash=digest, request=request.model_dump(), provenance=provenance, result=result).save()
    except NotUniqueError:
        return CycleComparison.objects.get(user_id=user_id, content_hash=digest)


def cycle_comparison_summary(comparison, detail=False):
    result = {"id": comparison.id, "content_hash": comparison.content_hash,
              **{key: comparison.request[key] for key in ("left_snapshot_id", "right_snapshot_id", "left_cycle_id", "right_cycle_id")},
              **{key: comparison.provenance[key] for key in ("left_snapshot_name", "right_snapshot_name")},
              "period": comparison.result["period"], "measured_only": comparison.request.get("measured_only", False),
              "created_at": comparison.created_at.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds")}
    if detail:
        result.update(request=comparison.request, provenance=comparison.provenance, result=comparison.result,
                      left_review=cycle_review_summary(owned(CycleReview, comparison.user_id, comparison.left_review_id), detail=True),
                      right_review=cycle_review_summary(owned(CycleReview, comparison.user_id, comparison.right_review_id), detail=True))
    return result


def create_run(user_id, request: ExperimentRequest | RSIRequest | CodeRSIRequest):
    if isinstance(request, CodeRSIRequest):
        source = request.initial_source or SEED_SOURCE
        if request.seed_agent_id:
            version = owned(ResearchAgentVersion, user_id, request.seed_agent_id)
            origin = owned(ExperimentRun, user_id, version.run_id)
            if version.artifact_kind != "code" or origin.status != "completed" or version.status not in {"seed", "accepted_selection"}:
                raise ResearchError("Choose a code version from a completed code RSI run")
            source = version.genome["source"]
            if code_id(source) != version.genome_hash:
                raise ResearchError("Agent code version changed")
        request = request.model_copy(update={"initial_source": validate_source(source)})
        if request.proposer == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
            raise ResearchError("Anthropic is not configured; use the local proposer")
        digest = fingerprint(benchmark_suite(request.seed))
        return ExperimentRun(user_id=user_id, kind="code_rsi", snapshot_id=f"synthetic:{digest}", request=request.model_dump(),
            provenance={**engine_provenance(), "benchmark_hash": digest, "sandbox": sandbox_provenance(),
                "request_hash": fingerprint(request.model_dump()), "evidence_kind": "synthetic",
                "agent_model": os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6") if request.proposer == "anthropic" else None}).save()
    snapshot = owned(DatasetSnapshot, user_id, request.snapshot_id)
    if isinstance(request, RSIRequest):
        if request.seed_agent_id:
            version = owned(ResearchAgentVersion, user_id, request.seed_agent_id)
            origin = owned(ExperimentRun, user_id, version.run_id)
            if version.artifact_kind != "configuration" or origin.status != "completed" or version.status not in {"seed", "accepted_selection"}:
                raise ResearchError("Choose a seed or accepted version from a completed RSI run")
            genome = AgentGenome.model_validate(version.genome)
            if agent_id(genome) != version.genome_hash:
                raise ResearchError("Agent version changed")
            request = request.model_copy(update={"initial_agent": genome})
        task_suite(snapshot.records, request)  # Fail early before allocating queue or provider resources.
    if request.proposer == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        raise ResearchError("Anthropic is not configured; use the local proposer")
    return ExperimentRun(user_id=user_id, snapshot_id=snapshot.id, kind="rsi" if isinstance(request, RSIRequest) else "forecast", request=request.model_dump(),
                         provenance={**engine_provenance(), "snapshot_hash": snapshot.content_hash,
                                     "request_hash": fingerprint(request.model_dump()),
                                     "evidence_kind": snapshot.mapping["evidence_kind"],
                                     "agent_model": os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6") if request.proposer == "anthropic" else None}).save()


def execute_run(run_id):
    run = ExperimentRun.objects(id=run_id).first()
    if not run or run.status != "queued":
        return
    lease = str(uuid4())
    try:
        request = {"rsi": RSIRequest, "code_rsi": CodeRSIRequest, "forecast": ExperimentRequest}[run.kind].model_validate(run.request)
    except ValueError:
        ExperimentRun.objects(id=run.id, status="queued").update_one(set__status="failed", set__error="Invalid saved experiment request")
        return
    claimed = ExperimentRun.objects(id=run.id, status="queued").modify(
        new=True, set__status="running", set__lease=lease, inc__attempts=1,
        set__lease_expires_at=datetime.utcnow() + timedelta(seconds=request.max_seconds + 30))
    if claimed is None:
        return
    def checkpoint(event):
        event = {**event, "attempt": claimed.attempts}
        if not ExperimentRun.objects(id=run.id, status="running", lease=lease).update_one(push__progress=event):
            raise ResearchError("Run cancelled or lease replaced")
        if event["kind"] == "rsi_candidate":
            save_agent_version(run, event)
    try:
        if fingerprint(run.request) != run.provenance.get("request_hash"):
            raise ResearchError("Experiment request changed; create a new run with declared settings")
        if run.kind == "code_rsi":
            environment = engine_provenance()
            if environment != {key: run.provenance[key] for key in environment} or code_hashes() != environment["source_hashes"]:
                raise ResearchError("Research code/environment changed; restart API/worker and create a new run")
            if fingerprint(benchmark_suite(request.seed)) != run.provenance["benchmark_hash"] or sandbox_provenance() != run.provenance["sandbox"]:
                raise ResearchError("Benchmark or sandbox artifact changed")
            if request.proposer == "anthropic" and run.provenance["agent_model"] != os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6"):
                raise ResearchError("Research model changed")
            save_agent_version(run, {"id": code_id(request.initial_source), "parent_id": "", "arm": "recursive", "generation": -1,
                "genome": {"source": request.initial_source}, "selection": {}, "changes": {}, "accepted": True})
            exposed = ExperimentRun.objects(user_id=run.user_id, kind="code_rsi", status="completed",
                provenance__benchmark_hash=run.provenance["benchmark_hash"]).count()
            prior_usage = [event for event in claimed.progress if event["kind"] in {"rsi_provider_reservation", "rsi_provider_usage"}]
            result = run_code_rsi(request, checkpoint=checkpoint, fresh_holdout=not exposed,
                                  model=run.provenance["agent_model"], prior_usage=prior_usage)
            checkpoint({"kind": "finished", "benchmark_hash": run.provenance["benchmark_hash"]})
            ExperimentRun.objects(id=run.id, status="running", lease=lease).update_one(
                set__status="completed", set__result=result, set__finished_at=datetime.utcnow())
            return
        snapshot = owned(DatasetSnapshot, run.user_id, run.snapshot_id)
        source = owned(ResearchSource, run.user_id, snapshot.source_id)
        actual_hash = fingerprint({"source": source.content_hash, "mapping": snapshot.mapping, "records": snapshot.records})
        if actual_hash != snapshot.content_hash or snapshot.content_hash != run.provenance["snapshot_hash"]:
            raise ResearchError("Input snapshot changed")
        environment = engine_provenance()
        if environment["source_hashes"] != run.provenance["source_hashes"] or code_hashes() != environment["source_hashes"]:
            raise ResearchError("Research code changed; restart the API/worker and create a new run to preserve provenance")
        if any(environment[key] != run.provenance[key] for key in ("python", "packages")):
            raise ResearchError("Research environment changed; create a new run to preserve provenance")
        if request.proposer == "anthropic" and run.provenance["agent_model"] != os.getenv("RESEARCH_AGENT_MODEL", "claude-sonnet-4-6"):
            raise ResearchError("Research model changed; create a new run to preserve provenance")
        if run.kind == "rsi":
            suite, _ = task_suite(snapshot.records, request)
            test_keys = {(row["cycle_id"], row["target_day"]) for task in suite["test"] for row in task["score"]}
            save_agent_version(run, {"id": agent_id(request.initial_agent), "parent_id": "", "arm": "recursive", "generation": -1,
                "genome": request.initial_agent.model_dump(), "selection": {}, "changes": {}, "accepted": True})
        else:
            test_keys = {(row["cycle_id"], row["target_day"]) for row in
                         build_examples(snapshot.records, request.target, request.horizon, request.measured_only)["test"]}
        exposed = False
        for previous in ExperimentRun.objects(user_id=run.user_id, status="completed", request__target=request.target).only("result"):
            predictions = previous.result.get("selected_test", {}).get("predictions", [])
            for assessment in previous.result.get("final_test", {}).values():
                predictions += [row for task in assessment.get("tasks", []) for row in task.get("predictions", [])]
            if any((row["cycle_id"], row["target_day"]) in test_keys for row in predictions):
                exposed = True
                break
        if run.kind == "rsi":
            prior_usage = [event for event in claimed.progress if event["kind"] in {"rsi_provider_reservation", "rsi_provider_usage"}]
            result = run_rsi(snapshot.records, request, checkpoint=checkpoint, fresh_holdout=not exposed,
                             model=run.provenance["agent_model"], prior_usage=prior_usage)
        else:
            result = run_experiment(snapshot.records, request, checkpoint=checkpoint, fresh_holdout=not exposed)
        checkpoint({"kind": "finished", "snapshot_hash": snapshot.content_hash})
        ExperimentRun.objects(id=run.id, status="running", lease=lease).update_one(
            set__status="completed", set__result=result, set__finished_at=datetime.utcnow())
    except Exception as exc:
        # Keep credentials and provider response bodies out of public error records.
        message = str(exc) if isinstance(exc, ValueError) else f"Experiment failed ({type(exc).__name__}); check worker logs"
        ExperimentRun.objects(id=run.id, status="running", lease=lease).update_one(
            set__status="failed", set__error=message[:1000], set__finished_at=datetime.utcnow())


def retry_run(user_id, run_id):
    run = owned(ExperimentRun, user_id, run_id)
    now = datetime.utcnow()
    if run.status == "running" and run.lease_expires_at and run.lease_expires_at < now:
        updated = ExperimentRun.objects(id=run.id, status="running", lease=run.lease).update_one(
            set__status="queued", set__lease="", set__error="")
    elif run.status == "failed":
        updated = ExperimentRun.objects(id=run.id, status="failed").update_one(
            set__status="queued", set__lease="", set__error="", unset__finished_at=1)
    elif run.status == "queued":
        updated = True
    else:
        raise ResearchError("Only a failed, queued or expired run can be retried")
    if not updated:
        raise ResearchError("Run changed; reload its current status")
    return run.reload()


def run_summary(run, detail=False):
    value = {"id": run.id, "snapshot_id": run.snapshot_id, "kind": run.kind, "status": run.status,
             "question": run.request.get("question"), "target": run.request.get("target"),
             "created_at": run.created_at.isoformat(), "error": run.error, "attempts": run.attempts}
    if detail:
        value.update(request=run.request, provenance=run.provenance, progress=run.progress, result=run.result)
    return value


def save_agent_version(run, event):
    query = {"run_id": run.id, "arm": event["arm"], "generation": event["generation"], "genome_hash": event["id"]}
    if ResearchAgentVersion.objects(**query).first():
        return
    try:
        ResearchAgentVersion(user_id=run.user_id, **query, artifact_kind="code" if run.kind == "code_rsi" else "configuration",
            parent_hash=event["parent_id"], genome=event["genome"],
            selection=event["selection"], changes=event["changes"],
            status="seed" if event["generation"] == -1 else "accepted_selection" if event["accepted"] else "rejected").save()
    except NotUniqueError:
        pass


def agent_summary(version, detail=False):
    summary = {"id": version.id, "run_id": version.run_id, "artifact_kind": version.artifact_kind,
               "genome_hash": version.genome_hash, "parent_hash": version.parent_hash,
               "arm": version.arm, "generation": version.generation, "status": version.status,
               "created_at": version.created_at.isoformat()}
    if detail:
        summary.update(genome=version.genome, selection=version.selection, changes=version.changes)
    return summary
