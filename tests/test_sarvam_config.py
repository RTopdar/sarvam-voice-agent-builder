import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from vap.schemas.agent import AgentCreate
from vap.schemas.models_catalog import ModelInfo
from vap.schemas.sarvam_config import ModelParams, VoiceConfig
from vap.services.model_catalog import CatalogResult, CatalogUnavailable

ADMIN = "/api/v1/admin"


class FakeCatalog:
    def __init__(self, models: list[ModelInfo] | None) -> None:
        self.models = models

    async def get(self, refresh: bool = False) -> CatalogResult:
        if self.models is None:
            raise CatalogUnavailable
        return CatalogResult(self.models, stale=False)


CATALOG = [
    ModelInfo(id="think", reasoning={"efforts": ["low", "high"]}),  # type: ignore[arg-type]
    ModelInfo(id="plain"),
]


@pytest.fixture
async def app_id(client: AsyncClient, admin_headers: dict) -> str:
    r = await client.post(f"{ADMIN}/apps", json={"name": "Demo", "slug": "demo-app"}, headers=admin_headers)
    return r.json()["id"]


async def _post(client: AsyncClient, headers: dict, app_id: str, **extra: object):  # noqa: ANN202
    body = {"name": "A", "slug": "agent-a", "instructions": "Help.", **extra}
    return await client.post(f"{ADMIN}/apps/{app_id}/agents", json=body, headers=headers)


@pytest.mark.parametrize(
    "params",
    [{"temperature": 2.1}, {"top_p": 1.1}, {"max_tokens": 0}, {"max_tokens": 131073}],
)
def test_model_params_ranges_422(params: dict) -> None:
    with pytest.raises(ValidationError):
        ModelParams(**params)


def test_unknown_model_param_key_422() -> None:
    with pytest.raises(ValidationError):
        ModelParams(streaming=True)  # type: ignore[call-arg]


def test_voice_v4_speaker_with_v3_model_422() -> None:
    with pytest.raises(ValidationError, match=r"bulbul:v3.*simran_en_customer"):
        VoiceConfig(model="bulbul:v3", speaker="simran_en_customer")


def test_voice_v3_speaker_with_v4_model_422() -> None:
    with pytest.raises(ValidationError, match="bulbul:v4-flash"):
        VoiceConfig(model="bulbul:v4-flash", speaker="shubh")


def test_voice_v3_short_name_ok() -> None:
    assert VoiceConfig(model="bulbul:v3", speaker="shubh", pace=1.0).speaker == "shubh"


@pytest.mark.parametrize("pace", [0.4, 2.1])
def test_voice_pace_out_of_range_422(pace: float) -> None:
    with pytest.raises(ValidationError):
        VoiceConfig(model="bulbul:v3", speaker="shubh", pace=pace)


def test_pitch_rejected_on_v3() -> None:
    with pytest.raises(ValidationError, match="pitch"):
        VoiceConfig(model="bulbul:v3", speaker="shubh", pitch=0.1)


def test_defaults_validate_through_schema() -> None:
    data = AgentCreate(name="A", slug="agent-a")
    assert data.voice.speaker == "simran_en_customer"
    assert data.languages == ["en-IN"]


async def test_unsupported_language_code_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    assert (await _post(client, admin_headers, app_id, languages=["xx-YY"])).status_code == 422
    agent = (await _post(client, admin_headers, app_id)).json()
    r = await client.patch(f"{ADMIN}/agents/{agent['id']}", json={"languages": ["fr-FR"]}, headers=admin_headers)
    assert r.status_code == 422


async def test_agent_stored_model_params_excludes_none(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _post(client, admin_headers, app_id, model_params={"temperature": 0.5})
    assert r.json()["model_params"] == {"temperature": 0.5}
    assert r.json()["voice"] == {"model": "bulbul:v4-flash", "speaker": "simran_en_customer"}


async def test_reasoning_effort_validated_against_catalog(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    client._transport.app.state.model_catalog = FakeCatalog(CATALOG)  # type: ignore[attr-defined]
    ok = await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "low"})
    assert ok.status_code == 201
    bad = await _post(client, admin_headers, app_id, slug="bb", model_name="think", model_params={"reasoning_effort": "max"})
    assert bad.status_code == 422
    assert "low" in bad.json()["detail"]
    none = await _post(client, admin_headers, app_id, slug="cc", model_name="plain", model_params={"reasoning_effort": "low"})
    assert none.status_code == 422
    unknown = await _post(client, admin_headers, app_id, slug="dd", model_name="mystery", model_params={"reasoning_effort": "low"})
    assert unknown.status_code == 201
    r = await client.patch(
        f"{ADMIN}/agents/{ok.json()['id']}", json={"model_name": "plain"}, headers=admin_headers
    )
    assert r.status_code == 422


async def test_reasoning_effort_skipped_when_catalog_down(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    r = await _post(client, admin_headers, app_id, model_params={"reasoning_effort": "anything"})
    assert r.status_code == 201
