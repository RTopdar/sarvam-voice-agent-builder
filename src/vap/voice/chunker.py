"""Split streamed LLM text into speakable sentences (Sarvam TTS takes < 500 chars per call).

Known limit: the abbreviation list is ASCII only ("Rs." yes, Devanagari abbreviations no).
"""

import re

_TERMINATORS = ".!?।॥"
# a period after these is not a sentence end ("Rs. 20")
_ABBREVIATIONS = frozenset({"rs", "mr", "mrs", "ms", "dr", "st", "no", "vs"})
_LAST_WORD = re.compile(r"[A-Za-z]+$")


class SentenceChunker:
    """Feeds streamed text in and gets whole sentences out, so TTS starts before the reply is finished."""

    def __init__(self, max_chars: int = 480) -> None:
        # under the 500-char TTS limit with some margin; a longer run with no sentence end is cut here
        self._max = max_chars
        self._buf = ""

    def push(self, delta: str) -> list[str]:
        """Add a text delta; return the sentences that are now complete."""
        self._buf += delta
        out: list[str] = []
        while (cut := self._next_cut()) is not None:
            end, skip = cut
            out.append(self._buf[:end])
            self._buf = self._buf[end + skip :]
        return [t for s in out if (t := s.strip())]

    def flush(self) -> list[str]:
        """End of the reply: return what is left, split on newlines, and clear the buffer."""
        out =[t for s in self._buf.split("\n") if (t := s.strip())] if self._buf else []
        self._buf = ""
        return out

    def _next_cut(self) -> tuple[int, int] | None:
        """(end of the piece, extra chars to drop after it), or None when more text is needed."""
        buf = self._buf
        for i, c in enumerate(buf[: self._max]):
            if c == "\n":
                return i, 1
            if c in _TERMINATORS and buf[i + 1 : i + 2].isspace() and not self._abbreviation(i):
                return i + 1, 0
        if len(buf) <= self._max:
            return None
        # no sentence end in time: cut at the last space so no word is split, or hard-cut if there is none
        space = buf.rfind(" ", 0, self._max)
        return (space, 1) if space > 0 else (self._max, 0)

    def _abbreviation(self, i: int) -> bool:
        if self._buf[i] != ".":
            return False
        word = _LAST_WORD.search(self._buf[:i])
        return bool(word) and word.group().lower() in _ABBREVIATIONS  # type: ignore[union-attr]
