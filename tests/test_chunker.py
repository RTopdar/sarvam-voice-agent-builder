from vap.voice.chunker import SentenceChunker


def chunk_all(*deltas: str, max_chars: int = 480) -> list[str]:
    c = SentenceChunker(max_chars)
    out: list[str] = []
    for d in deltas:
        out += c.push(d)
    return out + c.flush()


def test_splits_on_sentence_end():
    assert chunk_all("Hello the", "re. How are", " you? Fine!") == ["Hello there.", "How are you?", "Fine!"]


def test_hindi_danda_splits():
    assert chunk_all("नमस्ते। आप कैसे हैं॥ ठीक") == ["नमस्ते।", "आप कैसे हैं॥", "ठीक"]


def test_decimal_not_split():
    assert chunk_all("It costs 4.5 rupees. Rs. 20 more. Done.") == [
        "It costs 4.5 rupees.",
        "Rs. 20 more.",
        "Done.",
    ]


def test_over_480_chars_hard_split_on_space():
    text = " ".join(["word"] * 200)
    pieces = chunk_all(text)
    assert len(pieces) > 1 and all(len(p) <= 480 for p in pieces)
    assert " ".join(pieces) == text


def test_flush_returns_remainder():
    c = SentenceChunker()
    assert c.push("One. Two") == ["One."]
    assert c.flush() == ["Two"]
    assert c.flush() == []


def test_never_emits_blank():
    assert chunk_all("   ", "\n\n", "Hi.\n\n  \n", " ") == ["Hi."]


def test_pieces_never_exceed_max_chars_even_with_late_terminator():
    pieces = chunk_all("1234567890. next", max_chars=10)
    assert all(len(p) <= 10 for p in pieces) and " ".join(pieces).replace("  ", " ")
