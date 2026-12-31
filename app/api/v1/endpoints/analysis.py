from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.ai.fix_review import LIMIT, compare_code
from app.ai.source_snippets import snippets

from app.ai.conversation import MAX_TURNS, build_prompt, clean_answer
from app.ai.gemini import analyze_text
from app.auth.dependencies import get_current_user
from app.db.models.debug_session import DebugSession
from app.db.models.project import Project
from app.db.models.user import User
from app.dependencies.database import get_db
from app.schemas.analysis import (
    AnalysisRequest,
    Feedback,
    FollowUp,
    Turn,
    AnalysisResponse,
    SessionSummary,
    SessionDetail,
)
from app.services.analysis_service import AnalysisService
from app.services.project_insights import summarize


router = APIRouter(
    prefix="/analysis",
    tags=["AI Analysis"],
)


@router.post(
    "",
    response_model=AnalysisResponse,
)
def analyze(
    request: AnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = (
        db.query(Project)
        .filter(
            Project.id == request.project_id,
            Project.owner_id == current_user.id,
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    try:
        return AnalysisService.analyze(
            db=db,
            request=request,
        )

    except ValueError as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        )


def owned_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = (
        db.query(DebugSession)
        .join(
            Project,
            Project.id == DebugSession.project_id,
        )
        .filter(
            DebugSession.id == session_id,
            Project.owner_id == current_user.id,
        )
        .first()
    )

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        )

    return row


@router.get(
    "/history/{project_id}",
    response_model=list[SessionSummary],
)
def history(
    project_id: int,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = (
        db.query(Project.id)
        .filter(
            Project.id == project_id,
            Project.owner_id == current_user.id,
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    return (
        db.query(DebugSession)
        .filter(
            DebugSession.project_id == project_id,
        )
        .order_by(
            DebugSession.created_at.desc(),
            DebugSession.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/{session_id}",
    response_model=SessionDetail,
)
def session_detail(
    row: DebugSession = Depends(owned_session),
):
    return row


@router.delete(
    "/{session_id}",
    status_code=204,
)
def delete_session(
    row: DebugSession = Depends(owned_session),
    db: Session = Depends(get_db),
):
    db.delete(row)
    db.commit()

    return Response(status_code=204)


@router.patch("/{session_id}/feedback", response_model=SessionDetail)
def record_feedback(
    feedback: Feedback,
    row: DebugSession = Depends(owned_session),
    db: Session = Depends(get_db),
):
    row.outcome = feedback.outcome
    db.commit()
    db.refresh(row)
    return row


@router.post("/{session_id}/chat", response_model=list[Turn])
def ask_follow_up(
    request: FollowUp,
    row: DebugSession = Depends(owned_session),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stale = "This conversation changed. Reopen the session before sending again."
    count = len(row.conversation or [])
    if count != request.expected_turns:
        raise HTTPException(409, stale)
    if count >= MAX_TURNS:
        raise HTTPException(409, "This session has 50 replies. Start a new analysis.")
    session_id, owner_id = row.id, current_user.id
    prompt = build_prompt(row, request.message)
    # Release the read transaction while waiting for the model.
    db.rollback()
    try:
        answer = clean_answer(analyze_text(prompt))
    except Exception as exc:
        raise HTTPException(502, "Could not get a reply. Please retry.") from exc

    # Serialize writes and recheck access and version after the network call.
    try:
        saved = (
            db.query(DebugSession)
            .join(Project, Project.id == DebugSession.project_id)
            .filter(DebugSession.id == session_id, Project.owner_id == owner_id)
            .populate_existing()
            .with_for_update(of=DebugSession)
            .first()
        )
        if saved is None:
            raise HTTPException(404, "Session not found")
        previous = saved.conversation or []
        if len(previous) != count:
            raise HTTPException(409, stale)
        turns = [*previous, {"question": request.message, "answer": answer}]
        saved.conversation = turns
        db.commit()
        return turns
    except Exception:
        db.rollback()
        raise


class ComparisonInput(BaseModel):
    original: str = Field(max_length=LIMIT)
    proposed: str = Field(max_length=LIMIT)
    language: str = Field(default="", max_length=100)


@router.post("/tools/compare")
def compare_fix(request: ComparisonInput, current_user: User = Depends(get_current_user)):
    """Compare supplied snippets in memory without storing them or calling Gemini."""
    try:
        return compare_code(request.original, request.proposed, request.language)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class SourceInput(BaseModel):
    text: str = Field(max_length=60000)
    language: str = Field(default="", max_length=100)


@router.post("/tools/snippets", response_model=list[str])
def detect_snippets(request: SourceInput, current_user: User = Depends(get_current_user)):
    return snippets(request.text, request.language)


@router.get("/insights/{project_id}")
def project_insights(
    project_id: int,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    owner = Project.owner_id == current_user.id
    if not db.query(Project.id).filter(Project.id == project_id, owner).first():
        raise HTTPException(404, "Project not found")
    rows = (
        db.query(DebugSession.language, DebugSession.stack_trace,
                 DebugSession.guidance, DebugSession.outcome)
        .join(Project, Project.id == DebugSession.project_id)
        .filter(DebugSession.project_id == project_id, owner)
        .order_by(DebugSession.created_at, DebugSession.id)
        .yield_per(100)
    )
    return summarize(rows)
