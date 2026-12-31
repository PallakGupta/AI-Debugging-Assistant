from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.ai.arithmetic_check import compare


class AnalysisRequest(BaseModel):
    mode: Literal["off", "similarity", "feedback"] = "feedback"
    project_id: int
    language: str
    framework: str | None = None
    stack_trace: str
    logs: str | None = None
    code: str | None = None


class Evidence(BaseModel):
    id: int
    score: float
    outcome: str | None
    same_error: bool


class Guidance(BaseModel):
    mode: str
    status: str
    evidence: list[Evidence]
    excluded: int
    patch: str
    check: str
    question: str
    elapsed_ms: int

    @computed_field
    @property
    def arithmetic_check(self) -> dict[str, object]:
        return compare(self.patch, self.check, explore=True)


class Feedback(BaseModel):
    outcome: Literal["worked", "failed"] | None


class AnalysisResponse(BaseModel):
    guidance: Guidance | None = None
    outcome: str | None = None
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
    outcome: str | None = None


class FollowUp(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=3000, pattern=r"^[^\x00]+$")
    expected_turns: int = Field(ge=0)


class Turn(BaseModel):
    question: str
    answer: str


class SessionDetail(SessionSummary):
    conversation: list[Turn] | None = None
    guidance: Guidance | None = None
    stack_trace: str
    logs: str | None
    code: str | None
    root_cause: str
    suggested_fix: str
