"""Limits on login and sign-up attempts, stored in PostgreSQL so all API processes share them."""

import ipaddress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import Request
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.orm import Session

from app.auth.models import AuthAttempt, User
from app.core.errors import ApiError

Kind = Literal["login", "signup"]


@dataclass(frozen=True)
class Limit:
    attempts: int
    window: timedelta
    per_email: bool


# The per-email limit also includes the client, so a stranger cannot lock someone else out.
LIMITS: dict[Kind, tuple[Limit, ...]] = {
    "login": (
        Limit(5, timedelta(minutes=15), per_email=True),
        Limit(30, timedelta(minutes=15), per_email=False),
    ),
    "signup": (Limit(10, timedelta(hours=1), per_email=False),),
}
RETENTION = max(limit.window for limits in LIMITS.values() for limit in limits)


def client_key(host: str | None) -> str:
    """Group IPv6 clients by /64, since one customer usually controls that whole range."""
    try:
        address = ipaddress.ip_address(host or "")
    except ValueError:
        return (host or "unknown")[:64]
    if isinstance(address, ipaddress.IPv6Address):
        return str(ipaddress.ip_network((address.packed, 64), strict=False))
    return str(address)


def request_client(request: Request) -> str:
    """The visitor's address, grouped as client_key describes.

    Behind a proxy, every connection comes from the proxy, so the address is read from the header
    that the proxy sets, when one is configured. Only set it when every request passes the proxy.
    """
    header = request.app.state.settings.client_ip_header
    if header:
        forwarded = request.headers.get(header, "").split(",")[0].strip()
        if forwarded:
            return client_key(forwarded)
    return client_key(request.client.host if request.client else None)


def check_signups_today(session: Session, allowed: int) -> None:
    """Raise 503 once the shared number of new accounts for the last day is used up."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("signup", 3))))
    made = session.scalar(
        select(func.count()).where(User.created_at > func.now() - timedelta(days=1))
    )
    if (made or 0) >= allowed:
        raise ApiError(
            503,
            "signups_closed",
            "Knowra has reached its number of new accounts for today. Please try again tomorrow.",
        )


def record_attempt(session: Session, kind: Kind, client: str, email: str) -> None:
    """Record an attempt and commit, or raise 429 if the client has used up a limit.

    This runs before the password is checked, and one at a time per client, so parallel
    requests cannot slip past the count.
    """
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(client, 0))))
    now = datetime.now(UTC)
    for limit in LIMITS[kind]:
        filters: list[ColumnElement[bool]] = [
            AuthAttempt.kind == kind,
            AuthAttempt.client == client,
            AuthAttempt.created_at > now - limit.window,
        ]
        if limit.per_email:
            filters.append(AuthAttempt.email == email)
        used, oldest = session.execute(
            select(func.count(), func.min(AuthAttempt.created_at)).where(*filters)
        ).one()
        if used >= limit.attempts:
            wait = int((oldest + limit.window - now).total_seconds()) + 1
            raise ApiError(
                429,
                "too_many_attempts",
                "Too many attempts. Please wait a few minutes and try again.",
                headers={"Retry-After": str(wait)},
            )

    session.add(AuthAttempt(kind=kind, client=client, email=email, created_at=now))
    expired = (
        select(AuthAttempt.id)
        .where(AuthAttempt.created_at < now - RETENTION)
        .limit(500)
        .with_for_update(skip_locked=True)
    )
    session.execute(
        delete(AuthAttempt).where(AuthAttempt.id.in_(expired)),
        execution_options={"synchronize_session": False},
    )
    session.commit()


def clear_login_attempts(session: Session, client: str, email: str) -> None:
    session.execute(
        delete(AuthAttempt).where(
            AuthAttempt.kind == "login", AuthAttempt.client == client, AuthAttempt.email == email
        )
    )
