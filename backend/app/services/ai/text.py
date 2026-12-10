"""Tokenisation for retrieval: lowercase, Hinglish→English expansion, stopwords, light stemming."""

import re

_WORD = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    """
    a an the is are was were be been being do does did i me my mine you your yours we our us
    it its this that these those to of in on for with and or but at by from as can could would
    should will shall may might must how what when where which who whom why please hi hello hey
    there am have has had just so if than then too very also about any some all im ive id dont
    get got go going want need tell know let like okay ok one per each into out up down
    hasn didn doesn isn wasn don won aren haven
    hai hain ka ki ke ko mein me mai main pe par kya se aur ho h bhi toh yeh ye woh wo mera meri
    mere kar karo karna karu wala wali chahiye na ji bhai
    """.split()
)

# Basic Hinglish (Hindi in Latin script) → English terms used in the knowledge base.
HINGLISH = {
    "kitne": ["many", "long"], "kitna": ["much"], "kitni": ["much"],
    "din": ["days"], "dino": ["days"],
    "chalega": ["last"], "chalegi": ["last"], "chalta": ["last"], "tikega": ["last"],
    "kaise": ["how"], "kaisa": ["how"],
    "banaye": ["make"], "banaen": ["make"], "banau": ["make"], "banaun": ["make"],
    "banana": ["make"], "banate": ["make"], "bnaye": ["make"], "banayein": ["make"],
    "ghar": ["home"],
    "rakhe": ["store"], "rakhna": ["store"], "rakhu": ["store"], "rakhen": ["store"],
    "rakhein": ["store"],
    "kab": ["when"], "aayega": ["arrive"], "ayega": ["arrive"], "aayegi": ["arrive"],
    "ayegi": ["arrive"], "aaya": ["arrived"], "aya": ["arrived"],
    "paisa": ["refund"], "paise": ["refund"], "wapas": ["refund", "return"],
    "vapas": ["refund", "return"],
    "dawai": ["medication"], "dawa": ["medication"], "dil": ["heart"],
    "thanda": ["cold"], "thandi": ["cold"],
    "khulne": ["opened"], "kholne": ["opened"], "khola": ["opened"], "khula": ["opened"],
    "baad": ["after"],
    "kharab": ["damaged"], "toota": ["damaged"], "tuta": ["damaged"], "tooti": ["damaged"],
    "daam": ["price"], "keemat": ["price"], "kimat": ["price"],
    "fridge": ["fridge", "refrigerated"],
}  # fmt: skip


def stem(word: str) -> str:
    """Tiny suffix stripper so 'opened'/'opening'/'open' and 'ships'/'shipping' match."""
    if len(word) <= 3:
        return word
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            if suffix == "s" and word.endswith("ss"):
                break
            word = word[: -len(suffix)]
            if suffix in ("ing", "ed") and word[-1] == word[-2] and word[-1] not in "lsz":
                word = word[:-1]
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word


def tokenize(text: str, expand_hinglish: bool = True) -> list[str]:
    tokens: list[str] = []
    for raw in _WORD.findall(text.lower()):
        words = HINGLISH.get(raw, [raw]) if expand_hinglish else [raw]
        for word in words:
            # Single characters (the "s" in "what's", the "t" in "hasn't") are noise.
            if len(word) > 1 and word not in STOPWORDS:
                tokens.append(stem(word))
    return tokens
