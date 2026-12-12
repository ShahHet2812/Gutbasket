from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import build_test_assistant, make_settings


def test_chat_returns_grounded_answer_with_sources(client: TestClient) -> None:
    resp = client.post("/api/brew-buddy/chat", json={"message": "How do I make cold brew at home?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["route"] == "llm"
    assert body["sources"][0] == {"id": "kb-002", "title": body["sources"][0]["title"],
                                  "score": body["sources"][0]["score"], "kind": "retrieved"}  # fmt: skip
    assert "question" not in body


def test_chat_order_handover_cites_policy(client: TestClient) -> None:
    body = client.post("/api/brew-buddy/chat", json={"message": "where is my order??"}).json()
    assert body["route"] == "order_handover"
    assert body["llm_called"] is False
    assert [s["id"] for s in body["sources"]] == ["kb-004", "kb-019"]
    assert all(s["kind"] == "policy" for s in body["sources"])


def test_chat_medical_referral(client: TestClient) -> None:
    body = client.post(
        "/api/brew-buddy/chat", json={"message": "Can I drink cold brew while pregnant?"}
    ).json()
    assert body["route"] == "medical_referral" and body["medical"] is True
    assert [s["id"] for s in body["sources"]] == ["kb-003"]


def test_chat_off_topic_points_to_support(client: TestClient) -> None:
    body = client.post("/api/brew-buddy/chat", json={"message": "Who won the IPL?"}).json()
    assert body["route"] == "out_of_scope"
    assert [s["id"] for s in body["sources"]] == ["kb-019"]


def test_chat_validation(client: TestClient) -> None:
    assert client.post("/api/brew-buddy/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={"message": "x" * 1001}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={}).status_code == 422
    assert client.post("/api/brew-buddy/chat", content=b"not json").status_code == 422


def test_validation_errors_do_not_echo_customer_input(client: TestClient) -> None:
    body = client.post("/api/brew-buddy/chat", json={"message": "9876500011" * 120}).json()
    assert "9876500011" not in str(body)


def test_brew_buddy_health(client: TestClient) -> None:
    body = client.get("/api/brew-buddy/health").json()
    assert body["provider"] == "mock"
    assert body["mock_mode"] is True and body["provider_status"] == "offline_mock"
    assert body["kb_entries"] == 20


def test_public_chat_returns_only_the_answer(client: TestClient) -> None:
    body = client.post(
        "/api/public/chat", json={"message": "How do I make cold brew at home?"}
    ).json()
    assert set(body) == {"answer"}


def test_chat_is_rate_limited() -> None:
    settings = make_settings(chat_rate_limit_per_minute=2)
    app = create_app(settings, assistant=build_test_assistant(settings))
    with TestClient(app) as c:
        codes = [
            c.post("/api/public/chat", json={"message": "How to store beans?"}).status_code
            for _ in range(3)
        ]
        assert codes == [200, 200, 429]
        assert (
            c.post("/api/public/chat", json={"message": "hi"}).json()["error"]["code"]
            == "rate_limited"
        )
