from datetime import datetime

from pydantic import BaseModel, Field


class ObservationRow(BaseModel):
    ts: datetime
    do_mg_l: float | None = None
    temperature_c: float | None = None
    depth_m: float | None = None
    aeration_state: bool | None = None
    feed_event_kg: float | None = None
    water_exchange_m3: float | None = None
    reference_do: float | None = None
    sensor_status: str | None = None
    provenance: dict = Field(default_factory=dict)


class StreamRequest(BaseModel):
    cycle_id: str
    source: str = "manual"
    rows: list[ObservationRow]


class IngestIssue(BaseModel):
    row: int
    field: str
    reason: str


class IngestResult(BaseModel):
    accepted: int
    skipped_identical: int
    superseded: int
    rejected: int
    hard_failures: list[IngestIssue]
    warnings: list[IngestIssue]
