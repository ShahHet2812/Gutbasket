"""Rule-based intent checks that run before (and can replace) an LLM call."""

import re

_ORDER_STATUS_PATTERNS = [
    r"\bwhere(?:'s| is)?\s+(?:is\s+)?(?:my|mera|meri)\s+(?:order|parcel|package|delivery|shipment)\b",
    r"\bwhere(?:'s| is)\s+my coffee(?:\s+(?:now|please))?[\s?!.]*$",
    r"\b(?:my|mera|meri)\s+(?:order|parcel|package|delivery|shipment)\b.*\b(?:not|hasn'?t|has not|didn'?t|did not|never|nahi|nhi|still|yet|late|delayed|stuck)\b",
    r"\b(?:track|tracking|status)\b.{0,20}\b(?:my\s+)?order\b",
    r"\border\s+(?:status|kab|kahan|kaha|nahi|nhi)\b",
    r"\b(?:not|never|haven'?t|didn'?t|did not)\s+(?:yet\s+)?(?:received|got|get|arrived)\b.{0,30}\b(?:order|coffee|parcel|package)",
    r"\bstill\s+(?:no|not received|waiting for)\s+(?:my\s+)?(?:coffee|order|delivery|shipment|parcel|package)\b",
    r"\b(?:kab|kahan|kaha)\s+(?:tak\s+)?(?:aayega|ayega|aayegi|ayegi|milega|milegi|hai)\b",
    r"\b(?:abhi\s+tak|ab\s+tak)\b.{0,20}\b(?:nahi|nhi)\b",
    r"\bdb\d{3,}\b.*\b(?:status|where|track(?:ing)?|awb|kab|update)\b",
    r"\b(?:status|where|track(?:ing)?|awb|update)\b.*\bdb\d{3,}\b",
]  # fmt: skip
_ORDER_STATUS = re.compile("|".join(f"(?:{p})" for p in _ORDER_STATUS_PATTERNS), re.IGNORECASE)

# Word boundaries matter: a bare "liver" pattern matched "deLIVERy".
_MEDICAL = re.compile(
    r"\b(?:pregnan\w*|expecting (?:a )?baby|breast ?feed\w*|lactat\w*|nursing mother|heart|"
    r"cardiac|blood pressure|bp|hypertension|medicat\w*|medicines?|tablets?|pills?|prescri\w*|"
    r"diabet\w*|cholesterol|anxiety|insomnia|antidepress\w*|surgery|kidneys?|liver|doctors?|"
    r"garbh\w*|dawa\w*|dil|health condition)\b",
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


def is_origin_question(text: str) -> bool:
    # The current KB covers roast dates and storage, but has no sourcing information.
    return bool(
        re.search(r"\bwhere\b.*\b(?:grown|sourced|roasted|cultivated)\b", text, re.IGNORECASE)
    )


def is_medical_question(text: str) -> bool:
    return bool(_MEDICAL.search(text))


def is_angry(text: str) -> bool:
    if _ANGRY_WORDS.search(text) or "!!" in text:
        return True
    # Treat a coupon or ID as data, even if the rest of the sentence is short.
    text = re.sub(r"\bFIRSTBREW\b", "", _ORDER_NUMBER.sub("", text))
    letters = [c for c in text if c.isalpha()]
    # 4+ letters so acronyms like IPL, UPI, COD, AWB don't read as shouting.
    shouty_words = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if not w.startswith("DB")]
    all_caps = len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) > 0.6
    return all_caps or len(shouty_words) >= 2


def extract_order_number(text: str) -> str | None:
    match = _ORDER_NUMBER.search(text)
    return match.group(0).upper() if match else None


# Wording below restates kb-003, kb-004 and kb-019; keep them in step if the KB changes.
SUPPORT_CHANNELS = (
    "our support team on WhatsApp or at support@dailybrew.example "
    "(Monday to Saturday, 10 am to 7 pm IST)"
)
APOLOGY = "I completely understand how frustrating this is, and I want to get it sorted for you. "
ORDER_HANDOVER = (
    "I'm sorry your order hasn't reached you yet. I can't see live order tracking, so please "
    f"message {SUPPORT_CHANNELS} with your order number (it starts with DB, for example "
    "DB10231). They can check the live status for you."
)
ORDER_HANDOVER_WITH_ID = (
    "I can't see live order tracking, but our support team can check order {order_id} for you. "
    f"Please message {SUPPORT_CHANNELS} with that order number."
)
OUT_OF_SCOPE = (
    "I'm Brew Buddy, Daily Brew's coffee assistant, so I can only help with our products, "
    "brewing, storage, delivery and orders, and I don't have information on that. For anything "
    f"else, you can reach {SUPPORT_CHANNELS}."
)
MEDICAL_REFERRAL = (
    "Daily Brew products are food, not medicine, so I can't give medical advice. For questions "
    "about pregnancy, heart conditions or medication, please consult your doctor."
)
ERROR_FALLBACK = (
    "Sorry, I'm having trouble answering right now. Please try again in a moment, or reach "
    f"{SUPPORT_CHANNELS}."
)
BUDGET_FALLBACK = (
    "Sorry, I can't answer that right now. Please reach "
    f"{SUPPORT_CHANNELS}, and they'll be happy to help."
)


def order_handover_message(text: str) -> str:
    order_id = extract_order_number(text)
    body = ORDER_HANDOVER_WITH_ID.format(order_id=order_id) if order_id else ORDER_HANDOVER
    return (APOLOGY + body) if is_angry(text) else body


def medical_referral_message(text: str) -> str:
    """Fixed referral; when the same message is also about an order, add the order next step."""
    if is_order_status_question(text):
        return f"{MEDICAL_REFERRAL}\n\nAbout your order: {order_handover_message(text)}"
    return MEDICAL_REFERRAL
