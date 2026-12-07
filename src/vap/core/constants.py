"""Fixed model names, latency-probe limits and caller-facing text, shared by the voice pipeline,
the latency probe and the price tables."""

# used when an agent is created without naming a model
DEFAULT_MODEL = "sarvam-105b-conversations"

# reasoning models spend ~300 tokens thinking before the first content token
PROBE_MAX_TOKENS = 1024
# limit for one probe call
PROBE_TIMEOUT_S = 30
# ordered short to long
PROBE_PROMPTS = (
    "Say hello in one short sentence.",
    "In two sentences, explain what a bank account number is.",
    "Hi, I returned a pair of shoes three weeks ago and the courier confirmed delivery to your "
    "warehouse, but my refund has still not arrived in my account. I was told it would take five "
    "working days. Can you check what is holding it up and tell me when I will get my money back?",
)
# limit for a whole probe run; latency_probe rolls back when it is hit
PROBE_TOTAL_TIMEOUT_S = 300

# speech-to-text model id
STT_MODEL = "saaras:v4"
# billing rows are keyed by product, not by API model id; ids not listed map to themselves
PRICE_MODEL_ID: dict[str, str] = {"saaras:v4": "saaras"}
# voice activity detector model id
VAD_MODEL_ID = "silero-vad"

# spoken when the model fails, is capped or is refused with nothing to say; caller-facing, so plain English
APOLOGY_TEXT = "Sorry, I ran into a problem. Could you say that again?"
FALLBACK_TEXT = "Sorry, I could not finish that answer. Could you ask again in a shorter way?"
