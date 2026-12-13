"""Changes a logged-in user makes to their own account."""

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser, SessionToken, SettingsDep
from app.auth.models import User
from app.auth.passwords import hash_password, verify_password
from app.auth.schemas import GivenPassword, NewPassword, UserResponse
from app.auth.sessions import clear_session_cookie, revoke_other_sessions
from app.auth.throttle import clear_login_attempts, record_attempt, request_client
from app.core.database import SessionDep
from app.core.errors import ApiError
from app.core.fields import ShortText
from app.core.storage import StorageDep
from app.documents.models import Document
from app.knowledge_bases.models import KnowledgeBase

router = APIRouter(prefix="/account", tags=["account"])


class ProfileUpdate(BaseModel):
    name: ShortText


class PasswordChange(BaseModel):
    current_password: GivenPassword
    new_password: NewPassword


class AccountDeletion(BaseModel):
    password: GivenPassword


def _confirm_password(session: Session, request: Request, user: User, password: SecretStr) -> None:
    """Check the password again, so an unlocked computer is not enough to take over an account."""
    client = request_client(request)
    # Shares the login limits, so this is not another way to guess a password.
    record_attempt(session, "login", client, user.email)
    if not verify_password(password.get_secret_value(), user.password_hash):
        raise ApiError(403, "wrong_password", "This password is incorrect.")
    clear_login_attempts(session, client, user.email)


@router.patch("")
def update_profile(body: ProfileUpdate, user: CurrentUser, session: SessionDep) -> UserResponse:
    user.name = body.name
    session.commit()
    return UserResponse.model_validate(user)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChange,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    token: SessionToken = None,
) -> None:
    _confirm_password(session, request, user, body.current_password)
    user.password_hash = hash_password(body.new_password.get_secret_value())
    # Whoever knew the old password may still be logged in somewhere.
    revoke_other_sessions(session, user.id, token or "")
    session.commit()


@router.post("/delete", status_code=204)
def delete_account(
    body: AccountDeletion,
    request: Request,
    response: Response,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
) -> None:
    _confirm_password(session, request, user, body.password)
    # The locks make new knowledge bases and uploads in progress wait, so no file is missed.
    session.execute(select(User.id).where(User.id == user.id).with_for_update())
    session.execute(
        select(KnowledgeBase.id).where(KnowledgeBase.owner_id == user.id).with_for_update()
    )
    keys = session.scalars(select(Document.storage_key).where(Document.owner_id == user.id)).all()
    # The database removes everything that belongs to the user with it.
    session.execute(delete(User).where(User.id == user.id))
    session.commit()
    for key in keys:
        storage.delete(key)
    clear_session_cookie(response, settings)
