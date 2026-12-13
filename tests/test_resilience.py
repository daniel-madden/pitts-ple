import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException

from lab import jobs, storage
from lab.research import read_result
from tests.support.simulator import OUTPUT, harness, session, tool, write


def test_isolation():
    scripts = {
        k: [[write(k), tool("bash", command="pwd")], k] for k in ["left", "right"]
    }
    scripts["waiting"] = ["stall"]
    with harness(scripts) as server, ThreadPoolExecutor(3) as pool:
        futures = [
            pool.submit(session, server, k, cancel=k == "waiting") for k in scripts
        ]
        left, right, pause = [f.result() for f in futures]
        assert left["files"][OUTPUT] == b"left" and right["files"][OUTPUT] == b"right"
        assert pause["terminal"] == "done" and not pause["files"]
        assert left["usage"] == right["usage"] and not pause["usage"]


def test_faults():
    with harness(
        {
            "invalid": [b"{"],
            "nochoices": [{}],
            "budget": [[write("a"), write("b")]],
            "missing": [[tool("read_file", path="/app/missing")], "done"],
        }
    ) as server:
        for key in ("invalid", "nochoices"):
            assert session(server, key)["terminal"] == "error"
        assert session(server, "missing")["blocked"] == 1
        r = session(server, "budget", budget=1)
        assert "budget" in r["events"] and r["files"][OUTPUT] == b"a"


def test_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    storage.init()
    storage.save("run", "old", {"state": "running", "id": "old"})
    jobs.recover()
    assert storage.records("run")[0]["state"] == "interrupted"
    started = threading.Event()

    def work(stop, event):
        started.set()
        stop.wait(5)
        raise OSError("synthetic secret")

    key = jobs.start("fixture", {}, work)
    assert started.wait(2)
    with pytest.raises(HTTPException):
        jobs.start("duplicate", {}, work)
    jobs.cancel(key)
    for _ in range(100):
        if key not in jobs.active:
            break
        time.sleep(0.01)
    row = storage.records("run")[0]
    assert row["state"] == "cancelled" and "secret" not in str(row)
    with pytest.raises(HTTPException):
        jobs.cancel(key)


@pytest.mark.parametrize(
    "field,value",
    [
        ("score", float("nan")),
        ("score", 1.01),
        ("score", -0.1),
        ("score", True),
        ("measured", "yes"),
        ("tokens", {"input": -1}),
        ("tokens", []),
    ],
)
def test_result_faults(tmp_path, field, value):
    row = {"id": "a", "score": 0, "measured": True, "kind": "ok", field: value}
    doc = {
        "tasks": [row],
        "complete": True,
        "score": 0,
        "model": "x",
        "judge_model": "y",
    }
    (tmp_path / "results.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        read_result(tmp_path, ["a"])


def test_repeat_sessions():
    import os
    from pathlib import Path

    n = int(os.environ.get("VV_REPEATS", "3"))
    with harness({str(i): [[write(str(i))], "done"] for i in range(n)}) as server:
        samples = []
        proc = Path("/proc") / str(server.pid)
        for i in range(n):
            r = session(server, str(i))
            assert r["files"] == {OUTPUT: str(i).encode()} and r["calls"] == 2
            samples.append(
                (
                    len(list((proc / "fd").iterdir())),
                    int((proc / "status").read_text().split("VmRSS:")[1].split()[0]),
                    r["seconds"],
                )
            )
        assert samples[-1][0] <= samples[0][0] + 4
        if os.getenv("VV_REPEATS"):
            Path("soak.json").write_text(json.dumps(samples))
    assert not proc.exists()
