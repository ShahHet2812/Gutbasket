"""Delayed-shipment rule.

Delayed = status "shipped" AND a known dispatch time (shipped_at) strictly more than
`threshold_days` before now. Exactly 7 days is not delayed; 7 days and 1 second is.

Shipped orders with no dispatch time are "dispatch date unavailable": reported separately,
never counted as delayed or on time. All values are naive India business time (IST).
"""

from datetime import datetime, timedelta
from typing import Literal

from app.models import Order
from app.utils.clock import to_business_time

DelayState = Literal["delayed", "in_transit", "dispatch_unknown", "not_in_transit"]


def delay_cutoff(now: datetime, threshold_days: int) -> datetime:
    """Orders dispatched strictly before this moment have been in transit too long."""
    return to_business_time(now) - timedelta(days=threshold_days)


def delay_state(order: Order, now: datetime, threshold_days: int) -> DelayState:
    if order.status != "shipped":
        return "not_in_transit"
    if order.shipped_at is None:
        return "dispatch_unknown"
    if order.shipped_at < delay_cutoff(now, threshold_days):
        return "delayed"
    return "in_transit"


def is_delayed(order: Order, now: datetime, threshold_days: int) -> bool:
    return delay_state(order, now, threshold_days) == "delayed"


def has_missing_tracking(order: Order) -> bool:
    return order.status == "shipped" and (not order.awb or not order.courier)


def days_since(moment: datetime, now: datetime) -> int:
    return max(0, (to_business_time(now) - moment).days)
