"""Sign-up, sign-in and token rotation. Refresh tokens are stored as hashes and each one works once.
Reusing a revoked refresh token revokes every session of that user."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID

import jwt
import structlog
from pydantic import ValidationError
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core import security
from vap.core.config import Settings
from vap.core.retry import db_retry
from vap.models.base import new_id
from vap.models.user import RefreshToken, User
from vap.repositories import users as repo
from vap.schemas.user import TokenPair, UserCreate

log = structlog.get_logger()


class AuthError(Exception):
    """Bad credentials / token. Message is safe to return to the client."""


class EmailTaken(Exception):
    """Raised by register when the email already has an account."""
    pass


def _aware(dt: datetime) -> datetime:
    # SQLite (tests) drops tzinfo; Postgres keeps it.
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


async def register(session: AsyncSession, data: UserCreate) -> User:
    """Create a user with a hashed password. Raises EmailTaken if the email is already registered."""
    user = User(
        email=data.email,
        # hashing is deliberately slow; run it off the event loop
        hashed_password=await asyncio.to_thread(security.hash_password, data.password),
        full_name=data.full_name
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise EmailTaken from exc
    log.info("auth.registered", user_id=str(user.id))
    return user


async def _issue_pair(session: AsyncSession, settings: Settings, user_id: UUID) -> TokenPair:
    """Store a new refresh token (as its hash) and return it together with a fresh access token."""
    refresh_id = new_id()
    refresh, expires = security.encode_token(settings, user_id=user_id, jti=refresh_id, kind="refresh")
    session.add(
        RefreshToken(
            id=refresh_id, user_id=user_id, token_hash=security.hash_token(refresh), expires_at=expires
        )
    )
    await session.commit()
    access, _ = security.encode_token(settings, user_id=user_id, jti=new_id(), kind="access")
    return TokenPair(access_token=access, refresh_token=refresh)


@db_retry  # login's first statement, so a rollback loses nothing
async def _find_by_email(session: AsyncSession, email: str) -> User | None:
    return await repo.get_by_email(session, email)


async def login(session: AsyncSession, settings: Settings, email: str, password: str) -> TokenPair:
    """Check the email and password and issue a token pair. Every failure gets the same message, so the
    response does not reveal which emails have accounts.
    """
    user = await _find_by_email(session, email.strip().lower())
    # still verify when the email is unknown, so response time does not reveal which emails exist
    ok = await asyncio.to_thread(
        security.verify_password, password, user.hashed_password if user else security.DUMMY_HASH
    )
    if not (user and ok and user.is_active):
        log.warning("auth.login_failed")
        raise AuthError("Incorrect email or password")
    log.info("auth.login_succeeded", user_id=str(user.id))
    return await _issue_pair(session, settings, user.id)


async def refresh(session: AsyncSession, settings: Settings, token: str) -> TokenPair:
    """Rotate a refresh token: revoke it and issue a new pair. Any failure raises AuthError with the same
    message."""
    try:
        claims = security.decode_token(settings, token, "refresh")
    except (jwt.PyJWTError, ValidationError) as exc:
        raise AuthError("Invalid refresh token") from exc
    row = await repo.get_refresh_token(session, claims.jti)
    if row is None or row.token_hash != security.hash_token(token):
        raise AuthError("Invalid refresh token")
    if row.revoked_at is not None:
        # A rotated token was replayed: assume theft, kill the whole family.
        await revoke_all_for_user(session, row.user_id)
        log.warning("auth.refresh_reuse_detected", user_id=str(row.user_id))
        raise AuthError("Invalid refresh token")
    if _aware(row.expires_at) <= datetime.now(UTC):
        raise AuthError("Invalid refresh token")
    user = await repo.get_by_id(session, row.user_id)
    if user is None or not user.is_active:
        raise AuthError("Invalid refresh token")
    # Conditional update: of two concurrent refreshes with the same token only one revokes the row.
    won = await session.execute(
        update(RefreshToken)  # type: ignore[arg-type]
        .where(RefreshToken.id == row.id, RefreshToken.revoked_at.is_(None))  # type: ignore[union-attr]
        .values(revoked_at=datetime.now(UTC))
    )
    if won.rowcount == 0:  # type: ignore[attr-defined]
        await revoke_all_for_user(session, row.user_id)
        log.warning("auth.refresh_reuse_detected", user_id=str(row.user_id))
        raise AuthError("Invalid refresh token")
    return await _issue_pair(session, settings, user.id)  # commits the revoke too


async def logout(session: AsyncSession, settings: Settings, token: str) -> None:
    """Revoke one refresh token. A bad or expired token is ignored, because it is already unusable."""
    try:
        claims = security.decode_token(settings, token, "refresh")
    except (jwt.PyJWTError, ValidationError):
        return  # logging out with a dead token is already logged out
    row = await repo.get_refresh_token(session, claims.jti)
    if row and row.revoked_at is None and row.token_hash == security.hash_token(token):
        row.revoked_at = datetime.now(UTC)
        session.add(row)
        await session.commit()


async def revoke_all_for_user(session: AsyncSession, user_id: UUID, *, commit: bool = True) -> None:
    """Revoke every live refresh token of a user. With commit=False the caller's transaction commits it."""
    await session.execute(
        update(RefreshToken)  # type: ignore[arg-type]
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))  # type: ignore[union-attr]
        .values(revoked_at=datetime.now(UTC))
    )
    if commit:
        await session.commit()
