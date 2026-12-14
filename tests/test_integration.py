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


def test_stage_contract(monkeypatch):
    from lab.evaluation import stage_summary

    monkeypatch.setattr(ev, "catalog", lambda: {"tasks": {"task": "mechanical"}})
    monkeypatch.setattr(ev.env, "inspect", lambda: {"Docker": "ok", "Harbor": "0.20.0"})
    args, _ = ev.plan(ev.Plan(action="build", rebuild=True))
    assert "--work" in args and "--rebuild" in args
    args, _ = ev.plan(ev.Plan(action="check", no_smoke=True, rebuild=True))
    assert "--no-smoke" in args
    summary = stage_summary(
        {
            "stages": [
                {"name": "model", "status": "warn", "detail": "private"},
                {"name": "smoke", "status": "skip"},
            ],
            "unready": "own-model",
            "ready": False,
        }
    )
    assert "private" not in str(summary) and not summary["ready"] and summary["unready"]


def test_entry(tmp_path):
    import yaml

    folder = tmp_path / "entry"
    ev.entry(folder, ev.Plan(), {"agent": "synthetic"})
    assert {p.name for p in folder.iterdir()} == {
        "requirements.txt",
        "taskbridge.py",
        "serve.py",
        "submission.yaml",
        "pitts",
    }
    assert (
        yaml.safe_load((folder / "submission.yaml").read_text())["model_api"]
        == "openai-compatible/synthetic"
    )
    assert (folder / "pitts/engine.py").read_bytes() == (
        storage.ROOT / "pitts/engine.py"
    ).read_bytes()


def test_cancel_process(tmp_path, monkeypatch):
    import sys

    client(tmp_path, monkeypatch)
    monkeypatch.setattr(storage, "PLE", tmp_path)
    marker = tmp_path / "alive"
    monkeypatch.setattr(
        ev,
        "plan",
        lambda p: (
            [
                sys.executable,
                "-c",
                "import pathlib,time; pathlib.Path('alive').touch(); time.sleep(60)",
            ],
            [],
        ),
    )
    key = ev.execute(ev.Plan(action="validate"))
    for _ in range(150):
        if marker.exists():
            break
        time.sleep(0.02)
    assert marker.exists()
    jobs.cancel(key)
    for _ in range(200):
        if key not in jobs.active:
            break
        time.sleep(0.02)
    assert storage.records("run")[0]["state"] == "cancelled" and key not in jobs.active


def test_local_probe(tmp_path, monkeypatch):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Gate(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.seen.append(req["model"])
            self.send_response(self.server.code)
            self.send_header("Location", "https://invalid.example")
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {
                        "choices": [
                            {
                                "message": {
                                    "tool_calls": [
                                        {
                                            "function": {
                                                "name": "confirm",
                                                "arguments": '{"value":17}',
                                            }
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                ).encode()
            )

    c = client(tmp_path, monkeypatch)
    with ThreadingHTTPServer(("127.0.0.1", 0), Gate) as server:
        server.seen = []
        server.code = 200
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for key in ["PITTS_AGENT_PORT", "PITTS_JUDGE_PORT"]:
                monkeypatch.setenv(key, str(server.server_port))
            for key in ["MODEL_API_KEY", "JUDGE_API_KEY", "PITTS_FREE_LOCAL"]:
                monkeypatch.setenv(key, "yes")
            assert c.post(
                "/api/settings",
                json={
                    "mode": "self-hosted",
                    "agent": "a",
                    "judge": "j",
                    "agent_port": server.server_port,
                    "judge_port": server.server_port,
                },
            ).is_success
            assert c.post("/api/probe", json={}).is_success
            assert server.seen == ["a", "j"]
            server.code = 302
            assert (
                c.post("/api/probe", json={}).status_code == 400 and ev.probed is None
            )
        finally:
            server.shutdown()


def test_synthetic_result_pipeline(tmp_path, monkeypatch):
    """Use a fixed local producer, not the official grader or a check.json."""
    import json
    import sys

    client(tmp_path, monkeypatch)
    monkeypatch.setattr(storage, "PLE", tmp_path)
    monkeypatch.setattr(ev, "catalog", lambda: {"tasks": {"a": "civil"}})
    storage.save(
        "settings",
        "local",
        {"agent": "example", "agent_port": 8090, "judge": "judge", "judge_port": 8090},
    )
    for name in ("MODEL_API_KEY", "JUDGE_API_KEY"):
        monkeypatch.setenv(name, "synthetic-only")
    producer = """import json,pathlib,sys,time
p=pathlib.Path(sys.argv[1])
p.mkdir()
(p/'results.json').write_text(json.dumps({'model':'openai-compatible/example','judge_model':'judge','complete':True,'score':0,'tasks':[{'id':'a','score':0,'kind':'ok','measured':True}]}))
time.sleep(.6)
"""
    monkeypatch.setattr(
        ev, "plan", lambda p: ([sys.executable, "-c", producer, "OUTPUT", "ENTRY"], [])
    )
    key = ev.execute(ev.Plan(tasks=["a"]))
    for _ in range(200):
        if key not in jobs.active:
            break
        time.sleep(0.02)
    r = storage.records("run")[0]
    assert r["state"] == "complete" and r["measurement"]["score"] == 0
    assert r["exit"] == 0 and "synthetic-only" not in json.dumps(r)
    assert r["config"]["tasks"] == ["a"] and r["config"]["models"]["agent"] == "example"


def test_catalog_and_target(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    monkeypatch.setattr(storage, "PLE", tmp_path)
    monkeypatch.setattr(ev, "pinned", lambda: True)
    (tmp_path / "eval").mkdir()
    (tmp_path / "kit").mkdir()
    (tmp_path / "kit/models.py").write_text('GOOGLE_CLOUD={"fixture":"test"}')
    (tmp_path / "eval/dev_set.yaml").write_text(
        "tasks: [{id: example, domain: Mechanical}]"
    )
    assert c.get("/api/status").json()["tasks"] == {"example": "Mechanical"}
    target = c.get("/api/target/fixture")
    assert "google-cloud/fixture" in target.text
    assert "fixture" not in (storage.ROOT / "submission.yaml").read_text()


def test_route_inventory():
    from fastapi.openapi.utils import get_openapi

    paths = get_openapi(title="test", version="1", routes=app.routes)["paths"]
    expected = {
        "",
        "api/status",
        "api/settings",
        "api/runs",
        "api/demo",
        "api/cancel/{key}",
        "api/access",
        "api/probe",
        "api/plan",
        "api/execute",
        "api/evidence",
        "api/evidence/design",
        "api/evidence/launch/{key}",
        "api/evidence/reproduce/{key}",
        "api/evidence/review",
        "api/evidence/package/{key}",
        "api/notes",
        "api/research",
        "api/report",
        "api/csv",
        "api/figure/{key}/{metric}",
        "api/submission",
        "api/target/{model}",
        "api/vv/inventory",
        "api/vv/start",
        "api/vv/history",
        "api/vv/report/{key}/{fmt}",
    }
    assert {k[1:] for k in paths} == expected


def test_readiness_guards(tmp_path, monkeypatch):
    import pytest
    from fastapi import HTTPException

    from lab import submission

    c = client(tmp_path, monkeypatch)
    link = tmp_path / "link"
    folder = tmp_path / "folder"
    folder.mkdir()
    link.symlink_to(folder)
    assert "Unsafe" in submission.inventory(link)
    (folder / "file").write_text("version https://git-lfs.github.com/spec/v1")
    assert "LFS" in submission.inventory(tmp_path / "folder")
    monkeypatch.setattr(storage, "PLE", tmp_path)
    (tmp_path / "runs").symlink_to(folder)
    monkeypatch.setattr(
        ev, "catalog", lambda: {"tasks": {"x": "civil"}, "models": ["fixture"]}
    )
    with pytest.raises(HTTPException):
        ev.execute(ev.Plan(action="validate"))
    monkeypatch.setattr(
        ev.env,
        "inspect",
        lambda: {"Docker": "Start Docker", "Harbor": "missing", "Free disk": "1 GiB"},
    )
    monkeypatch.setattr(ev.env, "command", lambda *args, **kw: "dirty")
    monkeypatch.setattr(ev, "local", lambda c: True)
    blocked = ev.plan(ev.Plan(tasks=["x"]))[1]
    for term in (
        "Start Docker",
        "Install Harbor",
        "Probe both",
        "Commit tracked",
        "Free at least",
    ):
        assert term in " ".join(blocked)
    assert c.post("/api/execute", json={"tasks": ["x"]}).status_code == 409


def test_cli_and_containment(tmp_path, monkeypatch):
    import json
    import sys

    import pytest

    from lab import verification as vv

    monkeypatch.setattr(storage, "HOME", tmp_path / "data")
    monkeypatch.setattr(
        sys, "argv", ["test.sh", "quick", "tests/test_engine.py::test_evidence"]
    )
    assert vv.main() == 0
    reports = storage.HOME / "reports/quick"
    assert (reports / "htmlcov/index.html").exists()
    assert json.loads((reports / "report.json").read_text())["counts"] == {"passed": 1}
    source = tmp_path / "source"
    (source / "lab").mkdir(parents=True)
    (source / "lab/foreign.py").symlink_to(tmp_path / "missing")
    monkeypatch.setattr(storage, "ROOT", source)
    with pytest.raises(ValueError):
        vv.sandbox(tmp_path / "copy")


def test_invalid_measurements(tmp_path):
    import json

    import pytest

    from lab.research import read_result

    item = {"id": "x", "kind": "ok", "score": 1, "measured": True}
    doc = {
        "complete": True,
        "judge_model": "judge",
        "model": "m",
        "score": 1,
        "tasks": [item],
    }
    for override in [
        {"tasks": []},
        {"tasks": [item, item]},
        {"complete": "false"},
        {"score": 0},
        {"model": ""},
    ]:
        (tmp_path / "results.json").write_text(json.dumps({**doc, **override}))
        with pytest.raises(ValueError):
            read_result(tmp_path, ["x"])
