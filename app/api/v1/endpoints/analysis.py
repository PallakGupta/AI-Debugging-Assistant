from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.db.models.debug_session import DebugSession
from app.db.models.project import Project
from app.db.models.user import User
from app.dependencies.database import get_db
from app.schemas.analysis import (
    AnalysisRequest,
    Feedback,
    AnalysisResponse,
    SessionSummary,
    SessionDetail,
)
from app.services.analysis_service import AnalysisService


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
