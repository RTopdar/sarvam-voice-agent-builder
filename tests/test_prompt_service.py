import time

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from vap import main
from vap.core.config import get_settings
from vap.models.app import App
from vap.prompts.platform import PLATFORM_RULES
from vap.services import prompt_service
from vap.services.prompt_service import compose_static_layers, count_tokens

URL = "/api/v1/admin/prompt-preview"
UNKNOWN = "00000000-0000-7000-8000-000000000000"


def test_layers_order_and_omit_empty() -> None:
    names = [layer.name for layer in compose_static_layers("app", "agent", "tone")]
    assert names == ["platform", "app", "agent", "tone"]
    assert [layer.name for layer in compose_static_layers("  ", "agent", "")] == [
        "platform",
        "agent",
    ]


def test_total_is_sum_of_layers() -> None:
    layers = compose_static_layers("app", "agent", "tone")
    assert all(layer.tokens == count_tokens(layer.text) for layer in layers)


def test_platform_rules_contain_handoff_confirmation() -> None:
    assert "am I correct" in PLATFORM_RULES
    assert "transfer_to" in PLATFORM_RULES


def test_count_tokens_devanagari_positive() -> None:
    assert count_tokens("नमस्ते, आप कैसे हैं?") > max(0, count_tokens("hi"))


async def _app(session: AsyncSession) -> App:
    app = App(name="Demo", slug="demo-app", general_instruction="Be kind.")
    session.add(app)
    await session.commit()
    return app


async def test_preview_endpoint_requires_admin(client: AsyncClient, user_headers: dict) -> None:
    body = {"app_id": UNKNOWN, "instructions": "x", "tone": "y"}
    assert (await client.post(URL, json=body)).status_code in (401, 403)
    assert (await client.post(URL, json=body, headers=user_headers)).status_code in (401, 403)


async def test_preview_returns_counts(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    app = await _app(session)
    body = {"app_id": str(app.id), "instructions": "Help.", "tone": "Warm."}
    res = await client.post(URL, json=body, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert [layer["name"] for layer in data["layers"]] == ["platform", "app", "agent", "tone"]
    assert data["total_tokens"] == sum(layer["tokens"] for layer in data["layers"])
    assert data["encoding"] == "o200k_base"
    assert data["estimate"] is True


async def test_preview_does_not_return_platform_text(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    app = await _app(session)
    body = {"app_id": str(app.id), "instructions": "Help.", "tone": "Warm."}
    res = await client.post(URL, json=body, headers=admin_headers)
    assert "transfer_to" not in res.text
    assert "text" not in res.json()["layers"][0]


async def test_preview_unknown_app_404(client: AsyncClient, admin_headers: dict) -> None:
    body = {"app_id": UNKNOWN, "instructions": "x", "tone": "y"}
    assert (await client.post(URL, json=body, headers=admin_headers)).status_code == 404


async def test_preview_rejects_instructions_over_20000_chars_422(
    client: AsyncClient, admin_headers: dict
) -> None:
    body = {"app_id": UNKNOWN, "instructions": "x" * 20_001, "tone": "y"}
    res = await client.post(URL, json=body, headers=admin_headers)
    assert res.status_code == 422
    assert "20000" in res.text


async def test_preview_503_when_tokenizer_unavailable(
    client: AsyncClient,
    admin_headers: dict,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = await _app(session)

    def boom(_name: str) -> None:
        raise OSError("offline")

    monkeypatch.setattr(prompt_service, "_encoder_cache", None)
    monkeypatch.setattr(prompt_service.tiktoken, "get_encoding", boom)
    body = {"app_id": str(app.id), "instructions": "Help.", "tone": "Warm."}
    res = await client.post(URL, json=body, headers=admin_headers)
    assert res.status_code == 503
    assert res.json() == {"detail": "Tokenizer unavailable"}


def test_warm_encoder_idempotent() -> None:
    prompt_service.warm_encoder()
    first = prompt_service._encoder()
    prompt_service.warm_encoder()
    assert prompt_service._encoder() is first


def test_count_tokens_handles_special_token_text() -> None:
    assert count_tokens("<|endoftext|>") > 1


@pytest.mark.parametrize("mode", ["raises", "hangs"])
async def test_lifespan_continues_when_warm_fails_or_times_out(
    mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_warm() -> None:
        if mode == "raises":
            raise prompt_service.TokenizerUnavailable
        time.sleep(0.3)

    monkeypatch.setattr(main, "warm_encoder", fake_warm)
    monkeypatch.setattr(main, "TOKENIZER_WARM_TIMEOUT_S", 0.05)
    app = main.create_app(get_settings())
    async with app.router.lifespan_context(app):
        pass


async def test_preview_503_when_encoder_lock_held(
    client: AsyncClient,
    admin_headers: dict,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = await _app(session)
    monkeypatch.setattr(prompt_service, "_encoder_cache", None)
    monkeypatch.setattr(prompt_service, "ENCODER_LOCK_TIMEOUT_S", 0.05)
    assert prompt_service._encoder_lock.acquire(timeout=1)
    try:
        body = {"app_id": str(app.id), "instructions": "Help.", "tone": "Warm."}
        res = await client.post(URL, json=body, headers=admin_headers)
    finally:
        prompt_service._encoder_lock.release()
    assert res.status_code == 503


async def test_build_preview_times_out_to_503(
    client: AsyncClient,
    admin_headers: dict,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = await _app(session)
    monkeypatch.setattr(prompt_service, "REQUEST_TOKENIZER_TIMEOUT_S", 0.05)
    monkeypatch.setattr(prompt_service, "compose_static_layers", lambda *_a: time.sleep(0.3) or [])
    body = {"app_id": str(app.id), "instructions": "Help.", "tone": "Warm."}
    res = await client.post(URL, json=body, headers=admin_headers)
    assert res.status_code == 503


def test_platform_rules_require_digit_readback() -> None:
    low = PLATFORM_RULES.lower()
    assert "read the digits back" in low
    assert "confirm" in low
