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
    session: Session,
    user_id: uuid.UUID,
    kind: str,
    *,
    per_minute: int,
    per_day: int,
    all_users_per_day: int | None = None,
) -> None:
    """Record one use and commit.

    Raises 429 if the user has reached a limit, or 503 if everyone together has used up the shared
    daily limit.
    """
    now = datetime.now(UTC)
    if all_users_per_day is not None:
        # One at a time for everyone, so the shared count is exact. Only demos set this limit.
        session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(kind, 2))))
        used_by_all = session.scalar(
            select(func.count()).where(UsageEvent.kind == kind, UsageEvent.created_at > now - DAY)
        )
        if (used_by_all or 0) >= all_users_per_day:
            raise daily_limit_reached()
    # One at a time for each user, so parallel requests cannot slip past the count.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 1))))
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
