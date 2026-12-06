from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.agent import Agent
from vap.models.app import App
from vap.models.enums import PriceUnit
from vap.models.price import Price


def _agent(app_id, slug: str = "support") -> Agent:  # noqa: ANN001
    return Agent(app_id=app_id, name="A", slug=slug, description="d", instructions="i")


async def test_agent_slug_unique_per_app_not_global(session: AsyncSession) -> None:
    app1, app2 = App(name="One", slug="one"), App(name="Two", slug="two")
    session.add_all([app1, app2])
    await session.commit()
    session.add_all([_agent(app1.id), _agent(app2.id)])
    await session.commit()
    session.add(_agent(app1.id))
    with pytest.raises(IntegrityError):
        await session.commit()


async def test_price_unique_key(session: AsyncSession) -> None:
    def price() -> Price:
        return Price(
            model_id="m",
            unit=PriceUnit.token_in,
            plan_tier="free",
            inr_per_unit=Decimal("0.00001234"),
            effective_from=date(2026, 1, 1),
        )

    session.add(price())
    await session.commit()
    session.add(price())
    with pytest.raises(IntegrityError):
        await session.commit()
