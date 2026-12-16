import re
import uuid
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.auth.dependencies import CurrentUser, SettingsDep
from app.core.database import SessionDep
from app.core.errors import ApiError
from app.core.storage import StorageDep
from app.documents import repository
from app.documents.models import Document, DocumentStatus, IngestionJob
from app.documents.schemas import DocumentResponse, PassagePage, PassageResponse
from app.documents.service import knowledge_base_not_found, store_upload
from app.knowledge_bases import repository as knowledge_bases

router = APIRouter(tags=["documents"])

UPLOAD_PATH = re.compile(r"/api/knowledge-bases/[^/]+/documents")

# The form is read inside the route, so FastAPI needs to be told what it looks like.
UPLOAD_SCHEMA: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


def _document_or_404(
    session: Session, owner_id: uuid.UUID, document_id: uuid.UUID, *, lock: bool = False
) -> Document:
    document = repository.get_owned(session, owner_id, document_id, lock=lock)
    if document is None:
        raise _not_found()
    return document


def _not_found() -> ApiError:
    return ApiError(404, "document_not_found", "This document does not exist.")


@router.get("/knowledge-bases/{kb_id}/documents")
def list_documents(
    kb_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> list[DocumentResponse]:
    if knowledge_bases.get_owned(session, user.id, kb_id) is None:
        raise knowledge_base_not_found()
    documents = repository.list_owned(session, user.id, kb_id)
    return [DocumentResponse.from_document(document) for document in documents]


@router.post("/knowledge-bases/{kb_id}/documents", status_code=201, openapi_extra=UPLOAD_SCHEMA)
async def upload_document(
    kb_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> DocumentResponse:
    def check_allowed() -> None:
        if knowledge_bases.get_owned(session, user.id, kb_id) is None:
            raise knowledge_base_not_found()
        if repository.count_owned(session, user.id) >= settings.max_documents_per_user:
            raise ApiError(409, "limit_reached", "You have reached the limit for documents.")
        # Releases the connection, so a slow upload does not hold one.
        session.commit()

    await run_in_threadpool(check_allowed)
    # Declaring the file as a parameter would accept the whole upload before checking the login.
    async with request.form(max_files=1, max_fields=0) as form:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise ApiError(422, "file_required", "Choose a file to upload.")
        document = await run_in_threadpool(
            store_upload,
            session,
            storage,
            settings,
            owner_id=user.id,
            knowledge_base_id=kb_id,
            raw_filename=upload.filename or "",
            file=upload.file,
        )
    return await run_in_threadpool(DocumentResponse.from_document, document)


@router.get("/documents")
def list_all_documents(user: CurrentUser, session: SessionDep) -> list[DocumentResponse]:
    """Return documents from every knowledge base. The limit for each user keeps this short."""
    return [
        DocumentResponse.from_document(item) for item in repository.list_owned(session, user.id)
    ]


@router.get("/documents/{document_id}")
def get_document(
    document_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> DocumentResponse:
    return DocumentResponse.from_document(_document_or_404(session, user.id, document_id))


@router.get("/documents/{document_id}/passages")
def list_passages(
    document_id: uuid.UUID,
    user: CurrentUser,
    session: SessionDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PassagePage:
    _document_or_404(session, user.id, document_id)
    total, chunks = repository.list_passages(session, user.id, document_id, offset, limit)
    return PassagePage(total=total, items=[PassageResponse.model_validate(c) for c in chunks])


def content_disposition(filename: str) -> str:
    """An attachment header that keeps any file name intact, the way browsers expect it."""
    fallback = re.sub(r"[^A-Za-z0-9 ._()-]", "_", filename)
    return f"attachment; filename=\"{fallback}\"; filename*=utf-8''{quote(filename)}"


@router.get("/documents/{document_id}/file", response_class=Response)
def download_document(
    document_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> Response:
    document = _document_or_404(session, user.id, document_id)
    # The connection is not needed while the file is read.
    session.commit()
    data = storage.read(document.storage_key)
    if data is None:
        raise ApiError(404, "file_missing", "The original file is no longer available.")
    # Always a download of plain bytes, so a hostile file never runs as a page on this site.
    return Response(
        data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": content_disposition(document.filename),
            "Content-Security-Policy": "sandbox",
        },
    )


@router.post("/documents/{document_id}/retry")
def retry_document(
    document_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> DocumentResponse:
    document = _document_or_404(session, user.id, document_id, lock=True)
    if document.status != DocumentStatus.FAILED:
        raise ApiError(409, "not_failed", "Only a document that failed can be tried again.")
    document.status = DocumentStatus.QUEUED
    document.failure_code = None
    session.add(IngestionJob(document_id=document.id))
    session.commit()
    return DocumentResponse.from_document(document)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> None:
    key = repository.delete_owned(session, user.id, document_id)
    if key is None:
        raise _not_found()
    session.commit()
    storage.delete(key)
