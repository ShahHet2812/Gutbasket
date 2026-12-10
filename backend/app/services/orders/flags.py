"""Delayed-shipment rule.

The data has no `shipped_at` column, so `created_at` is used as the reference date.
Since orders ship 1–2 business days after creation, this flags slightly earlier than a
true "shipped > 7 days ago" rule would; see README "Assumptions".
"""

from datetime import datetime, timedelta

from app.models import Order


def delay_cutoff(now: datetime, threshold_days: int) -> datetime:
    """Orders created strictly before this moment have been open more than `threshold_days`."""
    return now - timedelta(days=threshold_days)


def is_delayed(order: Order, now: datetime, threshold_days: int) -> bool:
    return order.status == "shipped" and order.created_at < delay_cutoff(now, threshold_days)


def has_missing_tracking(order: Order) -> bool:
    return order.status == "shipped" and (not order.awb or not order.courier)


def days_since(created_at: datetime, now: datetime) -> int:
    return max(0, (now - created_at).days)
