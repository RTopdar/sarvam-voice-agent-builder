"""Queries on users and refresh tokens."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from vap.models.user import RefreshToken, User


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    """Find a user by email. Emails are stored in lower case, so lower-case the input first."""
    return (await session.execute(select(User).where(User.email == email))).scalars().first()


async def get_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    """Find a user by id. Deactivated users are returned too; callers check is_active."""
    return await session.get(User, user_id)


async def get_refresh_token(session: AsyncSession, jti: UUID) -> RefreshToken | None:
    """Find a refresh token by its id (the jti claim). Revoked and expired rows are returned too."""
    return await session.get(RefreshToken, jti)
