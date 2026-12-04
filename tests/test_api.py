from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_endpoint():
    response = client.post(
        "/chat", json={"session_id": "api-test-1", "message": "hi copilot"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "api-test-1"
    assert len(body["reply"]) > 0


def test_history_endpoint_reflects_chat():
    client.post("/chat", json={"session_id": "api-test-2", "message": "remember pizza"})
    response = client.get("/sessions/api-test-2/history")
    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "api-test-2"
    assert len(body["history"]) == 2


def test_websocket_streams_steps_then_done():
    with client.websocket_connect("/ws/chat/ws-test-1") as websocket:
        websocket.send_json({"message": "hello over websocket"})
        messages = []
        while True:
            msg = websocket.receive_json()
            messages.append(msg)
            if msg.get("type") == "done":
                break
        assert messages[-1]["type"] == "done"
        step_messages = [m for m in messages if m.get("type") == "step"]
        assert len(step_messages) >= 1
        assert any(m.get("role") == "ai" for m in step_messages)


def test_websocket_rejects_bad_payload():
    with client.websocket_connect("/ws/chat/ws-test-2") as websocket:
        websocket.send_text("not json")
        msg = websocket.receive_json()
        assert "error" in msg
