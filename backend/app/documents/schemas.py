import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict

from app.documents.models import Document, DocumentStatus
from app.ingestion.types import FailureCode, FileType

FAILURE_MESSAGES = {
    FailureCode.ENCRYPTED: "This PDF has a password. Remove the password, then upload it again.",
    FailureCode.UNREADABLE: "This file is damaged or is not in the format its name says.",
    FailureCode.NO_TEXT: "No text was found. Scanned pages are not supported yet.",
    FailureCode.NOT_UTF8: "The text encoding is not supported. Save the file as UTF-8.",
    FailureCode.TOO_LONG: "This document is too long to process.",
    FailureCode.TOO_COMPLEX: "This file is too large or complex to process safely.",
    FailureCode.INDEXING: "The search service is not available right now. Try again later.",
    FailureCode.INTERNAL: "Something went wrong while processing this file.",
}


class Failure(BaseModel):
    code: FailureCode
    message: str


class DocumentResponse(BaseModel):
    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    filename: str
    file_type: FileType
    size_bytes: int
    status: DocumentStatus
    failure: Failure | None
    page_count: int | None
    passage_count: int | None
    created_at: datetime
    processed_at: datetime | None

    @classmethod
    def from_document(cls, document: Document) -> Self:
        code = FailureCode(document.failure_code) if document.failure_code else None
        return cls(
            id=document.id,
            knowledge_base_id=document.knowledge_base_id,
            filename=document.filename,
            file_type=FileType(document.file_type),
            size_bytes=document.size_bytes,
            status=DocumentStatus(document.status),
            failure=Failure(code=code, message=FAILURE_MESSAGES[code]) if code else None,
            page_count=document.page_count,
            passage_count=document.chunk_count,
            created_at=document.created_at,
            processed_at=document.processed_at,
        )


class PassageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    page_start: int | None
    page_end: int | None
    heading: str | None
    token_count: int
    text: str


class PassagePage(BaseModel):
    total: int
    items: list[PassageResponse]
