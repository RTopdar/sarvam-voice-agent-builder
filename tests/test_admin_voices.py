from uuid import UUID

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.sarvam_langs import SUPPORTED_LANGUAGE_CODES
from vap.core.sarvam_voices import TTS_LANGUAGES, voices_for
from vap.models.agent import Agent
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


async def test_english_list_not_empty_and_labelled(
    client: AsyncClient, admin_headers: dict[str, str]
) -> None:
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


ALL_VOICES = [(m, v.speaker) for m in (V4, "bulbul:v3") for v in voices_for(m)]


@pytest.mark.parametrize(("model", "speaker"), ALL_VOICES)
def test_every_offered_voice_passes_voice_config(model: str, speaker: str) -> None:
    VoiceConfig(model=model, speaker=speaker)  # type: ignore[arg-type]


def test_voice_config_still_rejects_bad_shape() -> None:
    with pytest.raises(ValidationError):
        VoiceConfig(model=V4, speaker="Bad Name")


AGENTS = "/api/v1/admin/apps/{}/agents"


async def _agent_with_stale_speaker(
    client: AsyncClient, headers: dict[str, str], session: AsyncSession
) -> str:
    app = (await client.post("/api/v1/admin/apps", json={"name": "D", "slug": "demo-app"}, headers=headers)).json()
    body = {"name": "A", "slug": "agent-a", "instructions": "x"}
    agent = (await client.post(AGENTS.format(app["id"]), json=body, headers=headers)).json()
    row = await session.get(Agent, UUID(agent["id"]))
    assert row is not None
    row.voice = {"model": V4, "speaker": "gone_en_voice"}
    session.add(row)
    await session.commit()
    return agent["id"]


async def test_unrelated_edit_ok_with_stale_stored_speaker(
    client: AsyncClient, admin_headers: dict[str, str], session: AsyncSession
) -> None:
    agent_id = await _agent_with_stale_speaker(client, admin_headers, session)
    url = f"/api/v1/admin/agents/{agent_id}"
    same = {"model": V4, "speaker": "gone_en_voice"}
    r = await client.patch(url, json={"name": "B", "voice": same}, headers=admin_headers)
    assert r.status_code == 200


async def test_changing_to_unknown_speaker_is_422(
    client: AsyncClient, admin_headers: dict[str, str], session: AsyncSession
) -> None:
    agent_id = await _agent_with_stale_speaker(client, admin_headers, session)
    voice = {"model": V4, "speaker": "other_en_voice"}
    r = await client.patch(f"/api/v1/admin/agents/{agent_id}", json={"voice": voice}, headers=admin_headers)
    assert r.status_code == 422


async def test_create_with_unknown_speaker_is_422(
    client: AsyncClient, admin_headers: dict[str, str]
) -> None:
    app = (await client.post("/api/v1/admin/apps", json={"name": "D", "slug": "demo-app"}, headers=admin_headers)).json()
    body = {"name": "A", "slug": "agent-a", "voice": {"model": V4, "speaker": "other_en_voice"}}
    assert (await client.post(AGENTS.format(app["id"]), json=body, headers=admin_headers)).status_code == 422


def test_tts_languages_are_platform_languages() -> None:
    assert set(TTS_LANGUAGES) <= SUPPORTED_LANGUAGE_CODES
