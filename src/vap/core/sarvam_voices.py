"""Static Sarvam TTS speaker catalog, derived from the installed SDK (no network).

Language rule (the SDK has no per-speaker language table; its docs say only that both models accept
all 11 TTS language codes and that v4 personas are named `<name>_<language>_<style>`):
- bulbul:v4-flash speakers: languages come from the code embedded in the name; `enhi` means
  English + Hindi.
- bulbul:v3 speakers (single lowercase word) are multilingual: offered for every language the SDK's
  TTS accepts.
shortcut: derived from naming, not from a Sarvam table; if Sarvam publishes one, switch to it.
"""

from dataclasses import dataclass
from typing import Literal, get_args

from sarvamai.types.text_to_speech_language import TextToSpeechLanguage
from sarvamai.types.text_to_speech_speaker import TextToSpeechSpeaker

VoiceModelName = Literal["bulbul:v4-flash", "bulbul:v3"]

# the SDK types are Union[Literal[...], Any]; the Literal is the first member
_SDK_SPEAKERS: tuple[str, ...] = get_args(get_args(TextToSpeechSpeaker)[0])
TTS_LANGUAGES: tuple[str, ...] = get_args(get_args(TextToSpeechLanguage)[0])

_CODE_TO_LANGUAGES = {
    "en": ("en-IN",), "enhi": ("en-IN", "hi-IN"), "hi": ("hi-IN",), "bn": ("bn-IN",),
    "gu": ("gu-IN",), "kn": ("kn-IN",), "mr": ("mr-IN",), "pa": ("pa-IN",),
    "ta": ("ta-IN",), "te": ("te-IN",), "ml": ("ml-IN",), "od": ("od-IN",),
}  # fmt: skip
_LANGUAGE_NAMES = {
    "en": "English", "enhi": "English and Hindi", "hi": "Hindi", "bn": "Bengali",
    "gu": "Gujarati", "kn": "Kannada", "mr": "Marathi", "pa": "Punjabi",
    "ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "od": "Odia",
}  # fmt: skip


@dataclass(frozen=True)
class Voice:
    """One TTS speaker option: the id sent to Sarvam, a display label, the languages it speaks and its
    style."""
    speaker: str
    label: str
    languages: tuple[str, ...]
    style: str | None


def _v3(name: str) -> Voice:
    return Voice(name, f"{name.title()} — all languages", TTS_LANGUAGES, None)


def _v4(speaker: str) -> Voice | None:
    name, code, style = speaker.split("_", 2)
    if code not in _CODE_TO_LANGUAGES:
        return None
    style_text = style.replace("_", " ")
    return Voice(
        speaker,
        f"{name.title()} — {_LANGUAGE_NAMES[code]}, {style_text}",
        _CODE_TO_LANGUAGES[code],
        style_text,
    )


_V3_VOICES = tuple(_v3(s) for s in _SDK_SPEAKERS if "_" not in s)
_V4_VOICES = tuple(v for s in _SDK_SPEAKERS if "_" in s if (v := _v4(s)) is not None)
_BY_MODEL: dict[str, tuple[Voice, ...]] = {"bulbul:v4-flash": _V4_VOICES, "bulbul:v3": _V3_VOICES}


def voices_for(model: str, language: str | None = None) -> list[Voice]:
    """Voices for a TTS model, optionally limited to those that speak the given language."""
    voices = _BY_MODEL[model]
    return [v for v in voices if language is None or language in v.languages]


def is_known_speaker(model: str, speaker: str) -> bool:
    """True if the speaker id is in the static catalog for this model."""
    return any(v.speaker == speaker for v in _BY_MODEL[model])
