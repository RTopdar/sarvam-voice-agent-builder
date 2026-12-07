"""Admin endpoints for the price table."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from vap.api.deps import SessionDep
from vap.models.enums import PriceUnit
from vap.schemas.price import PlanTier, PriceCreate, PriceRead, PriceUpdate
from vap.services import price_service as service

router = APIRouter(prefix="/prices", tags=["admin-prices"])


@router.get("", response_model=list[PriceRead])
async def list_prices(
    session: SessionDep,
    model_id: str | None = None,
    plan_tier: PlanTier | None = None,
    unit: PriceUnit | None = None,
) -> list[PriceRead]:
    """List price rows, optionally filtered by model, plan tier or unit."""
    rows = await service.list_prices(session, model_id, plan_tier, unit)
    return [PriceRead.model_validate(row) for row in rows]


@router.post("", response_model=PriceRead, status_code=status.HTTP_201_CREATED)
async def create_price(data: PriceCreate, session: SessionDep) -> PriceRead:
    """Add a price row. Answers 409 when a row already exists for the same model, unit, tier and start
    date."""
    try:
        price = await service.create_price(session, data)
    except service.PriceKeyTaken as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Price already exists for this key") from exc
    return PriceRead.model_validate(price)


@router.patch("/{price_id}", response_model=PriceRead)
async def update_price(price_id: UUID, data: PriceUpdate, session: SessionDep) -> PriceRead:
    """Change a price's rate, end date or note. Answers 422 when the end date is before the start date."""
    try:
        price = await service.update_price(session, price_id, data)
    except service.PriceNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Price not found") from exc
    except service.InvalidPriceWindow as exc:
        detail = "effective_to is before effective_from"
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail) from exc
    return PriceRead.model_validate(price)
