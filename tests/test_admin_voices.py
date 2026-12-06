import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from vap.core.sarvam_langs import SUPPORTED_LANGUAGE_CODES
from vap.core.sarvam_voices import TTS_LANGUAGES
from vap.schemas.sarvam_config import VoiceConfig

URL = "/api/v1/admin/voices"
V4 = "bulbul:v4-flash"


async def _get(client: AsyncClient, headers: dict[str, str], **params: str) -> list[dict]:
    r = await client.get(URL, params=params, headers=headers)
    assert r.status_code == 200
    return r.json()


async def test_bengali_has_roopa(client: AsyncClient, admin_headers: dict[str, str]) -> None:
    rows = await _get(client, admin_headers, model=V4, language="bn-IN")
    assert "roopa_bn_conversational" in {r["speaker"] for r in rows}
    assert all("bn-IN" in r["languages"] for r in rows)


async def test_english_list_not_empty_and_labelled(client: AsyncClient, admin_headers: dict[str, str]) -> None:
    rows = await _get(client, admin_headers, model=V4, language="en-IN")
    assert rows
    roopa = next(r for r in rows if r["speaker"] == "roopa_en_conversational")
    assert roopa["label"] == "Roopa — English, conversational"
    assert roopa["style"] == "conversational"


async def test_enhi_voice_serves_both_languages(client: AsyncClient, admin_headers: dict[str, str]) -> None:
    for lang in ("en-IN", "hi-IN"):
        rows = await _get(client, admin_headers, model=V4, language=lang)
        assert "ishita_enhi_customer" in {r["speaker"] for r in rows}


@pytest.mark.parametrize("language", sorted(TTS_LANGUAGES))
async def test_v3_speakers_for_every_language(
    client: AsyncClient, admin_headers: dict[str, str], language: str
) -> None:
    rows = await _get(client, admin_headers, model="bulbul:v3", language=language)
    assert "shubh" in {r["speaker"] for r in rows}


async def test_no_language_returns_all(client: AsyncClient, admin_headers: dict[str, str]) -> None:
    assert len(await _get(client, admin_headers, model=V4)) > 100


@pytest.mark.parametrize("params", [{"model": "bulbul:v9"}, {"model": V4, "language": "xx-YY"}, {}])
async def test_bad_query_is_422(client: AsyncClient, admin_headers: dict[str, str], params: dict) -> None:
    assert (await client.get(URL, params=params, headers=admin_headers)).status_code == 422


async def test_non_admin_forbidden(client: AsyncClient, user_headers: dict[str, str]) -> None:
    assert (await client.get(URL, params={"model": V4}, headers=user_headers)).status_code == 403


def test_unknown_speaker_rejected_by_voice_config() -> None:
    with pytest.raises(ValidationError):
        VoiceConfig(model=V4, speaker="nobody_en_made")


def test_tts_languages_are_platform_languages() -> None:
    assert set(TTS_LANGUAGES) <= SUPPORTED_LANGUAGE_CODES
