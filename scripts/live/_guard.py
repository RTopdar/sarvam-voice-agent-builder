"""Opt-in gate and spend cap for live Sarvam checks. Never prints or logs the API key."""

import os
import sys
from decimal import Decimal

import structlog

from vap.seed.prices import STT_RUPEES_PER_MINUTE, TTS_V4_FLASH_RUPEES_PER_1000_CHARS

log = structlog.get_logger()

# Pay-as-you-go prices (plan Appendix A / vap.seed.prices)
STT_INR_PER_S = Decimal(STT_RUPEES_PER_MINUTE["pay_as_you_go"]) / 60
TTS_INR_PER_CHAR = Decimal(TTS_V4_FLASH_RUPEES_PER_1000_CHARS["pay_as_you_go"]) / 1000  # bulbul:v4-flash
# shortcut: flat per-call estimate for sarvam-105b-conversations, refine in the LLM spike
LLM_INR_PER_CALL = Decimal("0.05")


class SpendCapExceeded(Exception):
    """A live check tried to spend past its cap; the call was never made."""


class SpendGuard:
    """Running spend for one live check. Every `charge_*` is checked against the cap before the call."""

    def __init__(
        self, max_inr: Decimal, *, max_audio_s: float, max_tts_chars: int, max_llm_calls: int
    ) -> None:
        self._max_inr, self._max_audio_s = max_inr, max_audio_s
        self._max_tts_chars, self._max_llm_calls = max_tts_chars, max_llm_calls
        self._audio_s, self._tts_chars, self._llm_calls = 0.0, 0, 0
        self.spent_inr = Decimal("0")

    def _commit(self, cost: Decimal, over_cap: bool, what: str) -> None:
        """Add the cost, or raise first: a call that would cross a cap is never made."""
        if over_cap or self.spent_inr + cost > self._max_inr:
            raise SpendCapExceeded(f"{what} would cross a cap (spent INR {self.spent_inr})")
        self.spent_inr += cost

    def charge_stt(self, seconds: float) -> None:
        """Charge streamed audio seconds for STT (the billing unit, D-STT-4)."""
        over = self._audio_s + seconds > self._max_audio_s
        self._commit(STT_INR_PER_S * Decimal(str(seconds)), over, "stt")
        self._audio_s += seconds

    def charge_tts(self, chars: int) -> None:
        """Charge TTS characters before they are sent."""
        self._commit(TTS_INR_PER_CHAR * chars, self._tts_chars + chars > self._max_tts_chars, "tts")
        self._tts_chars += chars

    def charge_llm(self, calls: int = 1) -> None:
        """Charge LLM calls at the flat per-call estimate."""
        self._commit(LLM_INR_PER_CALL * calls, self._llm_calls + calls > self._max_llm_calls, "llm")
        self._llm_calls += calls


def require_live(check_name: str) -> str:
    """Return the Sarvam key only when VAP_LIVE=1; otherwise log a skip and exit 0.

    The key comes from the environment first, then from settings. It is never printed.
    """
    if os.environ.get("VAP_LIVE") != "1":
        log.info(f"SKIP {check_name}", reason="VAP_LIVE is not 1")
        sys.exit(0)
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        from vap.core.config import get_settings

        secret = get_settings().sarvam_api_key
        key = secret.get_secret_value() if secret else None
    if not key:
        log.error(f"SKIP {check_name}", reason="no SARVAM_API_KEY")
        sys.exit(0)
    return key
