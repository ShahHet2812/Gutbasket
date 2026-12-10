import re
from dataclasses import dataclass

from app.core.errors import InvalidInputError
from app.schemas.orders import SearchType
from app.utils.phone import normalize_phone

MAX_QUERY_LENGTH = 40
_ALLOWED = re.compile(r"[A-Za-z0-9+\-\s()]+")
_ORDER_ID = re.compile(r"DB\d{3,10}")
_AWB = re.compile(r"[A-Z0-9]{4,30}")


@dataclass(frozen=True)
class ParsedQuery:
    search_type: SearchType
    value: str


def parse_search_query(raw: str, requested: SearchType = SearchType.AUTO) -> ParsedQuery:
    """Validate and normalise a support-agent search query.

    Auto-detection order: order ID (DB + digits) → Indian mobile number → AWB.
    """
    query = raw.strip()
    if not query:
        raise InvalidInputError("Enter a phone number, order ID or AWB number.")
    if len(query) > MAX_QUERY_LENGTH:
        raise InvalidInputError(f"Search text must be at most {MAX_QUERY_LENGTH} characters.")
    if not _ALLOWED.fullmatch(query):
        raise InvalidInputError("Search text may only contain letters, digits, spaces, + and -.")

    compact = re.sub(r"\s+", "", query).upper()

    if requested in (SearchType.AUTO, SearchType.ORDER_ID) and _ORDER_ID.fullmatch(compact):
        return ParsedQuery(SearchType.ORDER_ID, compact)
    if requested in (SearchType.AUTO, SearchType.PHONE):
        phone = normalize_phone(query)
        if phone:
            return ParsedQuery(SearchType.PHONE, phone)
    if requested in (SearchType.AUTO, SearchType.AWB) and _AWB.fullmatch(compact):
        return ParsedQuery(SearchType.AWB, compact)

    hints = {
        SearchType.PHONE: "a 10-digit mobile number, e.g. 9876500011",
        SearchType.ORDER_ID: "an order ID like DB10231",
        SearchType.AWB: "an AWB number like DL883201",
        SearchType.AUTO: "a phone number, order ID (DB10231) or AWB (DL883201)",
    }
    raise InvalidInputError(f"'{query}' is not valid. Enter {hints[requested]}.")
