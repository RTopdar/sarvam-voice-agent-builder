"""The language codes Sarvam's speech and chat services accept (12 Indian languages), and the
validator that rejects any other code at the API boundary."""

from typing import Annotated

from pydantic import AfterValidator

SUPPORTED_LANGUAGE_CODES: frozenset[str] = frozenset(
    {
        "en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN", "kn-IN",
        "ml-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN", "as-IN",
    }
)


def check_language(code: str) -> str:
    """Return the code unchanged if it is supported; raise ValueError otherwise."""
    if code not in SUPPORTED_LANGUAGE_CODES:
        raise ValueError(f"unsupported language code {code!r}")
    return code


# a str type that only accepts supported codes; use it in request schemas
SupportedLanguage = Annotated[str, AfterValidator(check_language)]
