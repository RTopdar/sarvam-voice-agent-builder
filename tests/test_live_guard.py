from decimal import Decimal

import pytest
from scripts.live._guard import SpendCapExceeded, SpendGuard, require_live


def _guard(max_tts_chars: int = 100) -> SpendGuard:
    return SpendGuard(Decimal("10"), max_audio_s=60, max_tts_chars=max_tts_chars, max_llm_calls=2)


def test_guard_blocks_before_crossing_char_cap() -> None:
    guard = _guard()
    guard.charge_tts(60)
    before = guard.spent_inr
    with pytest.raises(SpendCapExceeded):
        guard.charge_tts(50)
    assert guard.spent_inr == before


def test_guard_inr_tally_uses_tts_price() -> None:
    guard = _guard(max_tts_chars=2000)
    guard.charge_tts(1000)
    assert guard.spent_inr == Decimal("2.00")


def test_guard_blocks_on_inr_cap() -> None:
    guard = SpendGuard(Decimal("1"), max_audio_s=60, max_tts_chars=2000, max_llm_calls=2)
    with pytest.raises(SpendCapExceeded):
        guard.charge_tts(1000)


def test_guard_blocks_stt_seconds_and_llm_calls() -> None:
    guard = _guard()
    guard.charge_stt(60)
    with pytest.raises(SpendCapExceeded):
        guard.charge_stt(1)
    guard.charge_llm(2)
    with pytest.raises(SpendCapExceeded):
        guard.charge_llm()


def test_require_live_exits_zero_without_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VAP_LIVE", raising=False)
    with pytest.raises(SystemExit) as exc:
        require_live("x")
    assert exc.value.code == 0


def test_require_live_never_prints_key(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VAP_LIVE", "1")
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test-secret-value")
    assert require_live("x") == "sk-test-secret-value"
    out = capsys.readouterr()
    assert "sk-test-secret-value" not in out.out + out.err
