"""Limits for each user on actions that call a paid API."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.usage.models import UsageEvent

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)


def daily_limit_reached() -> ApiError:
    """The AI service's own limit, which everyone who uses this installation shares."""
    return ApiError(
        503,
        "daily_limit_reached",
        "Knowra has used up its AI allowance for today. Please try again tomorrow.",
    )


def record_usage(
    session: Session, user_id: uuid.UUID, kind: str, *, per_minute: int, per_day: int
) -> None:
    """Record one use and commit, or raise 429 if the user has reached a limit."""
    # One at a time for each user, so parallel requests cannot slip past the count.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 1))))
    now = datetime.now(UTC)
    mine = (UsageEvent.user_id == user_id, UsageEvent.kind == kind)
    for allowed, window in ((per_minute, MINUTE), (per_day, DAY)):
        used, oldest = session.execute(
            select(func.count(), func.min(UsageEvent.created_at)).where(
                *mine, UsageEvent.created_at > now - window
            )
        ).one()
        if used >= allowed:
            wait = int((oldest + window - now).total_seconds()) + 1
            raise ApiError(
                429,
                "too_many_requests",
                "You have reached the limit for now. Please try again "
                + ("in a minute." if window == MINUTE else "tomorrow."),
                headers={"Retry-After": str(wait)},
            )
    session.execute(delete(UsageEvent).where(*mine, UsageEvent.created_at <= now - DAY))
    session.add(UsageEvent(user_id=user_id, kind=kind, created_at=now))
    session.commit()
