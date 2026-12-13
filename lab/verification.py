"""One bounded execution path for the CLI and the loopback Test Lab."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from tests.support.peqb import FAMILIES, FAULTS, PROFILES

from . import jobs
from . import storage as s
from .environment import command
from .research import download

router = APIRouter(prefix="/api/vv")
SUITES = {
    "unit": ["engine", "research"],
    "property": ["property"],
    "stateful": ["stateful"],
    "integration": ["lab", "eval", "integration"],
    "protocol": ["protocol", "contract"],
    "simulation": ["simulation"],
    "engineering": ["engineering"],
    "workstation": ["workstation"],
    "security": ["security"],
    "resilience": ["resilience"],
    "browser": ["browser"],
}
PRESETS = {
    "quick": ["unit"],
    "offline": [k for k in SUITES if k != "browser"],
    "qualification": list(SUITES),
    "stress": ["resilience", "stateful", "simulation"],
    **{k: [k] for k in SUITES},
    "soak": ["resilience"],
    "scenario": [],
    "mutation": [],
}
PROFILE = {"quick": 1, "qualification": 20, "stress": 10}
LOCK = threading.Lock()
cache = {}


class Selection(BaseModel, extra="forbid"):
    suite: str = "quick"
    cases: list[str] = Field(default_factory=list, max_length=250)
    family: str = "reaction"
    seed: int = Field(7, ge=0, le=2147483647)
    variants: int = Field(1, ge=1, le=20)
    profile: str = "cooperative"
    fault: str = "none"
    difficulty: int = Field(3, ge=3, le=6)
    budget: int = Field(32, ge=1, le=64)
    seconds: int = Field(15, ge=1, le=30)
    repairs: int = Field(2, ge=0, le=2)


def sandbox(path):
    for name in ("pitts", "lab", "tests"):
        for source in (s.ROOT / name).rglob("*"):
            example = (
                source.parent == s.ROOT / "lab/studio/examples"
                and source.suffix == ".json"
            )
            if (
                not example
                and source.suffix
                not in (".py", ".css", ".html", ".js", ".png", ".webmanifest")
            ) or "__pycache__" in source.parts:
                continue
            if source.resolve() != source:
                raise ValueError("linked source")
            dest = path / source.relative_to(s.ROOT)
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source, dest)
    for name in (
        "serve.py",
        "taskbridge.py",
        "submission.yaml",
        "requirements.txt",
        "LICENSE",
        "pyproject.toml",
    ):
        source = s.ROOT / name
        if source.resolve() != source:
            raise ValueError("linked source")
        shutil.copyfile(source, path / name)
    return {
        "HOME": str(path),
        "TMPDIR": str(path),
        "PATH": os.environ["PATH"],
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PLE_ROOT": str(path / "absent"),
        "PITTS_HOME": str(path / "state"),
        "UV_OFFLINE": "1",
        "DOCKER_HOST": "unix:///nonexistent.sock",
        "NO_PROXY": "127.0.0.1,localhost",
        "PLAYWRIGHT_BROWSERS_PATH": os.getenv(
            "PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".cache/ms-playwright")
        ),
    }


def inventory():
    stamp = tuple(
        p.stat().st_mtime_ns for p in sorted((s.ROOT / "tests").glob("test_*.py"))
    )
    with LOCK:
        if cache.get("stamp") != stamp:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                result = subprocess.run(
                    [sys.executable, "-m", "tests.worker", "discover"],
                    env=sandbox(folder),
                    cwd=folder,
                    timeout=45,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                if result.returncode:
                    raise HTTPException(
                        503,
                        "Collection failed. Check development dependencies and run pytest --collect-only.",
                    )
                cache.update(
                    stamp=stamp,
                    cases=json.loads((folder / "collection.json").read_text()),
                )
        return cache["cases"]


@router.get("/inventory")
def discover():
    return {
        "cases": inventory(),
        "suites": list(PRESETS),
        "families": {k: v[:2] for k, v in FAMILIES.items()},
        "profiles": PROFILES,
        "faults": FAULTS,
    }


def validate(sel):
    if (
        sel.suite not in PRESETS
        or sel.family not in FAMILIES
        or sel.profile not in PROFILES
        or sel.fault not in FAULTS
    ):
        raise HTTPException(422, "Unknown selection")
    if len(set(sel.cases)) != len(sel.cases):
        raise HTTPException(422, "Duplicate test identifiers")
    if sel.cases and (
        sel.suite in ("scenario", "mutation") or not set(sel.cases) <= set(inventory())
    ):
        raise HTTPException(422, "Unknown test identifier")


def run(sel, stop, event, export=None):
    validate(sel)
    payload = sel.model_dump()
    payload["files"] = [
        f"tests/test_{k}.py" for name in PRESETS[sel.suite] for k in SUITES[name]
    ]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        env = sandbox(folder)
        env["VV_VARIANTS"] = str(PROFILE.get(sel.suite, 3))
        if sel.suite in ("stress", "soak"):
            env["VV_REPEATS"] = str(25 if sel.suite == "stress" else 100)
        (folder / "selection.json").write_text(json.dumps(payload))
        feed = folder / "progress"
        feed.touch()
        status = "finished"
        with (
            subprocess.Popen(
                [sys.executable, "-m", "tests.worker", "execute"],
                cwd=folder,
                env=env,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as child,
            feed.open() as stream,
        ):
            end = time.monotonic() + 600

            def flush():
                for line in stream:
                    event(line.strip()[:300])

            try:
                while child.poll() is None:
                    flush()
                    if stop.wait(0.2) or time.monotonic() > end:
                        status = "interrupted"
                        break
            finally:
                if child.poll() is None:
                    try:
                        os.killpg(child.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        child.wait(3)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                flush()
        path = folder / "report.json"
        if not path.is_file():
            return {
                "ok": False,
                "exit": child.returncode,
                "diagnostic": status
                if status == "interrupted"
                else "Worker failed before report. Run pytest locally to inspect collection or startup.",
            }
        report = json.loads(path.read_text())
        if export:
            export.mkdir(exist_ok=True, parents=True)
            for f in ("coverage.json", "junit.xml", "browser.png"):
                if (folder / f).exists():
                    shutil.copyfile(folder / f, export / f)
            if (folder / "htmlcov").exists():
                shutil.copytree(
                    folder / "htmlcov", export / "htmlcov", dirs_exist_ok=True
                )
        report.update(
            exit=child.returncode,
            ok=child.returncode == 0 and bool(report["results"]),
            counts=dict(Counter(x["status"] for x in report["results"])),
        )
        return report


@router.post("/start")
def start(sel: Selection):
    validate(sel)
    return jobs.start(
        "VVQL · " + sel.suite,
        sel.model_dump(),
        lambda stop, event: run(sel, stop, event),
        namespace="verification",
    )


@router.get("/history")
def history():
    return s.records("verification")[:25]


def markdown(row):
    lines = [
        "# PITTS VVQL · internal evidence",
        f"Run {row['id']} · {row['state']} · commit {row['commit']}",
        f"Upstream {row['upstream'] or 'unavailable'}",
        "No official runtime or benchmark qualification follows from these checks.",
    ]
    for result in row.get("results", []):
        lines.append(
            f"- {result['status']} — {result['id']} {result.get('diagnostic', '')}"
        )
    lines += [
        "## Reproduction and observations",
        "\u0060\u0060\u0060json",
        json.dumps(row, indent=2),
        "\u0060\u0060\u0060",
    ]
    return "\n\n".join(lines)


@router.get("/report/{key}/{fmt}")
def report(key: str, fmt: str):
    row = next((r for r in s.records("verification") if r["id"] == key), None)
    if not row or fmt not in ("json", "md"):
        raise HTTPException(404, "No such report")
    return download(
        json.dumps(row, indent=2) if fmt == "json" else markdown(row),
        "qualification." + fmt,
        "application/json" if fmt == "json" else "text/markdown",
    )


def main():
    sel = Selection(
        suite=sys.argv[1] if len(sys.argv) > 1 else "offline", cases=sys.argv[2:]
    )
    start_time = time.time()
    dest = s.HOME / "reports" / sel.suite
    validate(sel)
    dest.mkdir(exist_ok=True, parents=True)
    report = run(sel, threading.Event(), lambda x: print(x, flush=True), dest)
    row = {
        **report,
        "id": str(time.time_ns()),
        "config": sel.model_dump(),
        "started": start_time,
        "seconds": time.time() - start_time,
        "state": "complete" if report["ok"] else "failed",
        "commit": command("git", "rev-parse", "HEAD"),
        "upstream": command("git", "rev-parse", "HEAD", cwd=s.PLE),
    }
    (dest / "report.json").write_text(json.dumps(row, indent=2))
    (dest / "report.md").write_text(markdown(row))
    print(row.get("counts"), row.get("coverage"), row.get("diagnostic", ""), dest)
    return 0 if row["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
