"""Storing an upload: the file, its record and its ingestion job succeed or fail together."""

import uuid
from typing import BinaryIO

from psycopg import errors as pg_errors
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.storage import FileStorage, FileTooLargeError
from app.documents import repository
from app.documents.models import Document, IngestionJob
from app.documents.uploads import clean_filename, detect_file_type


def knowledge_base_not_found() -> ApiError:
    return ApiError(404, "knowledge_base_not_found", "This knowledge base does not exist.")


def store_upload(
    session: Session,
    storage: FileStorage,
    settings: Settings,
    *,
    owner_id: uuid.UUID,
    knowledge_base_id: uuid.UUID,
    raw_filename: str,
    file: BinaryIO,
) -> Document:
    filename = clean_filename(raw_filename)
    file_type = detect_file_type(filename, file)
    try:
        stored = storage.save(file, settings.max_upload_bytes)
    except FileTooLargeError as exc:
        limit = settings.max_upload_bytes // (1024 * 1024)
        raise ApiError(413, "file_too_large", f"Files can be up to {limit} MB.") from exc

    try:
        document = Document(
            knowledge_base_id=knowledge_base_id,
            owner_id=owner_id,
            filename=filename,
            file_type=file_type.value,
            size_bytes=stored.size,
            sha256=stored.sha256,
            storage_key=stored.key,
        )
        session.add(document)
        session.flush()
        session.add(IngestionJob(document_id=document.id))
        session.commit()
        return document
    except IntegrityError as exc:
        session.rollback()
        storage.delete(stored.key)
        if isinstance(exc.orig, pg_errors.ForeignKeyViolation):
            # The knowledge base was deleted while the file was uploading.
            raise knowledge_base_not_found() from exc
        existing = repository.find_by_hash(session, owner_id, knowledge_base_id, stored.sha256)
        name = f' as "{existing.filename}"' if existing else ""
        raise ApiError(
            409, "duplicate_document", f"This file is already in this knowledge base{name}."
        ) from exc
    except BaseException:
        storage.delete(stored.key)
        raise
