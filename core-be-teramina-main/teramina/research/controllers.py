import os
from datetime import datetime
from functools import wraps

from django.http import HttpResponse
from ninja import File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile

from teramina.authentication.auth_bearer import AuthBearer
from teramina.authentication.services.authentication_service import get_signed_in_user

from .inputs import MAX_BYTES, read_excel, read_google_sheet
from .models import CycleComparison, CycleReview, DatasetSnapshot, ExperimentRun, ResearchAgentVersion, ResearchReference, ResearchSource
from .schemas import COLUMNS, CodeRSIRequest, CycleComparisonRequest, CycleReviewRequest, ExperimentRequest, RSIRequest, ReferenceRequest, SheetsRequest, SnapshotRequest
from .services import (agent_summary, commit_snapshot, create_cycle_comparison, create_cycle_review, create_run, cycle_comparison_summary,
                       cycle_review_summary, owned, prepare_snapshot, retry_run, run_summary, save_source, snapshot_summary, source_summary)
from .tasks import execute_experiment

router = Router(tags=["Research"], auth=AuthBearer())


def checked(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        try:
            return {"payload": function(*args, **kwargs)}
        except ValueError as exc:
            raise HttpError(400, str(exc)) from exc
    return wrapper


def user_id(request):
    return str(get_signed_in_user(request).id)


def enqueue(run):
    try:
        execute_experiment.apply_async(args=[run.id], retry=False)
    except Exception as exc:
        ExperimentRun.objects(id=run.id, status="queued").update_one(
            set__status="failed", set__error="Research worker queue unavailable. Start Redis/Celery and retry.")
        raise HttpError(503, "Research worker queue unavailable; the run was saved and can be retried") from exc


@router.get("/workspace")
@checked
def workspace(request):
    owner = user_id(request)
    completed_rsi = ExperimentRun.objects(user_id=owner, kind__in=["rsi", "code_rsi"], status="completed").scalar("id")
    return {
        "sources": [source_summary(s) for s in ResearchSource.objects(user_id=owner).order_by("-created_at").limit(30)],
        "snapshots": [snapshot_summary(s) for s in DatasetSnapshot.objects(user_id=owner).order_by("-created_at").limit(100)],
        "reviews": [cycle_review_summary(r) for r in CycleReview.objects(user_id=owner).order_by("-created_at").limit(100)],
        "comparisons": [cycle_comparison_summary(c) for c in CycleComparison.objects(user_id=owner).order_by("-created_at").limit(100)],
        "runs": [run_summary(r) for r in ExperimentRun.objects(user_id=owner).order_by("-created_at").limit(100)],
        "agents": [agent_summary(a) for a in ResearchAgentVersion.objects(user_id=owner, run_id__in=list(completed_rsi),
            arm="recursive", status__in=["seed", "accepted_selection"]).order_by("-created_at").limit(100)],
        "references": [{"id": r.id, "title": r.title, "url": r.url, "note": r.note, "kind": r.kind}
                       for r in ResearchReference.objects(user_id=owner).order_by("-created_at").limit(100)],
        "capabilities": {"anthropic": bool(os.getenv("ANTHROPIC_API_KEY")),
                         "google_sheets": bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS")), "columns": COLUMNS},
    }


@router.post("/sources/excel")
@checked
def upload_excel(request, file: UploadedFile = File(...)):
    owner = user_id(request)
    if file.size > MAX_BYTES:
        raise ValueError("Workbook exceeds 5 MB")
    content = file.read(MAX_BYTES + 1)
    tables = read_excel(content, file.name)
    return source_summary(save_source(owner, file.name, "excel", f"excel:{file.name}", tables, content))


@router.post("/sources/google-sheets")
@checked
def import_google_sheet(request, data: SheetsRequest):
    owner = user_id(request)
    try:
        tables = read_google_sheet(data.spreadsheet_id, data.sheet)
    except ValueError:
        raise
    except Exception as exc:
        raise HttpError(400, "Unable to read this sheet. Check its ID, tab name and service-account access.") from exc
    return source_summary(save_source(owner, data.sheet, "google_sheets", f"{data.spreadsheet_id}:{data.sheet}", tables))


@router.post("/snapshots/preview")
@checked
def preview_snapshot(request, data: SnapshotRequest):
    _, preview = prepare_snapshot(user_id(request), data)
    return {**preview, "records": preview["records"][:20]}


@router.post("/snapshots")
@checked
def freeze_snapshot(request, data: SnapshotRequest):
    return snapshot_summary(commit_snapshot(user_id(request), data))


@router.get("/snapshots/{snapshot_id}")
@checked
def snapshot_detail(request, snapshot_id: str):
    snapshot = owned(DatasetSnapshot, user_id(request), snapshot_id)
    return {**snapshot_summary(snapshot), "records": snapshot.records, "warnings": snapshot.warnings}


@router.get("/sources/{source_id}/original")
def source_original(request, source_id: str):
    try:
        source = owned(ResearchSource, user_id(request), source_id)
    except ValueError as exc:
        raise HttpError(404, str(exc)) from exc
    if source.kind != "excel":
        raise HttpError(400, "Google Sheets snapshots are available through the dataset export")
    response = HttpResponse(bytes(source.original_file), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="research-source.xlsx"'
    return response


@router.post("/runs")
@checked
def start_run(request, data: ExperimentRequest):
    run = create_run(user_id(request), data)
    enqueue(run)
    return run_summary(run)


@router.post("/reviews")
@checked
def save_cycle_review(request, data: CycleReviewRequest):
    return cycle_review_summary(create_cycle_review(user_id(request), data), detail=True)


@router.get("/reviews/{review_id}")
@checked
def cycle_review_detail(request, review_id: str):
    return cycle_review_summary(owned(CycleReview, user_id(request), review_id), detail=True)


@router.post("/comparisons")
@checked
def save_cycle_comparison(request, data: CycleComparisonRequest):
    return cycle_comparison_summary(create_cycle_comparison(user_id(request), data), detail=True)


@router.get("/comparisons/{comparison_id}")
@checked
def cycle_comparison_detail(request, comparison_id: str):
    return cycle_comparison_summary(owned(CycleComparison, user_id(request), comparison_id), detail=True)


@router.post("/rsi")
@checked
def start_rsi(request, data: RSIRequest):
    run = create_run(user_id(request), data)
    enqueue(run)
    return run_summary(run)


@router.post("/code-rsi")
@checked
def start_code_rsi(request, data: CodeRSIRequest):
    run = create_run(user_id(request), data)
    enqueue(run)
    return run_summary(run)


@router.get("/agents/{agent_version_id}")
@checked
def agent_detail(request, agent_version_id: str):
    return agent_summary(owned(ResearchAgentVersion, user_id(request), agent_version_id), detail=True)


@router.get("/runs/{run_id}")
@checked
def run_detail(request, run_id: str):
    return run_summary(owned(ExperimentRun, user_id(request), run_id), detail=True)


@router.post("/runs/{run_id}/cancel")
@checked
def cancel_run(request, run_id: str):
    run = owned(ExperimentRun, user_id(request), run_id)
    ExperimentRun.objects(id=run.id, status__in=["queued", "running"]).update_one(
        set__status="cancelled", set__finished_at=datetime.utcnow(), set__lease="")
    return run_summary(run.reload())


@router.post("/runs/{run_id}/retry")
@checked
def retry_experiment(request, run_id: str):
    run = retry_run(user_id(request), run_id)
    enqueue(run)
    return run_summary(run)


@router.post("/references")
@checked
def add_reference(request, data: ReferenceRequest):
    reference = ResearchReference(user_id=user_id(request), **data.model_dump()).save()
    return {"id": reference.id, **data.model_dump()}
