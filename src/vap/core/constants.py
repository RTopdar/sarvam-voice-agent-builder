DEFAULT_MODEL = "sarvam-105b-conversations"

# reasoning models spend ~300 tokens thinking before the first content token
PROBE_MAX_TOKENS = 1024
PROBE_TIMEOUT_S = 30
PROBE_PROMPTS = (
    "Say hello in one short sentence.",
    "In two sentences, explain what a bank account number is.",
    "Hi, I returned a pair of shoes three weeks ago and the courier confirmed delivery to your "
    "warehouse, but my refund has still not arrived in my account. I was told it would take five "
    "working days. Can you check what is holding it up and tell me when I will get my money back?",
)
PROBE_TOTAL_TIMEOUT_S = 300
