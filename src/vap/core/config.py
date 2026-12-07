"""Application settings. Values come from environment variables or a .env file in the project root.
Settings is built once (get_settings) and is frozen after that."""

from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Each field is read from the environment variable with the same name
    (case-insensitive). Unknown keys in the .env file are rejected.
    """
    model_config = SettingsConfigDict(env_file=".env", extra="forbid", frozen=True)

    env: Literal["dev", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_ttl_min: int = Field(default=15, gt=0)
    refresh_token_ttl_days: int = Field(default=7, gt=0)

    # open sign-up is a dev convenience: default on in dev, off in prod
    allow_registration: bool = True
    # shortcut: in-memory per-process limiter, see vap.api.rate_limit
    rate_limit_enabled: bool = True

    sarvam_api_key: SecretStr | None = None
    # picks which price rows apply when a call is costed (see seed/prices.py)
    sarvam_plan_tier: Literal["pay_as_you_go", "pro", "growth", "business"] = "pay_as_you_go"
    # a pause over ~1 s on a phone line reads as a dropped call
    response_gap_budget_ms: int = Field(default=1000, gt=0)

    voice_providers: Literal["sarvam", "stub"] = "sarvam"
    tts_sample_rate: int = 24000  # D-TTS-1: linear16 at 24 kHz plays as-is in the browser
    stt_stream_type: Literal["fast", "balanced"] = "fast"  # D-STT-6

    max_tool_calls_per_turn: int = Field(default=5, gt=0)
    max_tool_calls_per_conversation: int = Field(default=20, gt=0)
    max_model_calls_per_turn: int = Field(default=4, gt=0)
    max_handoffs_per_conversation: int = Field(default=6, gt=0)
    tool_loop_repeat_limit: int = Field(default=2, gt=0)

    vad_threshold: float = Field(default=0.5, gt=0, lt=1)
    vad_preroll_ms: int = Field(default=400, ge=0)
    vad_hangover_ms: int = Field(default=700, gt=0)
    vad_min_speech_ms: int = Field(default=120, gt=0)

    voice_max_call_s: int = Field(default=900, gt=0)
    voice_idle_timeout_s: int = Field(default=60, gt=0)  # no caller speech
    barge_in_min_speech_ms: int = Field(default=300, gt=0)  # shorter than this reads as echo or a cough
    voice_max_concurrent_calls: int = Field(default=5, gt=0)
    voice_max_calls_per_user: int = Field(default=2, gt=0)  # one account cannot take every call slot
    voice_auth_timeout_s: int = Field(default=5, gt=0)
    voice_max_frame_bytes: int = Field(default=16000, gt=0)
    voice_max_preauth_sockets: int = Field(default=20, gt=0)  # sockets still waiting to authenticate
    auth_recheck_s: int = Field(default=60, gt=0)  # a live call re-checks its user is still active
    ws_allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    auth_expiring_lead_s: int = Field(default=60, gt=0)  # warn the client this long before the token expires

    langfuse_host: str = "http://localhost:3000"
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None

    @model_validator(mode="before")
    @classmethod
    def _registration_default(cls, data: Any) -> Any:
        """Default allow_registration from the environment: on in dev, off in prod, unless set explicitly."""
        if isinstance(data, dict) and "allow_registration" not in data:
            data = {**data, "allow_registration": data.get("env", "dev") == "dev"}
        return data

    @field_validator("jwt_secret")
    @classmethod
    def _no_placeholder_secret(cls, value: SecretStr) -> SecretStr:
        """Refuse to start with the placeholder JWT secret (any value containing 'change-me')."""
        if "change-me" in value.get_secret_value():
            raise ValueError("JWT_SECRET is still the placeholder; generate one with `openssl rand -hex 32`")
        return value

    @property
    def langfuse_enabled(self) -> bool:
        """True only when both Langfuse keys are set and non-empty."""
        return bool(
            self.langfuse_public_key
            and self.langfuse_public_key.get_secret_value()
            and self.langfuse_secret_key
            and self.langfuse_secret_key.get_secret_value()
        )


@lru_cache
def get_settings() -> Settings:
    """Return the shared Settings instance, created on first call."""
    return Settings()  # type: ignore[call-arg]  # fields come from env
