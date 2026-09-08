# pylint: disable=missing-class-docstring

from typing import Optional
from pydantic import BaseModel, Field


class PageContextSchema(BaseModel):
    route: Optional[str] = ""
    page_type: Optional[str] = ""
    farm_id: Optional[str] = ""
    pond_id: Optional[str] = ""
    cycle_id: Optional[str] = ""
    filters: dict[str, str] = Field(default_factory=dict)


class ChatMessageSchema(BaseModel):
    message: str
    session_id: Optional[str] = None
    farm_id: Optional[str] = ""
    pond_id: Optional[str] = ""
    cycle_id: Optional[str] = ""
    page_context: Optional[PageContextSchema] = None


class MemoryCreateSchema(BaseModel):
    farm_id: Optional[str] = ""
    memory_type: str = "note"
    content: str
    pond_id: Optional[str] = ""
    cycle_id: Optional[str] = ""
    tags: list[str] = Field(default_factory=list)
    confidence: float = 0.7


class MemoryUpdateSchema(BaseModel):
    memory_type: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[list[str]] = None
    confidence: Optional[float] = None


class SummaryRequestSchema(BaseModel):
    question: str
    model: Optional[str] = None


class ExplainSchema(BaseModel):
    farm_id: str
    cycle_id: Optional[str] = ""
    pond_id: Optional[str] = ""


class ControlLoopCreateSchema(BaseModel):
    request_id: str = Field(default="", max_length=200)
    source_snapshot: dict = Field(default_factory=dict)
    farm_id: Optional[str] = ""
    pond_id: Optional[str] = ""
    cycle_id: Optional[str] = ""
    source_type: str = "manual"
    source_id: Optional[str] = ""
    action: str
    reason: Optional[str] = ""
    expected_benefit: Optional[str] = ""
    tradeoff: Optional[str] = ""
    confidence: str = "medium"
    next_check_at: Optional[str] = None
    success_signal: Optional[str] = ""


class ControlLoopOutcomeSchema(BaseModel):
    outcome: str
    outcome_status: str = "unknown"


class ControlLoopRescheduleSchema(BaseModel):
    next_check_at: str
