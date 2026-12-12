"""The ingestion job queue, kept in PostgreSQL.

A worker takes a job by leasing it for a limited time. If the worker dies, the lease runs out and
another worker takes over. Results are saved only while the lease is still held, so a slow worker
that lost its job cannot overwrite newer work.

Documents are always locked before their jobs, the same order a cascading delete uses, so the two
cannot deadlock.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.documents.models import Chunk as ChunkRow
from app.documents.models import Document, DocumentSection, DocumentStatus, IngestionJob
from app.ingestion.chunking import Chunk
from app.ingestion.types import ExtractedDocument, FailureCode, FileType

MAX_ATTEMPTS = 3
# Longer than the longest allowed extraction plus chunking.
# All queue times use the database clock, because each worker's own clock can differ.
LEASE = timedelta(minutes=10)
RETRY_DELAY = timedelta(seconds=30)


@dataclass(frozen=True)
class ClaimedJob:
    document_id: uuid.UUID
    lease_id: uuid.UUID
    attempt: int
    storage_key: str
    filename: str
    file_type: FileType


def claim_job(session: Session) -> ClaimedJob | None:
    """Take the next job and commit, or return None when there is nothing to do."""
    while True:
        row = session.execute(
            select(Document, IngestionJob)
            .join(IngestionJob, IngestionJob.document_id == Document.id)
            .where(IngestionJob.available_at <= func.now())
            .order_by(IngestionJob.available_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).one_or_none()
        if row is None:
            session.rollback()
            return None
        document, job = row
        if job.attempts >= MAX_ATTEMPTS:
            # Every earlier worker died before it could report what went wrong.
            _finish(session, document, job, DocumentStatus.FAILED, FailureCode.INTERNAL)
            session.commit()
            continue

        job.attempts += 1
        job.lease_id = uuid.uuid4()
        job.available_at = func.now() + LEASE
        document.status = DocumentStatus.PROCESSING
        claimed = ClaimedJob(
            document_id=document.id,
            lease_id=job.lease_id,
            attempt=job.attempts,
            storage_key=document.storage_key,
            filename=document.filename,
            file_type=FileType(document.file_type),
        )
        session.commit()
        return claimed


def complete_job(
    session: Session,
    claimed: ClaimedJob,
    extracted: ExtractedDocument,
    chunks: list[Chunk],
    embeddings: list[list[float]],
    embedding_model: str,
) -> bool:
    """Save the results and commit. Returns False if the lease was lost or the document deleted."""
    held = _lock_held(session, claimed)
    if held is None:
        return False
    document, job = held
    session.execute(delete(DocumentSection).where(DocumentSection.document_id == document.id))
    session.execute(delete(ChunkRow).where(ChunkRow.document_id == document.id))
    session.add_all(
        DocumentSection(
            document_id=document.id,
            position=position,
            start_offset=start,
            page=section.page,
            heading=section.heading,
            text=section.text,
        )
        for position, (section, start) in enumerate(
            zip(extracted.sections, extracted.section_starts, strict=True)
        )
    )
    session.add_all(
        ChunkRow(
            document_id=document.id,
            knowledge_base_id=document.knowledge_base_id,
            owner_id=document.owner_id,
            position=position,
            start_offset=chunk.start,
            end_offset=chunk.end,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            heading=chunk.heading,
            token_count=chunk.token_count,
            text=chunk.text,
            embedding=embedding,
        )
        for position, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True))
    )
    document.page_count = extracted.page_count
    document.chunk_count = len(chunks)
    document.embedding_model = embedding_model
    _finish(session, document, job, DocumentStatus.READY, None)
    session.commit()
    return True


def fail_job(session: Session, claimed: ClaimedJob, code: FailureCode) -> None:
    """Give up on a job whose file cannot be processed."""
    if held := _lock_held(session, claimed):
        _finish(session, *held, DocumentStatus.FAILED, code)
        session.commit()


def retry_job_later(session: Session, claimed: ClaimedJob, code: FailureCode) -> None:
    """Put a job back after a temporary error, or give up with the code after the last attempt."""
    if claimed.attempt >= MAX_ATTEMPTS:
        fail_job(session, claimed, code)
    elif held := _lock_held(session, claimed):
        document, job = held
        document.status = DocumentStatus.QUEUED
        job.lease_id = None
        job.available_at = func.now() + RETRY_DELAY * 2 ** (claimed.attempt - 1)
        session.commit()


def _lock_held(session: Session, claimed: ClaimedJob) -> tuple[Document, IngestionJob] | None:
    document = session.scalar(
        select(Document).where(Document.id == claimed.document_id).with_for_update()
    )
    job = session.scalar(
        select(IngestionJob)
        .where(
            IngestionJob.document_id == claimed.document_id,
            IngestionJob.lease_id == claimed.lease_id,
        )
        .with_for_update()
    )
    if document is None or job is None:
        session.rollback()
        return None
    return document, job


def _finish(
    session: Session,
    document: Document,
    job: IngestionJob,
    status: DocumentStatus,
    code: FailureCode | None,
) -> None:
    document.status = status
    document.failure_code = code
    document.processed_at = func.now()
    session.delete(job)
