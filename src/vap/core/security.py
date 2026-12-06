import hashlib
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict

from vap.core.config import Settings

_hasher = PasswordHash.recommended()
# Verified against when the email is unknown, so login timing doesn't reveal which emails exist.
DUMMY_HASH = _hasher.hash("not-a-real-password")
ALGORITHM = "HS256"


class TokenClaims(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sub: UUID
    jti: UUID
    type: Literal["access", "refresh"]
    iat: int
    exp: int


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _hasher.verify(password, hashed)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def encode_token(
    settings: Settings, *, user_id: UUID, jti: UUID, kind: Literal["access", "refresh"]
) -> tuple[str, datetime]:
    ttl = (
        timedelta(minutes=settings.access_token_ttl_min)
        if kind == "access"
        else timedelta(days=settings.refresh_token_ttl_days)
    )
    now = datetime.now(UTC)
    expires = now + ttl
    claims = TokenClaims(
        sub=user_id, jti=jti, type=kind, iat=int(now.timestamp()), exp=int(expires.timestamp())
    )
    token = jwt.encode(claims.model_dump(mode="json"), settings.jwt_secret.get_secret_value(), ALGORITHM)
    return token, expires


def decode_token(settings: Settings, token: str, expected: Literal["access", "refresh"]) -> TokenClaims:
    """Raises jwt.PyJWTError or pydantic.ValidationError on any invalid token."""
    raw = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[ALGORITHM],
        options={"require": ["exp", "iat", "sub", "jti"]},
    )
    claims = TokenClaims.model_validate(raw)
    if claims.type != expected:
        raise jwt.InvalidTokenError("wrong token type")
    return claims
