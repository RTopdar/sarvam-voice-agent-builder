from sqlalchemy.ext.asyncio import AsyncSession

from vap.cli import create_admin
from vap.core.security import hash_password, verify_password
from vap.models.user import User
from vap.repositories import users
from vap.schemas.user import UserUpdate

PASSWORD = "correct-horse-battery"


async def test_create_admin_creates_superuser(session: AsyncSession) -> None:
    user = await create_admin(session, "Admin@Example.com", PASSWORD)

    assert user.is_superuser
    assert user.email == "admin@example.com"
    assert verify_password(PASSWORD, user.hashed_password)


async def test_create_admin_promotes_existing_user(session: AsyncSession) -> None:
    session.add(User(email="ada@example.com", hashed_password=hash_password("old-password-1")))
    await session.commit()

    user = await create_admin(session, "ada@example.com", PASSWORD)

    stored = await users.get_by_email(session, "ada@example.com")
    assert stored is not None
    assert stored.id == user.id
    assert stored.is_superuser
    assert verify_password("old-password-1", stored.hashed_password)


async def test_create_admin_promote_keeps_existing_password(session: AsyncSession) -> None:
    session.add(User(email="ada@example.com", hashed_password=hash_password("old-password-1")))
    await session.commit()

    await create_admin(session, "ada@example.com", PASSWORD)

    stored = await users.get_by_email(session, "ada@example.com")
    assert stored is not None
    assert verify_password("old-password-1", stored.hashed_password)
    assert not verify_password(PASSWORD, stored.hashed_password)


async def test_create_admin_reset_password_flag_changes_password(session: AsyncSession) -> None:
    session.add(User(email="ada@example.com", hashed_password=hash_password("old-password-1")))
    await session.commit()

    await create_admin(session, "ada@example.com", PASSWORD, reset_password=True)

    stored = await users.get_by_email(session, "ada@example.com")
    assert stored is not None
    assert verify_password(PASSWORD, stored.hashed_password)


async def test_create_admin_reactivates_inactive_user(session: AsyncSession) -> None:
    session.add(User(email="ada@example.com", hashed_password=hash_password("old-password-1"), is_active=False))
    await session.commit()

    await create_admin(session, "ada@example.com", PASSWORD)

    stored = await users.get_by_email(session, "ada@example.com")
    assert stored is not None
    assert stored.is_active


def test_user_update_preferred_language() -> None:
    data = UserUpdate(preferred_language="hi-IN")

    assert data.model_dump(exclude_unset=True) == {"preferred_language": "hi-IN"}
