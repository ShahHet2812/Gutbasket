from fastapi.testclient import TestClient


def test_chat_returns_grounded_answer_with_sources(client: TestClient) -> None:
    resp = client.post("/api/brew-buddy/chat", json={"message": "How do I make cold brew at home?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["route"] == "llm"
    assert body["sources"][0]["id"] == "kb-002"
    assert "question" not in body


def test_chat_order_handover(client: TestClient) -> None:
    body = client.post("/api/brew-buddy/chat", json={"message": "where is my order??"}).json()
    assert body["route"] == "order_handover"
    assert body["llm_called"] is False


def test_chat_off_topic(client: TestClient) -> None:
    body = client.post("/api/brew-buddy/chat", json={"message": "Who won the IPL?"}).json()
    assert body["route"] == "out_of_scope"
    assert body["sources"] == []


def test_chat_validation(client: TestClient) -> None:
    assert client.post("/api/brew-buddy/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={"message": "x" * 1001}).status_code == 422
    assert client.post("/api/brew-buddy/chat", json={}).status_code == 422
    assert client.post("/api/brew-buddy/chat", content=b"not json").status_code == 422


def test_brew_buddy_health(client: TestClient) -> None:
    body = client.get("/api/brew-buddy/health").json()
    assert body["provider"] == "mock"
    assert body["mock_mode"] is True
    assert body["kb_entries"] >= 20
