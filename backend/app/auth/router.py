from datetime import timedelta

from fastapi import APIRouter, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import CurrentUser, SessionToken, SettingsDep
from app.auth.models import User
from app.auth.passwords import hash_password, verify_password
from app.auth.schemas import LogInRequest, SignUpRequest, UserResponse
from app.auth.sessions import (
    clear_session_cookie,
    create_session,
    revoke_session,
    set_session_cookie,
)
from app.auth.throttle import clear_login_attempts, client_key, record_attempt
from app.core.database import SessionDep
from app.core.errors import ApiError

router = APIRouter(prefix="/auth", tags=["auth"])


def _client(request: Request) -> str:
    return client_key(request.client.host if request.client else None)


@router.post("/signup", status_code=201)
def sign_up(
    body: SignUpRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    token: SessionToken = None,
) -> UserResponse:
    record_attempt(session, "signup", _client(request), body.email)
    user = User(
        email=body.email,
        name=body.name,
        password_hash=hash_password(body.password.get_secret_value()),
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ApiError(409, "email_taken", "An account with this email already exists.") from exc
    if token:
        revoke_session(session, token)
    new_token = create_session(session, user.id, timedelta(days=settings.session_days))
    session.commit()
    set_session_cookie(response, new_token, settings)
    return UserResponse.model_validate(user)


@router.post("/login")
def log_in(
    body: LogInRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    token: SessionToken = None,
) -> UserResponse:
    client = _client(request)
    record_attempt(session, "login", client, body.email)
    user = session.scalar(select(User).where(User.email == body.email))
    # Returns the connection to the pool, so slow hashing cannot use them all up.
    session.commit()
    password = body.password.get_secret_value()
    # The hash is checked even for an unknown email, so both failures take the same time.
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise ApiError(401, "invalid_credentials", "The email or password is incorrect.")

    clear_login_attempts(session, client, body.email)
    if token:
        revoke_session(session, token)
    new_token = create_session(session, user.id, timedelta(days=settings.session_days))
    session.commit()
    set_session_cookie(response, new_token, settings)
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=204)
def log_out(
    response: Response, session: SessionDep, settings: SettingsDep, token: SessionToken = None
) -> None:
    if token:
        revoke_session(session, token)
        session.commit()
    clear_session_cookie(response, settings)


@router.get("/me")
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
