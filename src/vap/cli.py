import argparse
import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.config import get_settings
from vap.core.security import hash_password
from vap.db.engine import make_engine, make_session_factory
from vap.models.user import User
from vap.repositories import users
from vap.schemas.user import UserCreate

log = structlog.get_logger()


async def create_admin(session: AsyncSession, email: str, password: str) -> User:
    """Create a superuser, or promote and re-password an existing user with that email."""
    payload = UserCreate(email=email, password=password)
    user = await users.get_by_email(session, payload.email)
    if user is None:
        user = User(email=payload.email, hashed_password=hash_password(payload.password))
    else:
        user.hashed_password = hash_password(payload.password)
    user.is_superuser = True
    session.add(user)
    await session.commit()
    log.info("admin_ready", user_id=str(user.id), email=user.email)
    return user


async def _run_create_admin(email: str, password: str) -> None:
    engine = make_engine(get_settings().database_url)
    try:
        async with make_session_factory(engine)() as session:
            await create_admin(session, email, password)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="vap")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="create or promote an admin user")
    admin.add_argument("--email", required=True)
    admin.add_argument("--password", required=True)
    args = parser.parse_args(argv)
    asyncio.run(_run_create_admin(args.email, args.password))


if __name__ == "__main__":
    main()
