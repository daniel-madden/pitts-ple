import hashlib
import json
import platform
import threading
import time
import uuid
from dataclasses import asdict
from importlib.metadata import version

from fastapi import HTTPException

from lab.fixture import cistern
from pitts.engine import select_best

from . import storage as s
from .environment import command

lock = threading.Lock()
active = {}


def sources():
    names = ["serve.py", "taskbridge.py", "requirements.txt", "submission.yaml"]

    def snapshot(root, files):
        hashes = {}
        for name in files:
            path = root / name
            if path.resolve() != path or not path.is_file():
                return None
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return s.digest(hashes)

    return {
        "PITTS": snapshot(s.ROOT, [*names, "pitts/engine.py"]),
        "minimal": snapshot(s.PLE / "sample_submissions/minimal", names),
        "synthetic": snapshot(
            s.ROOT,
            ["lab/fixture.py", "lab/jobs.py", "pitts/engine.py", "lab/evidence.py"],
        ),
        "lock": snapshot(s.ROOT, ["uv.lock"]),
        "platform": platform.system() + " " + platform.machine(),
        "python": platform.python_version(),
        "versions": {k: version(k) for k in ["fastapi", "pydantic", "httpx"]},
    }


def recover(namespace="run"):
    for row in s.records(namespace):
        if row["state"] == "running":
            row["state"] = "interrupted"
            s.save(namespace, row["id"], row)


def start(kind, config, work, namespace="run"):
    with lock:
        if active:
            raise HTTPException(409, "A job is already running")
        key = uuid.uuid4().hex
        stop = threading.Event()
        row = {
            "id": key,
            "kind": kind,
            "config": config,
            "commit": command("git", "rev-parse", "HEAD") or None,
            "upstream": command("git", "rev-parse", "HEAD", cwd=s.PLE),
            "started": time.time(),
            "state": "running",
            "events": [],
        }

        if namespace == "run":
            row.update(
                schema=1,
                environment=sources(),
                purpose="registered" if config.get("experiment") else "exploratory",
                finished=None,
                billed_usd=None,
                tool_usage=None,
            )

        def persist():
            s.save(namespace, key, row)

        def event(message):
            row["events"].append(message)
            row["events"] = row["events"][-80:]
            persist()

        def run():
            try:
                row.update(work(stop, event))
                row["state"] = "complete" if row.get("ok", True) else "failed"
            except Exception:  # noqa: BLE001 - never persist potentially sensitive exceptions
                row["state"] = "failed"
                row["events"].append(
                    "Execution error. Check prerequisites and file permissions."
                )
            finally:
                with lock:
                    if stop.is_set():
                        row["state"] = "cancelled"
                    row["finished"] = time.time()
                    row["seconds"] = round(row["finished"] - row["started"], 3)
                    try:
                        persist()
                    finally:
                        active.pop(key, None)

        persist()
        active[key] = stop
        threading.Thread(target=run, daemon=True).start()
        return key


def cancel(key):
    with lock:
        if key not in active:
            raise HTTPException(409, "Run already ended")
        active[key].set()
    return "Cancellation requested"


def demo(limit):
    def work(stop, event):
        event(
            "Synthetic fixture · rectangular cistern 2 × 1.5 × 0.8 m. Report capacity in L."
        )

        def emit(i, c):
            event(
                f"Candidate {i + 1} · {c.data.decode()} · discrepancies: {', '.join(c.failures) or 'none'}"
            )
            stop.wait(1.5)

        def repair(c):
            event("Mock repair · correct cubic metre to litre conversion")
            return b'{"volume":2400,"unit":"L"}' if "volume" in c.failures else c.data

        best = select_best(
            b'{"volume":2.4,"unit":"L"}',
            cistern,
            repair,
            emit,
            stop.is_set,
            limit,
            time.monotonic() + 30,
        )
        if stop.is_set() or not best:
            return {"ok": False}
        return {
            "deliverable": json.loads(best.data),
            "ledger": [asdict(r) for r in best.ledger],
            "ok": not best.failures,
        }

    return start(
        "Synthetic · mocked responses",
        {"repair_limit": limit, "fixture": "cistern-v1"},
        work,
    )
