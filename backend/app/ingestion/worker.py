"""The background worker. Run with: python -m app.ingestion.worker"""

import logging
import signal
from threading import Event

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import app.models  # noqa: F401  # relationships between tables need every model loaded
from app.core.config import Settings, get_settings
from app.core.database import build_engine
from app.core.logging import configure_logging
from app.core.storage import FileStorage
from app.embeddings.openai import build_embedder
from app.embeddings.provider import EmbeddingError, EmbeddingProvider
from app.ingestion.chunking import Chunk, chunk_document
from app.ingestion.extract import extract
from app.ingestion.queue import ClaimedJob, claim_job, complete_job, fail_job, retry_job_later
from app.ingestion.types import ExtractionError, FailureCode

# Named in full because __name__ is "__main__" when this runs as a program.
logger = logging.getLogger("app.ingestion.worker")

IDLE_SECONDS = 1.0
DATABASE_RETRY_SECONDS = 5.0


def process_next(
    engine: Engine, storage: FileStorage, settings: Settings, embedder: EmbeddingProvider
) -> bool:
    """Process one job. Returns False when the queue is empty."""
    with Session(engine, expire_on_commit=False) as session:
        job = claim_job(session)
        if job is None:
            return False
        logger.info("Processing document=%s attempt=%d", job.document_id, job.attempt)
        try:
            _process(session, storage, settings, embedder, job)
        except ExtractionError as exc:
            logger.info("Document failed document=%s reason=%s", job.document_id, exc.code)
            fail_job(session, job, exc.code)
        except EmbeddingError as exc:
            logger.warning("Indexing failed document=%s reason=%s", job.document_id, exc)
            if exc.temporary:
                retry_job_later(session, job, FailureCode.INDEXING)
            else:
                fail_job(session, job, FailureCode.INDEXING)
        except Exception:
            logger.exception("Unexpected failure document=%s", job.document_id)
            session.rollback()
            retry_job_later(session, job, FailureCode.INTERNAL)
    return True


def text_to_embed(filename: str, chunk: Chunk) -> str:
    """Add the file name and heading, which often name a topic that the passage itself does not."""
    title = filename.rpartition(".")[0] or filename
    return "\n".join(part for part in (title, chunk.heading, chunk.text) if part)


def _process(
    session: Session,
    storage: FileStorage,
    settings: Settings,
    embedder: EmbeddingProvider,
    job: ClaimedJob,
) -> None:
    path = storage.path(job.storage_key)
    if not path.is_file():
        raise FileNotFoundError(f"Stored file is missing key={job.storage_key}")
    extracted = extract(path, job.file_type, settings.extraction_timeout_seconds)
    chunks = chunk_document(
        extracted, size=settings.chunk_size_tokens, overlap=settings.chunk_overlap_tokens
    )
    embeddings = embedder.embed([text_to_embed(job.filename, chunk) for chunk in chunks])
    if complete_job(session, job, extracted, chunks, embeddings, embedder.model):
        logger.info("Document ready document=%s passages=%d", job.document_id, len(chunks))
    else:
        logger.info("Result discarded, job no longer held document=%s", job.document_id)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    storage = FileStorage(settings.storage_dir)
    embedder = build_embedder(settings)
    stop = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())

    logger.info("Worker started")
    while not stop.is_set():
        try:
            if not process_next(engine, storage, settings, embedder):
                stop.wait(IDLE_SECONDS)
        except SQLAlchemyError as exc:
            logger.warning("Database problem, trying again: %s", type(exc).__name__)
            stop.wait(DATABASE_RETRY_SECONDS)
    engine.dispose()
    logger.info("Worker stopped")


if __name__ == "__main__":
    main()
