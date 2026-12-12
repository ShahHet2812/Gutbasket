import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter
from app.main import UnsafeConfigurationError, create_app
from app.utils.clock import fixed_clock
from tests.conftest import NOW, build_test_assistant, make_settings, seed_fixture_data

SECRET = "gateway-shared-secret-for-tests"


def test_health_reports_india_time(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert body["as_of"] == NOW.isoformat()


def test_liveness_and_readiness(client: TestClient) -> None:
    assert client.get("/api/health/live").json() == {"status": "ok"}
    ready = client.get("/api/health/ready")
    assert ready.status_code == 200
    checks = ready.json()["checks"]
    assert checks["database"] == "ok"
    assert checks["schema"]["status"] == "current"
    assert checks["llm_provider"] == "offline_mock"


def test_readiness_fails_when_schema_is_not_migrated() -> None:
    settings = make_settings(auto_migrate=False)
    with TestClient(create_app(settings)) as c:
        resp = c.get("/api/health/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"]["schema"]["status"] == "uninitialised"


def test_openapi_docs_available_outside_production(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in [
        "/api/orders/search",
        "/api/orders/{order_id}/history",
        "/api/orders/flags/dispatch-unknown",
        "/api/tickets/{ticket_id}/suggested-reply",
        "/api/brew-buddy/chat",
        "/api/public/chat",
        "/api/evaluation/results",
        "/api/health/ready",
    ]:
        assert path in paths


def test_unknown_route_returns_structured_404(client: TestClient) -> None:
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "http_error"


def test_validation_errors_use_common_error_shape(client: TestClient) -> None:
    resp = client.get("/api/tickets", params={"limit": 0})
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "validation_error"
    assert err["details"][0]["loc"] == ["query", "limit"]


def test_security_headers(client: TestClient) -> None:
    headers = client.get("/api/health/live").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"


def test_cors_allows_frontend_origin(client: TestClient) -> None:
    resp = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_rejects_unknown_origin(client: TestClient) -> None:
    resp = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in resp.headers


def test_startup_migrates_and_seeds_empty_database() -> None:
    settings = make_settings(auto_seed=True)
    with TestClient(create_app(settings)) as c:
        stats = c.get("/api/dashboard/stats").json()
        schema = c.get("/api/settings").json()
    assert stats["total_orders"] == 1000
    assert schema["schema_revision"] == schema["schema_head"]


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


# ------------------------------------------------------------------ production configuration


def production_settings(**overrides):  # type: ignore[no-untyped-def]
    base = dict(
        app_env="production", llm_provider="gemini", gemini_api_key="k", auto_seed=False,
        auto_migrate=False, auth_mode="gateway", auth_gateway_secret=SECRET,
        database_url="sqlite://", cors_origins=["https://support.dailybrew.example"],
    )  # fmt: skip
    return make_settings(**(base | overrides))


def test_safe_production_configuration_starts() -> None:
    assert production_settings().production_problems() == []
    create_app(production_settings())


@pytest.mark.parametrize(
    ("override", "problem"),
    [
        ({"llm_provider": "mock"}, "LLM_PROVIDER=mock"),
        ({"gemini_api_key": None}, "no API key"),
        ({"auto_seed": True}, "AUTO_SEED"),
        ({"auto_migrate": True}, "AUTO_MIGRATE"),
        ({"as_of_date": NOW}, "AS_OF_DATE"),
        ({"enable_eval_api": True}, "ENABLE_EVAL_API"),
        ({"auth_mode": "none"}, "AUTH_MODE"),
        ({"auth_gateway_secret": " "}, "AUTH_GATEWAY_SECRET"),
        ({"cors_origins": ["*"]}, "CORS_ORIGINS"),
        ({"llm_daily_budget_inr": 0}, "LLM_DAILY_BUDGET_INR"),
    ],
)
def test_production_rejects_unsafe_configuration(override: dict, problem: str) -> None:
    with pytest.raises(UnsafeConfigurationError, match=problem):
        create_app(production_settings(**override))


def test_production_hides_api_docs() -> None:
    with TestClient(create_app(production_settings())) as c:
        assert c.get("/openapi.json").status_code == 404
        assert c.get("/docs").status_code == 404


def test_development_env_name_maps_to_demo() -> None:
    assert make_settings(app_env="development").app_env == "demo"


# ------------------------------------------------------------------ staff gateway auth


@pytest.fixture
def gateway_client():  # type: ignore[no-untyped-def]
    settings = make_settings(auth_mode="gateway", auth_gateway_secret=SECRET)
    app = create_app(settings, clock=fixed_clock(NOW), assistant=build_test_assistant(settings))
    with TestClient(app) as c:
        seed_fixture_data(app.state.session_factory)
        yield c


def staff(groups: str = "support-agents", secret: str = SECRET) -> dict[str, str]:
    return {
        "X-Gateway-Secret": secret,
        "X-Forwarded-Email": "agent@dailybrew.example",
        "X-Forwarded-Groups": groups,
    }


def test_gateway_rejects_requests_without_the_shared_secret(gateway_client: TestClient) -> None:
    assert gateway_client.get("/api/orders/search?q=DB10231").status_code == 401
    bad = staff(secret="wrong")
    assert gateway_client.get("/api/orders/search?q=DB10231", headers=bad).status_code == 401
    no_user = {"X-Gateway-Secret": SECRET}
    assert gateway_client.get("/api/tickets", headers=no_user).status_code == 401


def test_agents_read_orders_but_not_configuration(gateway_client: TestClient) -> None:
    headers = staff()
    assert gateway_client.get("/api/orders/search?q=DB10231", headers=headers).status_code == 200
    assert gateway_client.get("/api/tickets", headers=headers).status_code == 200
    assert gateway_client.get("/api/settings", headers=headers).status_code == 403
    assert gateway_client.get("/api/metrics", headers=headers).status_code == 403
    me = gateway_client.get("/api/me", headers=headers).json()
    assert me["email"] == "agent@dailybrew.example" and me["roles"] == ["agent"]


def test_admins_read_configuration_and_metrics(gateway_client: TestClient) -> None:
    headers = staff("support-admins")
    assert gateway_client.get("/api/settings", headers=headers).status_code == 200
    metrics = gateway_client.get("/api/metrics", headers=headers).json()
    assert "/api/settings" in metrics["requests"]["routes"]


def test_staff_without_a_support_group_is_forbidden(gateway_client: TestClient) -> None:
    resp = gateway_client.get("/api/tickets", headers=staff("marketing"))
    assert resp.status_code == 403


def test_probes_and_public_chat_need_no_staff_login(gateway_client: TestClient) -> None:
    assert gateway_client.get("/api/health/live").status_code == 200
    assert gateway_client.get("/api/health/ready").status_code == 200
    resp = gateway_client.post("/api/public/chat", json={"message": "How do I store beans?"})
    assert resp.status_code == 200 and set(resp.json()) == {"answer"}
    staff_chat = gateway_client.post("/api/brew-buddy/chat", json={"message": "hi"})
    assert staff_chat.status_code == 401


# ------------------------------------------------------------------ privacy-safe logs


def test_request_logs_record_route_templates_not_customer_data(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="app"):
        client.get("/api/orders/search", params={"q": "9876500011"})
        client.get("/api/orders/DB10231/history")
        client.post(
            "/api/brew-buddy/chat", json={"message": "my number is 9876500011, where is my order"}
        )
    formatter = JsonFormatter()
    lines = [formatter.format(r) for r in caplog.records]
    text = "\n".join(lines)
    assert "9876500011" not in text and "DB10231" not in text
    routes = [json.loads(line).get("route") for line in lines if '"request"' in line]
    assert "/api/orders/search" in routes and "/api/orders/{order_id}/history" in routes


@pytest.fixture
def failing_client(settings) -> Iterator[TestClient]:
    # Built in a fixture: create_app reconfigures logging, which would drop caplog's handler.
    app = create_app(settings, clock=fixed_clock(NOW), assistant=build_test_assistant(settings))

    def explode(order_id: str) -> None:
        raise RuntimeError(f"customer 9876500011 on {order_id}")

    app.add_api_route("/api/boom/{order_id}", explode)
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_unhandled_errors_log_route_template_and_type_only(
    failing_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app"):
        assert failing_client.get("/api/boom/DB10231").status_code == 500
    text = "\n".join(JsonFormatter().format(r) for r in caplog.records)
    assert "9876500011" not in text and "DB10231" not in text
    errors = [json.loads(line) for line in text.splitlines() if "unhandled_error" in line]
    assert errors and errors[0]["route"] == "/api/boom/{order_id}"
    assert errors[0]["error_type"] == "RuntimeError"


def test_uvicorn_access_log_is_disabled(client: TestClient) -> None:
    assert logging.getLogger("uvicorn.access").disabled is True


def test_metrics_use_bounded_route_labels(client: TestClient) -> None:
    for order_id in ("DB10231", "DB10232", "DB10233"):
        client.get(f"/api/orders/{order_id}")
    routes = client.get("/api/metrics").json()["requests"]["routes"]
    assert routes["/api/orders/{order_id}"]["count"] == 3
    assert not any("DB1023" in r for r in routes)


# ------------------------------------------------------------------ static frontend


def test_built_frontend_is_served_with_spa_fallback(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    settings = make_settings(frontend_dist_dir=tmp_path)
    with TestClient(create_app(settings)) as c:
        assert c.get("/").text == "<div id=root></div>"
        deep = c.get("/tickets/T501")
        assert deep.status_code == 200 and "root" in deep.text
        assert deep.headers["cache-control"] == "no-cache"
        assert c.get("/assets/app.js").text == "console.log(1)"
        assert c.get("/favicon.svg").text == "<svg/>"
        assert c.get("/api/nope").status_code == 404
        assert c.get("/api/nope").json()["error"]["code"] in ("not_found", "http_error")
        assert c.get("/../backend/.env").status_code in (200, 404)
        assert "GEMINI" not in c.get("/../backend/.env").text


def test_missing_frontend_build_is_a_startup_error(tmp_path: Path) -> None:
    with pytest.raises(UnsafeConfigurationError, match="index.html"):
        create_app(make_settings(frontend_dist_dir=tmp_path))
