"""Profile updates for the signed-in user. Changing the password also ends the user's refresh sessions."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.security import hash_password
from vap.models.user import User
from vap.schemas.user import UserUpdate
from vap.services.auth_service import revoke_all_for_user


async def update_user(session: AsyncSession, user: User, data: UserUpdate) -> User:
    """Apply the given profile fields and commit. A new password is hashed off the event loop."""
    changes = data.model_dump(exclude_unset=True)
    if (password := changes.pop("password", None)) is not None:
        user.hashed_password = await asyncio.to_thread(hash_password, password)
        await revoke_all_for_user(session, user.id, commit=False)  # same transaction as the new hash
    for key, value in changes.items():
        setattr(user, key, value)
    session.add(user)
    await session.commit()
    return user
