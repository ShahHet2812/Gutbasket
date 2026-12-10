"""Rule-based intent checks that run before (and can replace) an LLM call."""

import re

_ORDER_STATUS_PATTERNS = [
    r"\bwhere(?:'s| is)?\s+(?:is\s+)?(?:my|mera|meri)\s+(?:order|parcel|package|delivery|coffee|shipment)",
    r"\b(?:my|mera|meri)\s+(?:order|parcel|package|delivery|shipment)\b.*\b(?:not|hasn'?t|has not|didn'?t|did not|never|nahi|nhi|still|yet|late|delayed|stuck)\b",
    r"\b(?:track|tracking|status)\b.{0,20}\b(?:my\s+)?order\b",
    r"\border\s+(?:status|kab|kahan|kaha|nahi|nhi)\b",
    r"\b(?:not|never|haven'?t|didn'?t|did not)\s+(?:yet\s+)?(?:received|got|get|arrived)\b.{0,30}\b(?:order|coffee|parcel|package)",
    r"\bstill\s+(?:no|not|haven'?t|nothing|waiting)\b",
    r"\b(?:kab|kahan|kaha)\s+(?:tak\s+)?(?:aayega|ayega|aayegi|ayegi|milega|milegi|hai)\b",
    r"\bdb\d{3,}\b.*\b(?:status|where|track|kab|update)\b",
    r"\b(?:status|where|track|update)\b.*\bdb\d{3,}\b",
]  # fmt: skip
_ORDER_STATUS = re.compile("|".join(f"(?:{p})" for p in _ORDER_STATUS_PATTERNS), re.IGNORECASE)

# Word boundaries matter: a bare "liver" pattern matched "deLIVERy".
_MEDICAL = re.compile(
    r"\b(?:pregnan\w*|breast ?feed\w*|lactat\w*|heart|cardiac|blood pressure|bp|hypertension|"
    r"medicat\w*|medicines?|tablets?|pills?|prescri\w*|diabet\w*|cholesterol|anxiety|insomnia|"
    r"antidepress\w*|surgery|kidneys?|liver|doctors?|garbh\w*|dawa\w*|dil|health condition)\b",
    re.IGNORECASE,
)

_ANGRY_WORDS = re.compile(
    r"worst|ridiculous|pathetic|useless|terrible|horrible|fraud|scam|disgusting|angry|"
    r"furious|unacceptable|cheat|bakwas|bekaar|bekar|ghatiya|fed up|wtf",
    re.IGNORECASE,
)
_ORDER_NUMBER = re.compile(r"\bDB\d{3,}\b", re.IGNORECASE)


def is_order_status_question(text: str) -> bool:
    return bool(_ORDER_STATUS.search(text))


def is_medical_question(text: str) -> bool:
    return bool(_MEDICAL.search(text))


def is_angry(text: str) -> bool:
    if _ANGRY_WORDS.search(text) or "!!" in text:
        return True
    letters = [c for c in text if c.isalpha()]
    # 4+ letters so acronyms like IPL, UPI, COD, AWB don't read as shouting.
    shouty_words = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if not w.startswith("DB")]
    all_caps = len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) > 0.6
    return all_caps or bool(shouty_words)


def extract_order_number(text: str) -> str | None:
    match = _ORDER_NUMBER.search(text)
    return match.group(0).upper() if match else None


APOLOGY = "I completely understand how frustrating this is, and I want to get it sorted for you. "

ORDER_HANDOVER = (
    "I'm sorry your order hasn't reached you yet. For order status, please share your order "
    "number (it starts with DB, for example DB10231) and I'll hand you over to our support "
    "team, who can check the live tracking for you."
)
ORDER_HANDOVER_WITH_ID = (
    "Thanks for sharing order {order_id}. I'm handing this over to our support team, who can "
    "check its live status and get back to you shortly."
)
OUT_OF_SCOPE = (
    "I'm Brew Buddy, Daily Brew's coffee assistant, so I can only help with our products, "
    "brewing, storage, delivery and orders. I don't have information on that. Would you like "
    "me to connect you with our support team?"
)
MEDICAL_FALLBACK = (
    "Daily Brew products are food, not medicine, so I can't give medical advice. For questions "
    "about pregnancy, heart conditions or medication, please consult your doctor."
)
ERROR_FALLBACK = (
    "Sorry, I'm having trouble answering right now. Please try again in a moment, or I can "
    "connect you with our support team."
)


def order_handover_message(text: str) -> str:
    order_id = extract_order_number(text)
    body = ORDER_HANDOVER_WITH_ID.format(order_id=order_id) if order_id else ORDER_HANDOVER
    return (APOLOGY + body) if is_angry(text) else body
