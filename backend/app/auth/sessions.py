"""Login sessions. The browser holds a random token and the database holds only its hash."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.models import User, UserSession
from app.core.config import Settings

COOKIE_NAME = "knowra_session"


def _hash_token(token: str) -> bytes:
    # A fast hash is enough: the token is 256 random bits, so it cannot be guessed.
    return hashlib.sha256(token.encode()).digest()


def create_session(session: Session, user_id: uuid.UUID, lifetime: timedelta) -> str:
    now = datetime.now(UTC)
    session.execute(
        delete(UserSession).where(UserSession.user_id == user_id, UserSession.expires_at <= now)
    )
    token = secrets.token_urlsafe(32)
    session.add(
        UserSession(user_id=user_id, token_hash=_hash_token(token), expires_at=now + lifetime)
    )
    return token


def find_user(session: Session, token: str) -> User | None:
    return session.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == _hash_token(token),
            UserSession.expires_at > datetime.now(UTC),
        )
    )


def revoke_session(session: Session, token: str) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == _hash_token(token)))


def revoke_other_sessions(session: Session, user_id: uuid.UUID, token: str) -> None:
    """Log the user out everywhere except where this token is used."""
    session.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id, UserSession.token_hash != _hash_token(token)
        )
    )


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(timedelta(days=settings.session_days).total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        path="/",
    )
