"""Staff access.

Authentication is delegated to an identity-aware proxy in front of the app (oauth2-proxy,
Google IAP, Cloudflare Access...). The proxy signs staff in, then forwards:

  X-Gateway-Secret      shared secret proving the request came through the proxy
  X-Forwarded-Email     the staff member's identity
  X-Forwarded-Groups    comma-separated groups, mapped to roles below

Roles: "agent" reads orders, tickets, the dashboard and Brew Buddy; "admin" additionally
reads configuration, metrics and evaluation results. AUTH_MODE=none (demo and tests only)
treats every request as a demo admin; production refuses to start with it.
"""

import hmac
from dataclasses import dataclass
from typing import Literal

from fastapi import Request

from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError

Role = Literal["agent", "admin"]
GATEWAY_SECRET_HEADER = "X-Gateway-Secret"  # noqa: S105 - a header name, not a secret


@dataclass(frozen=True)
class Staff:
    email: str
    roles: frozenset[str]
    demo: bool = False


DEMO_STAFF = Staff("demo.agent@dailybrew.example", frozenset({"agent", "admin"}), demo=True)


def authenticate(request: Request, settings: Settings) -> Staff:
    if settings.auth_mode == "none":
        return DEMO_STAFF
    expected = (
        settings.auth_gateway_secret.get_secret_value() if settings.auth_gateway_secret else ""
    )
    given = request.headers.get(GATEWAY_SECRET_HEADER, "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise UnauthorizedError("Sign in through the staff gateway.")
    email = request.headers.get(settings.auth_user_header, "").strip()
    if not email:
        raise UnauthorizedError("Sign in through the staff gateway.")
    groups = {g.strip() for g in request.headers.get(settings.auth_groups_header, "").split(",")}
    roles: set[str] = set()
    if settings.auth_agent_group in groups:
        roles.add("agent")
    if settings.auth_admin_group in groups:
        roles |= {"agent", "admin"}
    return Staff(email, frozenset(roles))


def require(staff: Staff, role: Role) -> Staff:
    if role not in staff.roles:
        raise ForbiddenError(f"This needs the '{role}' role.")
    return staff
