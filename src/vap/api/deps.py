"""Shared request dependencies: the database session, settings, the signed-in user and the superuser
check. Routes declare these as parameters and FastAPI fills them in for each request."""

from collections.abc import AsyncIterator
from typing import Annotated

import jwt
import structlog
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core import security
from vap.core.config import Settings
from vap.core.retry import db_retry
from vap.models.user import User
from vap.repositories import users as repo

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_settings(request: Request) -> Settings:
    """Settings loaded at startup (see main.py)."""
    return request.app.state.settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One database session per request, closed when the request ends."""
    async with request.app.state.session_factory() as session:
        yield session


# dependency aliases: routes take these as parameters
SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


class InvalidCredentials(Exception):
    """Bad, expired or wrong-type token, or the user is gone or inactive."""


@db_retry  # always the first statement on its session
async def authenticate_access_token(
    session: AsyncSession, settings: Settings, token: str
) -> tuple[User, security.TokenClaims]:
    """Validate an access token and return its user and claims.
    Raises InvalidCredentials for a bad token, an unknown user or an inactive user.
    """
    try:
        claims = security.decode_token(settings, token, "access")
    except (jwt.PyJWTError, ValidationError) as exc:
        raise InvalidCredentials from exc
    user = await repo.get_by_id(session, claims.sub)
    if user is None or not user.is_active:
        raise InvalidCredentials
    return user, claims


async def get_current_user(
    token: Annotated[str, Depends(oauth2)], settings: SettingsDep, session: SessionDep
) -> User:
    """Require a valid access token and return its user. Answers 401 otherwise.
    Adds the user id to the log context.
    """
    try:
        user, _ = await authenticate_access_token(session, settings, token)
    except InvalidCredentials as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid credentials", {"WWW-Authenticate": "Bearer"}
        ) from exc
    structlog.contextvars.bind_contextvars(user_id=str(user.id))
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_superuser(user: CurrentUser) -> User:
    """Allow only superusers. Everyone else gets 403."""
    if not user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Superuser only")
    return user
