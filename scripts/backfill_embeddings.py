from app.db.session import SessionLocal
from app.db.models.debug_session import DebugSession
from app.ai.retrieval import fill_embeddings


def backfill_embeddings():

    db = SessionLocal()

    try:
        sessions = (
            db.query(DebugSession)
            .filter(DebugSession.project_id == 1)
            .order_by(DebugSession.id)
            .all()
        )

        print(f"Total sessions: {len(sessions)}")

        generated = fill_embeddings(sessions)

        db.commit()

        print(f"Embeddings generated: {generated}")
        print(f"Embeddings reused: {len(sessions) - generated}")
        print("Embedding storage completed successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    backfill_embeddings()