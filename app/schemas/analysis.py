from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnalysisRequest(BaseModel):
    project_id: int
    language: str
    framework: str | None = None
    stack_trace: str
    logs: str | None = None
    code: str | None = None


class AnalysisResponse(BaseModel):
    id: int
    project_id: int
    summary: str
    root_cause: str
    suggested_fix: str
    rag_status: str
    similar_sessions: list[int] = Field(default_factory=list)


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    language: str
    framework: str | None
    summary: str
    created_at: datetime


class SessionDetail(SessionSummary):
    stack_trace: str
    logs: str | None
    code: str | None
    root_cause: str
    suggested_fix: str