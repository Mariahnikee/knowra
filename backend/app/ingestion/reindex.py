"""Queue every document that was indexed with a different embedding model.

Run after changing EMBEDDING_PROVIDER or EMBEDDING_MODEL: python -m app.ingestion.reindex
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import build_engine
from app.documents.models import Document, DocumentStatus, IngestionJob
from app.embeddings.factory import build_embedder


def queue_outdated(session: Session, model: str) -> int:
    """Queue the documents, commit, and return how many there were."""
    documents = session.scalars(
        select(Document)
        .where(
            Document.status == DocumentStatus.READY,
            Document.embedding_model.is_distinct_from(model),
        )
        .with_for_update()
    ).all()
    for document in documents:
        document.status = DocumentStatus.QUEUED
        session.add(IngestionJob(document_id=document.id))
    session.commit()
    return len(documents)


if __name__ == "__main__":
    settings = get_settings()
    model = build_embedder(settings).model
    with Session(build_engine(settings)) as session:
        count = queue_outdated(session, model)
    print(f"Queued {count} documents for {model}.")
