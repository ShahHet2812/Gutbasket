import re

_SEPARATORS = re.compile(r"[\s\-().]")
_INDIAN_MOBILE = re.compile(r"[6-9]\d{9}")


def normalize_phone(raw: str) -> str | None:
    """Return a 10-digit Indian mobile number, or None if `raw` is not one.

    Accepts common variants support agents paste: spaces, dashes, +91 / 91 / 0 prefixes.
    """
    digits = _SEPARATORS.sub("", raw.strip())
    if digits.startswith("+91"):
        digits = digits[3:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if _INDIAN_MOBILE.fullmatch(digits) else None
