from collections.abc import Callable
from datetime import datetime

Clock = Callable[[], datetime]


def system_clock() -> datetime:
    return datetime.now().replace(microsecond=0)


def fixed_clock(moment: datetime) -> Clock:
    return lambda: moment
