"""Sign-up, sign-in, token refresh and sign-out endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from vap.api.deps import SessionDep, SettingsDep
from vap.api.rate_limit import limit_auth, limit_refresh
from vap.schemas.user import RefreshRequest, TokenPair, UserCreate, UserRead
from vap.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _unauthorized(exc: auth_service.AuthError) -> HTTPException:
    """Build a 401 response with the Bearer challenge header."""
    return HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc), {"WWW-Authenticate": "Bearer"})


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth)],
)
async def register(data: UserCreate, session: SessionDep, settings: SettingsDep) -> UserRead:
    """Create an account. Answers 403 when sign-up is turned off and 409 when the email is taken."""
    if not settings.allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is disabled")
    try:
        user = await auth_service.register(session, data)
    except auth_service.EmailTaken as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from exc
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenPair, dependencies=[Depends(limit_auth)])
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep, settings: SettingsDep
) -> TokenPair:
    """Sign in with email (sent in the username field) and password. Returns an access and a refresh token.
    Answers 401 for a wrong email or password, and 429 after too many attempts.
    """
    try:
        return await auth_service.login(session, settings, form.username, form.password)
    except auth_service.AuthError as exc:
        raise _unauthorized(exc) from exc


@router.post("/refresh", response_model=TokenPair, dependencies=[Depends(limit_refresh)])
async def refresh(data: RefreshRequest, session: SessionDep, settings: SettingsDep) -> TokenPair:
    """Exchange a refresh token for a new token pair. The old refresh token stops working.
    Reusing an old one signs out every session of that user.
    """
    try:
        return await auth_service.refresh(session, settings, data.refresh_token)
    except auth_service.AuthError as exc:
        raise _unauthorized(exc) from exc


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest, session: SessionDep, settings: SettingsDep) -> None:
    """Revoke a refresh token. Unknown or expired tokens are accepted quietly."""
    await auth_service.logout(session, settings, data.refresh_token)
