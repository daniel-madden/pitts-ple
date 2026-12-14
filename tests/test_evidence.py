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
    for field, value in [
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
