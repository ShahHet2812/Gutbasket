"""Business time.

Daily Brew operates in India, and the source CSVs carry naive timestamps that are India
local time. The database stores those naive IST wall-clock values unchanged, so every
"now" used in comparisons must also be naive IST, whatever timezone the server runs in.
India has no daylight saving, so a fixed +05:30 offset is exact.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")

Clock = Callable[[], datetime]


def to_business_time(moment: datetime) -> datetime:
    """Aware datetimes are converted to IST; naive ones are already IST by convention."""
    if moment.tzinfo is None:
        return moment
    return moment.astimezone(IST).replace(tzinfo=None)


def as_ist(moment: datetime) -> datetime:
    """Attach the IST offset to a stored naive value for API output."""
    return moment if moment.tzinfo else moment.replace(tzinfo=IST)


def system_clock() -> datetime:
    return to_business_time(datetime.now(UTC)).replace(microsecond=0)


def fixed_clock(moment: datetime) -> Clock:
    pinned = to_business_time(moment)
    return lambda: pinned
