from fastapi.testclient import TestClient

from lab import storage
from lab.app import app

client = TestClient(app, base_url="http://127.0.0.1:8765")


def test_local(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    storage.init()
    assert client.get("/").status_code == 200
    assert client.post("/api/settings", json={}).status_code == 403
    assert (
        client.post(
            "/api/settings",
            headers={"x-pitts": "1", "origin": "https://evil.example"},
            json={},
        ).status_code
        == 403
    )
    assert client.post(
        "/api/settings", headers={"x-pitts": "1"}, json={"agent": "local"}
    ).is_success
    data = client.get("/api/status").json()
    assert data["host"]["Python"] and data["settings"]["agent"] == "local"
