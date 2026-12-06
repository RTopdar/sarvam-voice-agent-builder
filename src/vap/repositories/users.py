from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from vap.models.user import RefreshToken, User


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    return (await session.execute(select(User).where(User.email == email))).scalars().first()


async def get_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.get(User, user_id)


async def get_refresh_token(session: AsyncSession, jti: UUID) -> RefreshToken | None:
    return await session.get(RefreshToken, jti)
