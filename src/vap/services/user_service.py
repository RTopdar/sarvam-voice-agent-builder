import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.security import hash_password
from vap.models.user import User
from vap.schemas.user import UserUpdate
from vap.services.auth_service import revoke_all_for_user


async def update_user(session: AsyncSession, user: User, data: UserUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)
    password_changed = False
    if (password := changes.pop("password", None)) is not None:
        user.hashed_password = await asyncio.to_thread(hash_password, password)
        password_changed = True
    for key, value in changes.items():
        setattr(user, key, value)
    session.add(user)
    await session.commit()
    if password_changed:
        await revoke_all_for_user(session, user.id)
    return user
