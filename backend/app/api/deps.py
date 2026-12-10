from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_db
from app.schemas.common import PageParams
from app.services.ai.assistant import BrewBuddy
from app.services.dashboard import DashboardService
from app.services.orders.service import OrderService
from app.services.tickets.service import TicketService
from app.utils.clock import Clock

DbSession = Annotated[Session, Depends(get_db)]


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_now(request: Request) -> datetime:
    clock: Clock = request.app.state.clock
    return clock()


def get_brew_buddy(request: Request) -> BrewBuddy:
    assistant: BrewBuddy = request.app.state.brew_buddy
    return assistant


def page_params(
    page: Annotated[int, Query(ge=1, description="1-based page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
Now = Annotated[datetime, Depends(get_now)]
Paging = Annotated[PageParams, Depends(page_params)]


def order_service(db: DbSession, now: Now, settings: SettingsDep) -> OrderService:
    return OrderService(db, now, settings.delayed_threshold_days)


def ticket_service(db: DbSession, now: Now, settings: SettingsDep) -> TicketService:
    return TicketService(db, now, settings.delayed_threshold_days)


def dashboard_service(db: DbSession, now: Now, settings: SettingsDep) -> DashboardService:
    return DashboardService(db, now, settings.delayed_threshold_days)


Orders = Annotated[OrderService, Depends(order_service)]
Tickets = Annotated[TicketService, Depends(ticket_service)]
Dashboard = Annotated[DashboardService, Depends(dashboard_service)]
Assistant = Annotated[BrewBuddy, Depends(get_brew_buddy)]
