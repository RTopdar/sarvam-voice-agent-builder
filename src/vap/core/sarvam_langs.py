from typing import Annotated

from pydantic import AfterValidator

SUPPORTED_LANGUAGE_CODES: frozenset[str] = frozenset(
    {
        "en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN", "kn-IN",
        "ml-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN", "as-IN",
    }
)


def check_language(code: str) -> str:
    if code not in SUPPORTED_LANGUAGE_CODES:
        raise ValueError(f"unsupported language code {code!r}")
    return code


SupportedLanguage = Annotated[str, AfterValidator(check_language)]
