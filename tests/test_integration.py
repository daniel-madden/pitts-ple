import time

from fastapi.testclient import TestClient

from lab import evaluation as ev
from lab import jobs, storage
from lab.app import app


def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    storage.init()
    return TestClient(app, base_url="http://localhost", headers={"x-pitts": "1"})


def test_inventory(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    ids = c.get("/api/vv/inventory").json()["cases"]
    assert "tests/test_engine.py::test_evidence" in ids
    assert c.post("/api/vv/start", json={"cases": ["--help"]}).status_code == 422
    assert c.post("/api/vv/start", json={"suite": "unknown"}).status_code == 422
    key = c.post(
        "/api/vv/start", json={"cases": ["tests/test_engine.py::test_evidence"]}
    ).json()
    for _ in range(300):
        if key not in jobs.active:
            break
        time.sleep(0.1)
    row = c.get("/api/vv/history").json()[0]
    assert row["state"] == "complete" and row["counts"] == {"passed": 1}, row
    assert c.get("/api/runs").json() == []
    for fmt in ["md", "json"]:
        assert key in c.get(f"/api/vv/report/{key}/{fmt}").text
    assert c.get("/api/vv/report/missing/json").status_code == 404


def test_api(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    routes = {r.path for r in app.routes if hasattr(r, "path")}
    assert {"/api/settings", "/api/access", "/api/execute"} <= routes
    for route in ("settings", "plan", "execute", "access", "notes", "vv/start"):
        assert c.post("/api/" + route, json=[]).status_code == 422
    assert c.post("/api/probe", json={}).status_code == 403
    assert c.post("/api/demo?limit=8", json={}).status_code == 422
    assert c.post("/api/cancel/stale", json={}).status_code == 409
    assert c.get("/api/target/not-registered").status_code == 422
    assert c.get("/api/figure/unknown/tasks").status_code == 404
    assert (
        c.post(
            "/api/notes", json={"category": "bad", "topic": "Note", "body": "invalid"}
        ).status_code
        == 422
    )
    assert c.post(
        "/api/notes",
        json={"category": "Engineering reasoning", "topic": "Note", "body": "a' ?"},
    ).is_success
    assert "a' ?" in c.get("/api/report").text
    assert c.get("/api/csv").text.startswith("run,commit")
    assert c.get("/api/submission").json()["Submission"] == "Not established"
    assert c.get("/api/research").json()["notes"][0]["topic"] == "Note"


def test_analysis(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    for i, revision in enumerate(["R1", "R1", "R2"]):
        m = {
            "score": 0.5,
            "revision": revision,
            "agent": "a",
            "judge": "b",
            "cost": None,
            "tasks": {
                "task": {
                    "kind": "harness",
                    "tokens": {"input": 2, "output": 1},
                    "score": 0.5,
                }
            },
        }
        storage.save(
            "run",
            str(i),
            {
                "commit": "test",
                "upstream": "p",
                "id": str(i),
                "state": "complete",
                "config": {
                    "action": "evaluate",
                    "minutes": 60,
                    "parallel": 1,
                    "models": {},
                    "harness": "PITTS",
                },
                "measurement": m,
                "seconds": 2,
            },
        )
    groups = c.get("/api/research").json()["groups"]
    assert len(groups) == 2 and all(not g["pareto"] for g in groups)
    for metric in ["seconds", "tokens", "tasks", "scores", "failures"]:
        chart = c.get(f"/api/figure/1/{metric}")
        assert chart.is_success and "<rect" in chart.text
    assert "task" in c.get("/api/csv").text
    assert "PITTS" in c.get("/api/report").text


def test_plans(monkeypatch):
    monkeypatch.setattr(ev, "catalog", lambda: {"tasks": {"x": "civil"}})
    monkeypatch.setattr(
        ev.env,
        "inspect",
        lambda: {"Docker": "ok", "Harbor": "0.20.0", "Free disk": "12 GiB"},
    )
    for action in ("evaluate", "regrade", "check", "artifacts", "validate"):
        cmd, blocks = ev.plan(ev.Plan(action=action, tasks=["x"], cancel_test=True))
        assert cmd[:3] == ["uv", "run", "python"]
        if action == "check":
            assert "--cancel-test" in cmd and blocks
        if action == "evaluate":
            assert "--no-export" in cmd and blocks


def test_stop_before_work():
    from pitts.engine import select_best

    assert (
        select_best(b"candidate", None, None, None, lambda: True, 2, float("inf"))
        is None
    )


def test_zero_score(tmp_path):
    import json

    from lab.research import read_result

    doc = {
        "model": "a",
        "judge_model": "b",
        "complete": True,
        "score": 0,
        "tasks": [{"measured": True, "id": "x", "score": 0, "kind": "ok"}],
    }
    (tmp_path / "results.json").write_text(json.dumps(doc))
    assert read_result(tmp_path, ["x"])["score"] == 0


def test_no_authorization(monkeypatch):
    monkeypatch.delenv("PITTS_FREE_LOCAL", raising=False)
    for k in ("MODEL_API_KEY", "JUDGE_API_KEY"):
        monkeypatch.setenv(k, "fixture")
    assert not ev.local(
        {
            "agent": "a",
            "judge": "j",
            "mode": "self-hosted",
            "agent_port": 8090,
            "judge_port": 8090,
        }
    )


def test_artifact_limit(tmp_path):
    from lab.submission import inventory

    with (tmp_path / "sparse").open("wb") as f:
        f.truncate(512 * 1024**2)
        assert "Over" not in inventory(tmp_path)
        f.truncate(512 * 1024**2 + 1)
        assert "Over" in inventory(tmp_path)
