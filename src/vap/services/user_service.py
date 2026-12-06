from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.security import hash_password
from vap.models.user import User
from vap.schemas.user import UserUpdate


async def update_user(session: AsyncSession, user: User, data: UserUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)
    if (password := changes.pop("password", None)) is not None:
        user.hashed_password = hash_password(password)
    for key, value in changes.items():
        setattr(user, key, value)
    session.add(user)
    await session.commit()
    return user
