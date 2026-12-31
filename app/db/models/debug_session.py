from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Text,
    Float,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.db.base import Base


if TYPE_CHECKING:
    from app.db.models.project import Project


class DebugSession(Base):
    __tablename__ = "debug_sessions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id"),
        nullable=False,
    )

    project: Mapped["Project"] = relationship(
        "Project",
        back_populates="debug_sessions",
    )

    language: Mapped[str] = mapped_column(Text)

    framework: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    stack_trace: Mapped[str] = mapped_column(Text)

    logs: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    code: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    summary: Mapped[str] = mapped_column(Text)

    root_cause: Mapped[str] = mapped_column(Text)

    suggested_fix: Mapped[str] = mapped_column(Text)

    embedding: Mapped[list[float] | None] = mapped_column(
        ARRAY(Float),
        nullable=True,
    )

    embedding_model: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    conversation: Mapped[list[dict] | None] = mapped_column(
        JSONB, nullable=True, deferred=True,
    )
    guidance: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )
