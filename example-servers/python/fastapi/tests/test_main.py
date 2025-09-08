from fastapi.testclient import TestClient
import os

from app.main import app


client = TestClient(app)


def test_root_ok():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json().get("message")


def test_get_conversation_requires_auth_header():
    resp = client.get("/conversations/test123")
    assert resp.status_code == 401


def test_proxy_requires_api_key_env(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    resp = client.get("/containers/abc/files/def")
    assert resp.status_code == 500
    assert "OPENAI_API_KEY" in resp.json().get("detail", "")


def test_create_conversation_happy_path(monkeypatch):
    class DummyConv:
        def __init__(self, cid="conv_123"):
            self.id = cid
            self.created_at = 0
            self.metadata = {"user_id": "user-1"}

    # Mock OpenAI conversations API used by the route
    import types
    import app.main as main_mod

    dummy_api = types.SimpleNamespace(
        create=lambda metadata=None: DummyConv(),
        retrieve=lambda cid: DummyConv(cid),
    )

    monkeypatch.setattr(main_mod, "openai", types.SimpleNamespace(conversations=dummy_api))

    resp = client.post("/conversations", headers={"X-UserId": "user-1"}, json={})
    assert resp.status_code == 201
    assert resp.headers.get("Location", "").startswith("/conversations/")
