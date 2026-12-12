from typing import Annotated

from fastapi import Cookie, Depends, Request

from app.auth.models import User
from app.auth.sessions import COOKIE_NAME, find_user
from app.core.config import Settings
from app.core.database import SessionDep
from app.core.errors import ApiError

SessionToken = Annotated[str | None, Cookie(alias=COOKIE_NAME, include_in_schema=False)]


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]


def get_current_user(session: SessionDep, token: SessionToken = None) -> User:
    user = find_user(session, token) if token else None
    if user is None:
        raise ApiError(401, "not_authenticated", "Please log in to continue.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
