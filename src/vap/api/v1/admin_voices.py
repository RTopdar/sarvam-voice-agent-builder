"""Admin endpoint that lists the Sarvam voices an admin can pick for an agent."""


from fastapi import APIRouter

from vap.core.sarvam_langs import SupportedLanguage
from vap.core.sarvam_voices import VoiceModelName, voices_for
from vap.schemas.base import StrictModel

router = APIRouter(prefix="/voices", tags=["admin-voices"])


class VoiceOption(StrictModel):
    """One voice an admin can pick: the speaker id to save, a label, the languages it speaks and its style."""
    speaker: str
    label: str
    languages: list[str]
    style: str | None


@router.get("", response_model=list[VoiceOption])
async def list_voices(model: VoiceModelName, language: SupportedLanguage | None = None) -> list[VoiceOption]:
    """List the voices for one TTS model, optionally only those that speak the given language."""
    return [
        VoiceOption(speaker=v.speaker, label=v.label, languages=list(v.languages), style=v.style)
        for v in voices_for(model, language)
    ]
