"""Adversarial competition research controls in a temporary SQLite workspace."""

import copy
import csv
import hashlib
import io
import time
import zipfile

import pytest

from lab import evidence as e
from lab import jobs, storage
from tests.test_integration import client

SPEC = {
    "question": "test-only-canary",
    "hypothesis": "One repair helps",
    "acceptance": "Positive delta",
    "limitations": "Scripted",
    "trials": 2,
}


def wait(key):
    for _ in range(200):
        if key not in jobs.active:
            return
        time.sleep(0.03)
    pytest.fail("Run did not terminate")


def test_roundtrip(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    url = "/api/evidence"
    d = c.post(url + "/design", json=SPEC).json()
    key = d["id"]
    assert c.post(url + "/design", json={**SPEC, "id": key}).status_code == 422
    assert c.post(url + "/reproduce/" + key).status_code == 409
    run = c.post(url + "/launch/" + key).json()
    wait(run)
    assert c.post(url + "/launch/" + key).status_code == 409
    entry = c.get(url).json()["items"][0]
    m = entry["summary"]
    assert m["pairs"] == 6 and m["trial_delta_sample_sd"] == 0
    assert m["baseline"] == pytest.approx(1 / 3) and m["candidate"] == pytest.approx(
        2 / 3
    )
    assert entry["paired"][0]["relative_percent"] is None
    assert entry["samples"][1]["tasks"]["resistant"]["score"] == 0
    review = {
        "experiment": key,
        "task": "resistant",
        "run": run,
        "category": e.RUBRIC[0],
        "observation": "private-text",
        "causes": ["Ineffective repair", "Incorrect units"],
        "contrary": "conversion worked",
        "limitations": "Scripted",
        "assessment": "preliminary observation",
    }
    assert c.post(url + "/review", json=review).is_success
    for k, v in [("causes", ["arbitrary"]), ("task", "unknown")]:
        assert c.post(url + "/review", json={**review, k: v}).status_code == 422
    assert not any(x["linked"] for x in c.get(url).json()["rubric"])
    raw = c.get(url + "/package/" + key).content
    assert raw == c.get(url + "/package/all").content
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for line in z.read("checksums.sha256").decode().splitlines():
            digest, name = line.split("  ")
            body = z.read(name)
            assert digest == hashlib.sha256(body).hexdigest()
            assert b"private-text" not in body and b"test-only-canary" not in body
        scores = list(csv.DictReader(io.StringIO(z.read("task-results.csv").decode())))
        assert len(scores) == 12 and sum(float(x["score"]) for x in scores) == 6
        assert all(not x["input_tokens"] for x in scores)
        assert b"Ineffective repair" in z.read("failure-analysis.csv")
        assert b"<svg" in z.read("figures/selected-means.svg")
    replay = c.post(url + "/reproduce/" + key).json()
    wait(replay["run"])
    assert replay["run"] != run and len(storage.records("run")) == 2
    child = c.get(url).json()["items"][0]
    assert child["design"]["parent"] == key and child["summary"] == m
    monkeypatch.setattr(e, "revision", lambda: "changed")
    assert c.post(url + "/reproduce/" + key).status_code == 409


def test_real_gates(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    monkeypatch.setattr(e.ev, "catalog", lambda: {"tasks": {"a": "Civil"}})
    monkeypatch.setattr(e.ev, "local", lambda settings: False)
    data = {**SPEC, "mode": "development", "plan": {"tasks": ["a"]}}
    assert c.post("/api/evidence/design", json=data).status_code == 409
    assert not storage.records("design")
    monkeypatch.setattr(e.ev, "plan", lambda plan: ([], []))
    monkeypatch.setattr(e.ev, "pinned", lambda: True)
    models = {"agent": "script", "judge": "judge"}
    storage.save("settings", "local", models)
    d = c.post("/api/evidence/design", json={**data, "trials": 1}).json()
    plan = e.ev.Plan(tasks=["a"], experiment=d["id"])
    assert e.guard(plan, models) == d["digest"]
    with pytest.raises(e.HTTPException):
        e.guard(plan.model_copy(update={"minutes": 1}), models)
    rows = []
    for arm in d["arms"]:
        cfg = {
            **plan.model_dump(),
            "harness": arm,
            "design_digest": d["digest"],
            "models": models,
        }
        rows.append(
            {
                "id": arm,
                "started": 1,
                "state": "complete",
                "config": cfg,
                "upstream": d["upstream"],
                "commit": d["commit"],
                "environment": d["environment"],
                "measurement": {
                    "score": 0,
                    "agent": "openai-compatible/script",
                    "judge": "judge",
                    "revision": "dataset",
                    "tasks": {"a": {"score": 0}},
                },
            }
        )
    assert e.compare(d, rows)["summary"]["delta"] == 0
    assert e.compare(d, rows)["token_frontier"] is None
    for r, t in zip(rows, (8, 7), strict=True):
        r["measurement"]["tasks"]["a"].update(
            tokens={"input": t, "output": 1}, seconds=1
        )
    assert e.compare(d, rows)["token_frontier"] == ["PITTS"]
    for field, value in [
        ("score", 1),
        ("agent", "other"),
        ("judge", "other"),
        ("revision", None),
        ("revision", "new"),
        ("tasks", {}),
        ("score", None),
    ]:
        bad = copy.deepcopy(rows)
        bad[0]["measurement"][field] = value
        assert not e.compare(d, bad)["summary"]
    for field, value in [
        ("upstream", "other"),
        ("state", "interrupted"),
        ("commit", "new"),
        ("environment", {}),
    ]:
        assert not e.compare(d, [rows[0], {**rows[1], field: value}])["summary"]
    assert not e.compare(d, rows[:1])["summary"]
    assert not e.compare(d, rows * 2)["summary"]
    assert c.post("/api/evidence/launch/" + d["id"]).status_code == 409


def test_artifact_provenance():
    # Metadata in memory only, never export or write a mock manifest.
    tasks = [
        {
            "id": str(i),
            "bytes": 45,
            "files": 1,
            "status": "ok",
            "warnings": [],
            "edited": False,
        }
        for i in range(29)
    ]
    known = {r["id"] for r in tasks}
    provenance = {"manifest": "ok", "harness": "same", "dev_set": "same", "edited": []}
    receipt = {
        "format": 1,
        "tasks": tasks,
        "accepted": True,
        "unreadable": False,
        "problems": [],
        "warnings": [],
        "provenance": provenance,
    }
    assert "matching receipt" in e.ev.artifact_summary(receipt, known)["assessment"]
    for field, value in [
        ("harness", "changed"),
        ("manifest", "missing"),
        ("dev_set", "other"),
        ("edited", ["file"]),
    ]:
        r = e.ev.artifact_summary(
            {**receipt, "provenance": {**provenance, field: value}}, known
        )
        assert "unresolved" in r["assessment"] and r["accepted"]
    tasks[0].update(status="missing", warnings=["test-only-canary"])
    r = e.ev.artifact_summary(receipt, known)
    assert r["assessment"].startswith("28/29") and "test-only-canary" not in str(r)
    with pytest.raises(ValueError):
        e.ev.artifact_summary(receipt, set())


def test_drift_and_missing_exports(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    api = "/api/evidence"
    assert c.get(api + "/package/all").status_code == 409
    assert c.get(api + "/package/unknown").status_code == 404
    assert c.post(api + "/launch/unknown").status_code == 404
    assert (
        c.post(api + "/design", json={**SPEC, "mode": "development"}).status_code == 422
    )
    d = c.post(api + "/design", json=SPEC).json()
    assert c.get(api).json()["items"][0]["blockers"][0] == "No executions"
    with pytest.raises(e.HTTPException):
        e.ev.plan(e.ev.Plan(experiment=d["id"]))
    monkeypatch.setattr(
        jobs, "sources", lambda: {**d["environment"], "synthetic": "modified"}
    )
    failed = c.post(api + "/launch/" + d["id"])
    assert failed.status_code == 409 and "synthetic changed" in failed.text
    assert not storage.records("run")


def test_interrupted_development(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    monkeypatch.setattr(e.ev, "catalog", lambda: {"tasks": {"a": "Civil"}})
    monkeypatch.setattr(e.ev, "plan", lambda p: ([], []))
    monkeypatch.setattr(e.ev, "pinned", lambda: True)
    models = {"agent": "agent", "judge": "judge"}
    storage.save("settings", "local", models)
    d = e.register(
        e.Design(
            **{**SPEC, "trials": 1, "mode": "development", "plan": {"tasks": ["a"]}}
        )
    )
    plan = e.ev.Plan(experiment=d["id"], tasks=["a"])
    run_id = "a" * 32
    cfg = {**plan.model_dump(), "models": models, "design_digest": d["digest"]}
    storage.save(
        "run",
        run_id,
        {
            "id": run_id,
            "state": "interrupted",
            "started": 2,
            "commit": d["commit"],
            "config": cfg,
            "environment": d["environment"],
            "upstream": d["upstream"],
        },
    )
    with pytest.raises(e.HTTPException, match="exhausted"):
        e.guard(plan, models)
    item = c.get("/api/evidence").json()["items"][0]
    assert "No measurement" in item["blockers"] and not item["summary"]
    r = c.post(
        "/api/evidence/review",
        json={
            "experiment": d["id"],
            "run": run_id,
            "task": "a",
            "category": e.RUBRIC[0],
            "observation": "Inconclusive",
            "contrary": "unknown",
            "limitations": "No result",
            "assessment": "demonstrated within scope",
        },
    )
    assert r.status_code == 409
    reply = c.post("/api/evidence/reproduce/" + d["id"])
    assert reply.status_code == 409 and "dataset" in reply.text
    monkeypatch.setattr(e.ev, "pinned", lambda: False)
    storage.save("settings", "local", {**models, "judge": "changed"})
    assert len(e.drift(d)) == 2
    assert len(storage.records("run")) == 1
    with zipfile.ZipFile(
        io.BytesIO(c.get("/api/evidence/package/all").content)
    ) as archive:
        assert b"interrupted" in archive.read("results.json")
        assert "comparisons.csv" not in archive.namelist()
