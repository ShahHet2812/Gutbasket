from datetime import datetime

from pydantic import BaseModel


class DashboardStats(BaseModel):
    as_of: datetime
    total_orders: int
    orders_packed: int
    orders_shipped: int
    orders_delivered: int
    orders_returned: int
    delayed_shipments: int
    shipped_missing_tracking: int
    orders_requiring_attention: int
    open_tickets: int
    customers_with_multiple_open_tickets: int


class LabelCount(BaseModel):
    label: str
    count: int


class Analytics(BaseModel):
    as_of: datetime
    status_breakdown: list[LabelCount]
    courier_breakdown: list[LabelCount]
    ticket_channels: list[LabelCount]
    daily_orders: list[LabelCount]
    revenue_excluding_returns: int


class AppSettingsOut(BaseModel):
    app_env: str
    as_of: datetime
    clock_pinned: bool
    delayed_threshold_days: int
    llm_provider: str
    llm_model: str
    api_key_configured: bool
    retrieval_top_k: int
    retrieval_min_score: float
    cache_enabled: bool
    kb_entries: int
    eval_api_enabled: bool
