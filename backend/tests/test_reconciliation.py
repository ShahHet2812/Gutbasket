from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import ChatHold
from app.services.ai.budget import SpendGuard
from tests.conftest import NOW, make_settings
from tests.test_app import SECRET, staff


def test_only_stale_verified_holds_can_be_adjusted_once():
    app = create_app(make_settings(auth_mode="gateway", auth_gateway_secret=SECRET))
    now = [NOW]
    guard = SpendGuard(5, app.state.engine, lambda: now[0])
    app.state.brew_buddy.spend_guard = guard
    admin = staff("support-admins")
    url = "/api/brew-buddy/holds"
    with TestClient(app) as client:
        hold = guard.reserve(2)
        assert hold
        action = f"{url}/{hold.id}/reconcile"
        body = {"actual_inr": 0.25, "provider_verified": True}
        assert client.get(url, headers=staff()).status_code == 403
        assert client.get(url, headers=admin).json() == []
        assert client.post(action, headers=admin, json=body).status_code == 422
        now[0] += timedelta(minutes=30)
        assert client.get(url, headers=admin).json()[0]["id"] == hold.id
        assert client.post(action, headers=staff(), json=body).status_code == 403
        assert (
            client.post(
                action, headers=admin, json={**body, "provider_verified": False}
            ).status_code
            == 422
        )
        assert guard.spent_today_inr == 2
        assert client.post(action, headers=admin, json=body).status_code == 200
        assert client.post(action, headers=admin, json=body).status_code == 422
        assert guard.spent_today_inr == 0.25
        assert client.get(url, headers=admin).json() == []
        with Session(app.state.engine) as db:
            assert db.get(ChatHold, hold.id).operator == "agent@dailybrew.example"


def test_demo_cannot_release_real_holds(client):
    assert (
        client.post(
            "/api/brew-buddy/holds/id/reconcile", json={"actual_inr": 0, "provider_verified": True}
        ).status_code
        == 403
    )
