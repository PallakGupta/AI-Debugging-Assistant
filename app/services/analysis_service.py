import json
import logging
from time import perf_counter

from sqlalchemy.orm import Session

from app.ai.gemini import analyze_text
from app.ai.prompt_builder import build_prompt
from app.ai.retrieval import (
    retrieve,
    add_context,
    fill_embeddings,
)
from app.db.models.debug_session import DebugSession
from app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResponse,
)


logger = logging.getLogger(__name__)


class AnalysisService:

    @staticmethod
    def analyze(
        db: Session,
        request: AnalysisRequest,
    ) -> AnalysisResponse:

        # Retrieve similar debugging sessions
        started = perf_counter()
        matches, rag_status, excluded = retrieve(db, request)

        # Build the debugging prompt
        prompt = build_prompt(request)

        # Add relevant historical solutions
        enhanced_prompt = add_context(
            prompt,
            matches,
        )

        # Generate AI analysis
        response = analyze_text(enhanced_prompt)

        response = response.strip()
        if response.startswith("```") and response.endswith("```"):
            response = response.removeprefix("```").removeprefix("json").removesuffix("```").strip()

        try:
            data = json.loads(response)

        except json.JSONDecodeError:
            raise ValueError(
                "Gemini returned invalid JSON"
            )

        required_fields = [
            "summary",
            "root_cause",
            "suggested_fix",
        ]

        if not isinstance(data, dict) or not all(
            isinstance(data.get(field), str)
            and data[field].strip()
            for field in required_fields
        ):
            raise ValueError(
                "Gemini returned incomplete analysis"
            )

        def optional(name):
            value = data.get(name)
            return value.strip() if isinstance(value, str) else ""

        guidance = dict(
            mode=request.mode, status=rag_status, excluded=excluded,
            patch=optional("patch"), check=optional("check"), question=optional("question"),
            evidence=[{key: m[key] for key in ("id", "score", "outcome", "same_error")}
                      for m in matches],
            elapsed_ms=round((perf_counter() - started) * 1000),
        )
        debug_session = DebugSession(
            guidance=guidance,
            project_id=request.project_id,
            language=request.language,
            framework=request.framework,
            stack_trace=request.stack_trace,
            logs=request.logs,
            code=request.code,
            summary=data["summary"],
            root_cause=data["root_cause"],
            suggested_fix=data["suggested_fix"],
        )

        # Automatically generate the new embedding
        try:
            fill_embeddings([debug_session])

            logger.info(
                "Embedding generated successfully"
            )

        except Exception as exc:
            logger.warning(
                "Embedding generation failed: %s",
                type(exc).__name__,
            )

        # Save analysis and embedding together
        try:
            db.add(debug_session)
            db.commit()
            db.refresh(debug_session)

        except Exception:
            db.rollback()
            raise

        # Return the complete analysis
        return AnalysisResponse(
            guidance=guidance,
            id=debug_session.id,
            project_id=debug_session.project_id,
            summary=debug_session.summary,
            root_cause=debug_session.root_cause,
            suggested_fix=debug_session.suggested_fix,
            rag_status=rag_status,
            similar_sessions=[
                match["id"] for match in matches
            ],
        )
