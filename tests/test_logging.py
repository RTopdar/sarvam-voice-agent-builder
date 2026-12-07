from vap.core.logging import _redact


def test_redact_masks_secrets_but_keeps_token_counts() -> None:
    secrets = {
        "token": "a", "access_token": "b", "refresh_token": 7, "refresh_tokens": ["c"],
        "Authorization": "d", "password": "e", "api_key": "f",
    }  # fmt: skip
    counts = {"input_tokens": 12, "output_tokens": 0, "reasoning_tokens": None}
    out = _redact(None, "info", {**secrets, **counts})
    assert out == {**dict.fromkeys(secrets, "***"), **counts}
