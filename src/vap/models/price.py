"""Price table: what Sarvam charges, in rupees, per unit of each model on each plan tier, with a date
window. Call costs are computed from these rows in services/ledger_service.py."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Numeric, UniqueConstraint
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import PriceUnit


class Price(IdTimestamps, table=True):
    """One rate for one unit of one model on one plan tier, valid from effective_from to effective_to.
    A null effective_to means the rate has no end date yet.
    """
    __tablename__ = "price"  # type: ignore
    __table_args__ = (UniqueConstraint("model_id", "unit", "plan_tier", "effective_from"),)

    model_id: str
    unit: PriceUnit
    plan_tier: str
    # rupees for ONE unit: one token, one second of speech or one character, depending on unit
    inr_per_unit: Decimal = Field(sa_type=Numeric(18, 8))
    effective_from: date
    effective_to: date | None = None
    source_note: str = ""
