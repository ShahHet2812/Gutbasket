from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import NOW, make_settings


def test_app_starts_and_health_ok(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["as_of"] == NOW.isoformat()


def test_openapi_docs_available(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    for path in [
        "/api/orders/search",
        "/api/orders/{order_id}/history",
        "/api/tickets/{ticket_id}/suggested-reply",
        "/api/brew-buddy/chat",
        "/api/evaluation/results",
    ]:
        assert path in paths


def test_unknown_route_returns_structured_404(client: TestClient) -> None:
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "http_error"


def test_validation_errors_use_common_error_shape(client: TestClient) -> None:
    resp = client.get("/api/tickets", params={"page": 0})
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "validation_error"
    assert err["details"][0]["loc"] == ["query", "page"]


def test_cors_allows_frontend_origin(client: TestClient) -> None:
    resp = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rejects_unknown_origin(client: TestClient) -> None:
    resp = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in resp.headers


def test_startup_auto_seeds_empty_database_from_csv() -> None:
    settings = make_settings(auto_seed=True)
    with TestClient(create_app(settings)) as c:
        stats = c.get("/api/dashboard/stats").json()
    assert stats["total_orders"] == 1000


def test_settings_endpoint_never_returns_api_key() -> None:
    settings = make_settings(llm_provider="gemini", gemini_api_key="super-secret-key-123")
    with TestClient(create_app(settings)) as c:
        resp = c.get("/api/settings")
        health = c.get("/api/brew-buddy/health")
    assert resp.status_code == 200
    assert "super-secret-key-123" not in resp.text
    assert "super-secret-key-123" not in health.text
    assert resp.json()["api_key_configured"] is True
    assert "super-secret-key-123" not in repr(settings)
