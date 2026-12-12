"""Liveness (the process is up) and readiness (its dependencies are usable) checks."""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    status: Literal["ready"] = "ready"
    database: Literal["ok"] = "ok"
    vector_search: Literal["ok"] = "ok"


@router.get("/live")
def live() -> Liveness:
    return Liveness()


@router.get("/ready", responses={503: {"description": "A dependency is unavailable"}})
def ready(session: Annotated[Session, Depends(get_session)]) -> Readiness:
    try:
        # Runs a real vector operation, so a missing extension fails the check.
        distance = session.scalar(text("SELECT '[1,0]'::vector <=> '[1,0]'::vector"))
        migrated = session.scalar(text("SELECT count(*) FROM alembic_version"))
    except SQLAlchemyError as exc:
        # The driver's message can name hosts and users, so only its type is logged.
        logger.warning("Readiness check failed: %s", type(exc).__name__)
        raise HTTPException(503, "The database is not ready.") from exc
    if distance != 0 or not migrated:
        raise HTTPException(503, "The database is not ready.")
    return Readiness()
