from datetime import date
from decimal import Decimal

from sqlalchemy import Numeric, UniqueConstraint
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import PriceUnit


class Price(IdTimestamps, table=True):
    __tablename__ = "price"  # type: ignore
    __table_args__ = (UniqueConstraint("model_id", "unit", "plan_tier", "effective_from"),)

    model_id: str
    unit: PriceUnit
    plan_tier: str
    inr_per_unit: Decimal = Field(sa_type=Numeric(18, 8))
    effective_from: date
    effective_to: date | None = None
    source_note: str = ""
