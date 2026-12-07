"""Password hashing and JWT helpers. Passwords use a salted, slow hash. Access and refresh tokens are
HS256-signed JWTs, and only a SHA-256 hash of each refresh token is stored in the database."""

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
    """Claims inside a token. Unknown or missing fields make the token invalid."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    sub: UUID
    jti: UUID
    type: Literal["access", "refresh"]
    iat: int
    exp: int


def hash_password(password: str) -> str:
    """Hash a password for storage."""
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Return True if the password matches the stored hash."""
    return _hasher.verify(password, hashed)


def hash_token(token: str) -> str:
    """SHA-256 hex digest of a token. This is the only form of a refresh token the database holds."""
    return hashlib.sha256(token.encode()).hexdigest()


def encode_token(
    settings: Settings, *, user_id: UUID, jti: UUID, kind: Literal["access", "refresh"]
) -> tuple[str, datetime]:
    """Sign a token for a user. Access tokens last access_token_ttl_min minutes and refresh tokens
    refresh_token_ttl_days days. Returns the token and its expiry time.
    """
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
    """Check the signature, expiry and token type, and return the claims.

    Raises jwt.PyJWTError or pydantic.ValidationError on any invalid token.
    """
    # a token missing any of these claims is rejected even if its signature is valid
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
