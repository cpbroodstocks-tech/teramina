from datetime import date, datetime

from ninja import Router

from teramina.authentication.auth_bearer import AuthBearer
from teramina.authentication.services.authentication_service import get_signed_in_user
from teramina.helpers.ownership import verify_cycle_owner
from teramina.schemas.general_schema import DataErrorSchema, DataSuccessSchema

from .schemas import StreamRequest
from .services.ingest import ingest, latest_as_rows
from .services.daily_fallback import aggregate_daily

router = Router(tags=["Decision Twin"])

response_schema = {200: DataSuccessSchema, 400: DataErrorSchema, 401: DataErrorSchema}


@router.post("/streams", response=response_schema, auth=AuthBearer())
def post_stream(request, data: StreamRequest):
    """Ingest a sensor-grain observation stream (idempotent, superseding)."""
    user = get_signed_in_user(request)
    if not verify_cycle_owner(data.cycle_id, str(user.id)):
        return 401, DataErrorSchema(code=401, message="Unauthorized")
    result = ingest(str(user.id), data.cycle_id, data.source, data.rows)
    return 200, DataSuccessSchema(code=200, message="Stream ingested", payload=result.model_dump())


@router.get("/streams", response=response_schema, auth=AuthBearer())
def get_streams(request, cycle_id: str, source: str | None = None):
    """Latest (non-superseded) contract-v3 rows for a cycle."""
    user = get_signed_in_user(request)
    if not verify_cycle_owner(cycle_id, str(user.id)):
        return 401, DataErrorSchema(code=401, message="Unauthorized")
    return 200, DataSuccessSchema(code=200, message="OK", payload={"rows": latest_as_rows(cycle_id, source)})


@router.get("/daily-fallback", response=response_schema, auth=AuthBearer())
def get_daily_fallback(request, cycle_id: str, day: date, timezone: str = "Asia/Jakarta"):
    """Daily-grain contract row aggregated from stream rows."""
    user = get_signed_in_user(request)
    if not verify_cycle_owner(cycle_id, str(user.id)):
        return 401, DataErrorSchema(code=401, message="Unauthorized")
    row = aggregate_daily(cycle_id, day, timezone)
    if row is None:
        return 400, DataErrorSchema(code=400, message="No rows for that day")
    return 200, DataSuccessSchema(code=200, message="OK", payload=row)
