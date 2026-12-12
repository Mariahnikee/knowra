import uuid

from fastapi import APIRouter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, SettingsDep
from app.core.database import SessionDep
from app.core.errors import ApiError
from app.core.storage import StorageDep
from app.knowledge_bases import repository
from app.knowledge_bases.models import KnowledgeBase
from app.knowledge_bases.schemas import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge bases"])


def _not_found() -> ApiError:
    # The same answer for "missing" and "not yours", so IDs cannot be probed.
    return ApiError(404, "knowledge_base_not_found", "This knowledge base does not exist.")


def _save(session: Session, knowledge_base: KnowledgeBase) -> KnowledgeBaseResponse:
    try:
        session.flush()
    except IntegrityError as exc:
        raise ApiError(
            409, "name_taken", "You already have a knowledge base with this name."
        ) from exc
    session.refresh(knowledge_base)
    result = KnowledgeBaseResponse.model_validate(knowledge_base)
    session.commit()
    return result


@router.get("")
def list_knowledge_bases(user: CurrentUser, session: SessionDep) -> list[KnowledgeBaseResponse]:
    owned = repository.list_owned(session, user.id)
    return [KnowledgeBaseResponse.model_validate(item) for item in owned]


@router.post("", status_code=201)
def create_knowledge_base(
    body: KnowledgeBaseCreate, user: CurrentUser, session: SessionDep, settings: SettingsDep
) -> KnowledgeBaseResponse:
    if repository.count_owned(session, user.id) >= settings.max_knowledge_bases_per_user:
        raise ApiError(409, "limit_reached", "You have reached the limit for knowledge bases.")
    knowledge_base = KnowledgeBase(owner_id=user.id, name=body.name, description=body.description)
    session.add(knowledge_base)
    return _save(session, knowledge_base)


@router.get("/{kb_id}")
def get_knowledge_base(
    kb_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> KnowledgeBaseResponse:
    knowledge_base = repository.get_owned(session, user.id, kb_id)
    if knowledge_base is None:
        raise _not_found()
    return KnowledgeBaseResponse.model_validate(knowledge_base)


@router.patch("/{kb_id}")
def update_knowledge_base(
    kb_id: uuid.UUID, body: KnowledgeBaseUpdate, user: CurrentUser, session: SessionDep
) -> KnowledgeBaseResponse:
    knowledge_base = repository.get_owned(session, user.id, kb_id)
    if knowledge_base is None:
        raise _not_found()
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(knowledge_base, field, value)
    return _save(session, knowledge_base)


@router.delete("/{kb_id}", status_code=204)
def delete_knowledge_base(
    kb_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> None:
    keys = repository.delete_owned(session, user.id, kb_id)
    if keys is None:
        raise _not_found()
    session.commit()
    for key in keys:
        storage.delete(key)
