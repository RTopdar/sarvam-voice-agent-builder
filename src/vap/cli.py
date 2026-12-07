"""Operator command line. Run it as `python -m vap.cli <command>` to create or promote an admin user,
insert the default price table, or seed the demo app. Each command opens and disposes its own engine."""

import argparse
import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from vap.core.config import get_settings
from vap.core.security import hash_password
from vap.db.engine import make_engine, make_session_factory
from vap.models.user import User
from vap.repositories import users
from vap.schemas.user import UserCreate
from vap.seed.demo import seed_bengali_agent, seed_demo
from vap.seed.prices import seed_prices

log = structlog.get_logger()


async def create_admin(
    session: AsyncSession, email: str, password: str, *, reset_password: bool = False
) -> User:
    """Create a superuser, or promote and reactivate an existing user with that email.

    An existing user keeps their password unless `reset_password` is set.
    """
    payload = UserCreate(email=email, password=password)
    user = await users.get_by_email(session, payload.email)
    if user is None:
        user = User(email=payload.email, hashed_password=hash_password(payload.password))
    elif reset_password:
        user.hashed_password = hash_password(payload.password)
    user.is_superuser = True
    user.is_active = True
    session.add(user)
    await session.commit()
    log.info("admin_ready", user_id=str(user.id), email=user.email, password_reset=reset_password)
    return user


async def _run_create_admin(email: str, password: str, *, reset_password: bool) -> None:
    engine = make_engine(get_settings().database_url)
    try:
        async with make_session_factory(engine)() as session:
            await create_admin(session, email, password, reset_password=reset_password)
    finally:
        await engine.dispose()


async def _seed_prices(session_factory: async_sessionmaker[AsyncSession]) -> int:
    async with session_factory() as session:
        return await seed_prices(session)


async def _run_seed_prices() -> None:
    engine = make_engine(get_settings().database_url)
    try:
        await _seed_prices(make_session_factory(engine))
    finally:
        await engine.dispose()


async def _seed_demo(session_factory: async_sessionmaker[AsyncSession]) -> dict[str, int]:
    async with session_factory() as session:
        counts = await seed_demo(session)
        # runs on every seed so demos seeded before the Bengali agent existed get it too
        counts["agents"] += await seed_bengali_agent(session)
        return counts


async def _run_seed_demo() -> None:
    engine = make_engine(get_settings().database_url)
    try:
        await _seed_demo(make_session_factory(engine))
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    """Parse the sub-command from argv (or the process arguments) and run it."""
    parser = argparse.ArgumentParser(prog="vap")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="create or promote an admin user")
    admin.add_argument("--email", required=True)
    # passed on the command line, so it can appear in shell history and process lists
    admin.add_argument("--password", required=True)
    admin.add_argument(
        "--reset-password", action="store_true", help="also replace the password of an existing user"
    )
    commands.add_parser("seed-prices", help="insert the default price table rows (idempotent)")
    commands.add_parser("seed-demo", help="create the demo app, agents and templates (idempotent)")
    args = parser.parse_args(argv)
    if args.command == "seed-prices":
        asyncio.run(_run_seed_prices())
        return
    if args.command == "seed-demo":
        asyncio.run(_run_seed_demo())
        return
    asyncio.run(_run_create_admin(args.email, args.password, reset_password=args.reset_password))


if __name__ == "__main__":
    main()
