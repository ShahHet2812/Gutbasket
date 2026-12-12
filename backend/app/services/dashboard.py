from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.repositories.order_repository import OrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.dashboard import Analytics, DashboardStats, LabelCount
from app.services.orders.flags import delay_cutoff
from app.utils.clock import to_business_time


class DashboardService:
    def __init__(self, session: Session, now: datetime, threshold_days: int) -> None:
        self.orders = OrderRepository(session)
        self.tickets = TicketRepository(session)
        self.now = to_business_time(now)
        self.threshold_days = threshold_days

    def stats(self) -> DashboardStats:
        by_status = self.orders.count_by_status()
        cutoff = delay_cutoff(self.now, self.threshold_days)
        return DashboardStats(
            as_of=self.now,
            delayed_threshold_days=self.threshold_days,
            total_orders=self.orders.count_total(),
            orders_packed=by_status.get("packed", 0),
            orders_shipped=by_status.get("shipped", 0),
            orders_delivered=by_status.get("delivered", 0),
            orders_returned=by_status.get("returned", 0),
            delayed_shipments=self.orders.count_delayed(cutoff),
            dispatch_date_unavailable=self.orders.count_dispatch_unknown(),
            shipped_missing_tracking=self.orders.count_missing_tracking(),
            orders_requiring_attention=self.orders.count_needing_attention(cutoff),
            open_tickets=self.tickets.count_open(),
            customers_with_multiple_open_tickets=self.tickets.count_customers_with_multiple_open(),
        )

    def analytics(self, days: int = 30) -> Analytics:
        since = (self.now - timedelta(days=days)).replace(hour=0, minute=0, second=0)
        return Analytics(
            as_of=self.now,
            status_breakdown=[
                LabelCount(label=s, count=n)
                for s, n in sorted(self.orders.count_by_status().items(), key=lambda x: -x[1])
            ],
            courier_breakdown=[
                LabelCount(label=c or "Not assigned", count=n)
                for c, n in self.orders.count_by_courier()
            ],
            ticket_channels=[
                LabelCount(label=c, count=n) for c, n in self.tickets.count_by_channel()
            ],
            daily_orders=[
                LabelCount(label=d, count=n) for d, n in self.orders.daily_counts_since(since)
            ],
            revenue_excluding_returns=self.orders.revenue_total(),
        )
