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
    ModelInfo(id="think-medium", reasoning={"efforts": ["medium"]}),  # type: ignore[arg-type]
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
    with pytest.raises(ValidationError, match="is not valid for model"):
        VoiceConfig(model="bulbul:v3", speaker="simran_en_customer")


def test_voice_v3_speaker_with_v4_model_422() -> None:
    with pytest.raises(ValidationError, match="is not valid for model"):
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


@pytest.fixture
def fake_catalog(client: AsyncClient) -> None:
    client._transport.app.state.model_catalog = FakeCatalog(CATALOG)  # type: ignore[attr-defined]


async def _patch(client: AsyncClient, headers: dict, agent_id: str, **body: object):  # noqa: ANN202
    return await client.patch(f"{ADMIN}/agents/{agent_id}", json=body, headers=headers)


@pytest.mark.usefixtures("fake_catalog")
async def test_create_effort_allowed(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "low"})
    assert r.status_code == 201


@pytest.mark.usefixtures("fake_catalog")
async def test_create_effort_not_in_allowed_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "max"})
    assert r.status_code == 422
    assert r.json()["detail"] == "reasoning_effort must be one of: low, high"


@pytest.mark.usefixtures("fake_catalog")
async def test_create_effort_on_non_reasoning_model_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _post(client, admin_headers, app_id, model_name="plain", model_params={"reasoning_effort": "low"})
    assert r.status_code == 422
    assert r.json()["detail"] == "Model plain does not support reasoning_effort"


@pytest.mark.usefixtures("fake_catalog")
async def test_create_effort_on_unknown_model_allowed(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _post(client, admin_headers, app_id, model_name="mystery", model_params={"reasoning_effort": "low"})
    assert r.status_code == 201


@pytest.mark.usefixtures("fake_catalog")
async def test_patch_model_params_only_checks_stored_model(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    agent = (await _post(client, admin_headers, app_id, model_name="plain")).json()
    r = await _patch(client, admin_headers, agent["id"], model_params={"reasoning_effort": "low"})
    assert r.status_code == 422
    assert r.json()["detail"] == "Model plain does not support reasoning_effort"


@pytest.mark.usefixtures("fake_catalog")
async def test_patch_model_params_dropping_effort_ok(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "low"})).json()
    r = await _patch(client, admin_headers, agent["id"], model_params={})
    assert r.status_code == 200
    assert r.json()["model_params"] == {}


@pytest.mark.usefixtures("fake_catalog")
async def test_patch_model_name_to_non_reasoning_model_422(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    agent = (await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "low"})).json()
    r = await _patch(client, admin_headers, agent["id"], model_name="plain")
    assert r.status_code == 422
    assert r.json()["detail"] == "Model plain does not support reasoning_effort"


@pytest.mark.usefixtures("fake_catalog")
async def test_patch_model_name_to_model_excluding_effort_422(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    agent = (await _post(client, admin_headers, app_id, model_name="think", model_params={"reasoning_effort": "low"})).json()
    r = await _patch(client, admin_headers, agent["id"], model_name="think-medium")
    assert r.status_code == 422
    assert r.json()["detail"] == "reasoning_effort must be one of: medium"


V3_VOICE = {"model": "bulbul:v3", "speaker": "shubh"}


async def test_patch_voice_full_replacement_ok(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _post(client, admin_headers, app_id)).json()
    voice = {"model": "bulbul:v4-flash", "speaker": "simran_en_sales", "pitch": 0.1}
    r = await _patch(client, admin_headers, agent["id"], voice=voice)
    assert r.status_code == 200
    assert r.json()["voice"] == voice


async def test_patch_voice_partial_dict_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _post(client, admin_headers, app_id)).json()
    assert (await _patch(client, admin_headers, agent["id"], voice={"pitch": 0.1})).status_code == 422


async def test_patch_voice_v4_to_v3_full_ok(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _post(client, admin_headers, app_id)).json()
    r = await _patch(client, admin_headers, agent["id"], voice=V3_VOICE)
    assert r.status_code == 200
    assert r.json()["voice"] == V3_VOICE


async def test_patch_voice_v3_with_pitch_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _post(client, admin_headers, app_id)).json()
    r = await _patch(client, admin_headers, agent["id"], voice={**V3_VOICE, "pitch": 0.1})
    assert r.status_code == 422


async def test_reasoning_effort_skipped_when_catalog_down(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    r = await _post(client, admin_headers, app_id, model_params={"reasoning_effort": "anything"})
    assert r.status_code == 201


@pytest.mark.parametrize("params", [{"max_tokens": 1}, {"max_tokens": 131072}])
def test_max_tokens_bounds_accepted(params: dict) -> None:
    ModelParams(**params)


@pytest.mark.parametrize("value", ["100", True])
def test_max_tokens_wrong_type_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        ModelParams(max_tokens=value)  # type: ignore[arg-type]


V4 = {"model": "bulbul:v4-flash", "speaker": "simran_en_customer"}


@pytest.mark.parametrize("extra", [{"pitch": 0.5}, {"pitch": -0.5}, {"loudness": 0.1}, {"loudness": 2.5}])
def test_v4_bounds_accepted(extra: dict) -> None:
    VoiceConfig(**V4, **extra)


@pytest.mark.parametrize("extra", [{"pitch": 0.6}, {"pitch": -0.6}, {"loudness": 0.05}, {"loudness": 2.6}])
def test_v4_bounds_rejected(extra: dict) -> None:
    with pytest.raises(ValidationError):
        VoiceConfig(**V4, **extra)


def test_loudness_rejected_on_v3() -> None:
    with pytest.raises(ValidationError, match="loudness"):
        VoiceConfig(model="bulbul:v3", speaker="shubh", loudness=1.0)


@pytest.mark.parametrize("speaker", ["Simran_en_customer", "simran_en1_customer", "simran_engli_customer"])
def test_v4_speaker_regex_rejects(speaker: str) -> None:
    with pytest.raises(ValidationError, match="is not valid for model"):
        VoiceConfig(model="bulbul:v4-flash", speaker=speaker)
