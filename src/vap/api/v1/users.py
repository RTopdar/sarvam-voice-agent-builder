from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from vap.api.deps import CurrentUser, SessionDep, require_superuser
from vap.repositories import users as repo
from vap.schemas.user import UserRead, UserUpdate
from vap.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.patch("/me", response_model=UserRead)
async def update_me(data: UserUpdate, user: CurrentUser, session: SessionDep) -> UserRead:
    return UserRead.model_validate(await user_service.update_user(session, user, data))


@router.get("/{user_id}", response_model=UserRead, dependencies=[Depends(require_superuser)])
async def get_user(user_id: UUID, session: SessionDep) -> UserRead:
    user = await repo.get_by_id(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead, dependencies=[Depends(require_superuser)])
async def update_user(user_id: UUID, data: UserUpdate, session: SessionDep) -> UserRead:
    user = await repo.get_by_id(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return UserRead.model_validate(await user_service.update_user(session, user, data))


@router.delete(
    "/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_superuser)]
)
async def deactivate_user(user_id: UUID, session: SessionDep) -> None:
    user = await repo.get_by_id(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    user.is_active = False  # soft delete keeps FK history intact
    session.add(user)
    await session.commit()
