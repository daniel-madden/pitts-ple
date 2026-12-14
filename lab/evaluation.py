import ast
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import uuid
from typing import Literal

import httpx
import yaml
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import environment as env
from . import jobs
from . import storage as s
from .research import read_result

PIN = "5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2"
token = ""
verified = False
probed = None


def pinned():
    return env.command(
        "git", "rev-parse", "HEAD", cwd=s.PLE
    ) == PIN and not env.command(
        "git", "status", "--porcelain", "--untracked-files=no", cwd=s.PLE
    )


def catalog():
    if not pinned():
        return {"tasks": {}, "models": []}
    data = yaml.safe_load((s.PLE / "eval/dev_set.yaml").read_text())
    tree = ast.parse((s.PLE / "kit/models.py").read_text())
    models = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", "") == "GOOGLE_CLOUD"
    )
    return {
        "tasks": {r["id"]: r["domain"] for r in data["tasks"]},
        "models": list(models),
    }


def hf():
    return token or os.getenv("HF_TOKEN", "")


def verify(value):
    global token, verified
    token = value
    verified = False
    if hf():
        try:
            r = httpx.get(
                "https://huggingface.co/api/datasets/google/physical-engineerings-last-exam/auth-check",
                headers={"Authorization": "Bearer " + hf()},
                timeout=10,
            )
            verified = r.status_code == 200 and "text/html" not in r.headers.get(
                "content-type", ""
            )
        except (httpx.HTTPError, ValueError):
            pass
    return (
        "Dataset authorized"
        if verified
        else "Access unverified. Check HF_TOKEN, read scope and network."
    )


def local(config):
    return (
        os.getenv("PITTS_FREE_LOCAL") == "yes"
        and config.get("mode") == "self-hosted"
        and all(
            str(config.get(role + "_port"))
            == os.getenv("PITTS_" + role.upper() + "_PORT", "8090")
            for role in ("agent", "judge")
        )
        and all(os.getenv(k) for k in ("MODEL_API_KEY", "JUDGE_API_KEY"))
        and all(config.get(k) for k in ("agent", "judge", "agent_port", "judge_port"))
    )


def url(config, role):
    return f"http://127.0.0.1:{config[role + '_port']}/v1"


def probe():
    global probed
    c = s.settings()
    probed = None
    if not local(c):
        raise HTTPException(
            403, "Requires confirmed unmetered local servers and both keys"
        )
    for role, key in (("agent", "MODEL_API_KEY"), ("judge", "JUDGE_API_KEY")):
        payload = {
            "model": c[role],
            "messages": [{"role": "user", "content": "Call confirm with value 17."}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "confirm",
                        "parameters": {
                            "type": "object",
                            "properties": {"value": {"type": "integer"}},
                            "required": ["value"],
                        },
                    },
                }
            ],
            "tool_choice": "required",
        }
        try:
            response = httpx.post(
                url(c, role) + "/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + os.environ[key]},
                trust_env=False,
                timeout=30,
            )
            fn = response.raise_for_status().json()["choices"][0]["message"][
                "tool_calls"
            ][0]["function"]
            if fn["name"] != "confirm" or json.loads(fn["arguments"]) != {"value": 17}:
                raise ValueError
        except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError):
            raise HTTPException(
                400, f"{role} tool call failed. Check gate, model and key."
            ) from None
    probed = c
    return "Both local endpoints returned the requested tool call."


class Plan(BaseModel, extra="forbid"):
    experiment: str = Field("", pattern="^([a-f0-9]{32})?$")
    action: Literal[
        "build", "validate", "artifacts", "check", "evaluate", "regrade"
    ] = "evaluate"
    harness: Literal["PITTS", "minimal"] = "PITTS"
    tasks: list[str] = Field(default_factory=list, max_length=29)
    parallel: int = Field(1, ge=1, le=29)
    minutes: int = Field(360, ge=1, le=1440)
    export: bool = False
    cancel_test: bool = False
    rebuild: bool = False
    no_smoke: bool = False
    previous: str = Field("", pattern="^([a-f0-9]{32})?$")


def plan(p):
    c = s.settings()
    blockers = []
    if p.experiment:
        from .evidence import guard

        guard(p, c)
    info = catalog()
    if not info["tasks"]:
        blockers.append("Run scripts/upstream.sh with an unchanged pinned checkout")
    if not set(p.tasks) <= info["tasks"].keys() or len(set(p.tasks)) != len(p.tasks):
        raise HTTPException(422, "Invalid cohort")
    base = ["uv", "run", "python"]
    if p.action in ("validate", "artifacts"):
        return base + ["-m", "kit", p.action, str(s.ROOT)] + (
            ["--json"] if p.action == "artifacts" else []
        ), blockers
    host = env.inspect()
    if host["Docker"].startswith("Start"):
        blockers.append(host["Docker"])
    if p.action == "build":
        return base + ["-m", "kit", "build", str(s.ROOT), "--work", "WORK"] + (
            ["--rebuild"] if p.rebuild else []
        ), blockers
    if host["Harbor"] != "0.20.0" and p.action != "check":
        blockers.append("Install Harbor 0.20.0 with websockets")
    if not verified and p.action != "check":
        blockers.append("Verify dataset access")
    if not local(c):
        blockers.append(
            "Only confirmed free local gates are authorized. See docs/LOCAL_SETUP.md"
        )
    elif probed != c:
        blockers.append("Probe both models")
    if env.command("git", "status", "--porcelain", "--untracked-files=no"):
        blockers.append("Commit tracked changes first")
    out = s.PLE / "runs"
    if p.action == "regrade":
        if not p.previous or not any(
            r.get("ref") == p.previous and r["config"].get("models") == c
            for r in s.records("run")
        ):
            blockers.append("Select a recorded run with matching settings")
        return base + [
            "eval/run.py",
            "--regrade",
            str(out / p.previous),
            "--no-export",
        ], blockers
    endpoint = url(c, "agent") if "agent_port" in c else "local gate unset"
    extra = ["--model-base-url", endpoint]
    if p.action == "check":
        return base + ["-m", "kit", "check", "ENTRY", *extra, "--work", "WORK"] + (
            ["--rebuild"] if p.rebuild else []
        ) + (["--no-smoke"] if p.no_smoke else []) + (
            ["--cancel-test"] if p.cancel_test else []
        ), blockers
    if not p.tasks:
        blockers.append("Select at least one task")
    if float(host["Free disk"].split()[0]) < 10:
        blockers.append("Free at least 10 GB for images")
    return base + [
        "eval/run.py",
        "ENTRY",
        "--tasks",
        ",".join(p.tasks),
        "--trials",
        str(p.parallel),
        "--out",
        "OUTPUT",
        *extra,
    ] + ([] if p.export else ["--no-export"]), blockers


def entry(folder, p, c):
    source = s.ROOT if p.harness == "PITTS" else s.PLE / "sample_submissions/minimal"
    folder.mkdir(mode=0o700, parents=True)
    for name in ("submission.yaml", "requirements.txt", "serve.py", "taskbridge.py"):
        path = source / name
        if path.is_symlink():
            raise ValueError
        shutil.copyfile(path, folder / name)
    if p.harness == "PITTS":
        engine = source / "pitts" / "engine.py"
        if engine.resolve() != engine:
            raise ValueError
        (folder / "pitts").mkdir()
        shutil.copyfile(engine, folder / "pitts" / "engine.py")
    spec = yaml.safe_load((folder / "submission.yaml").read_text())
    spec.update(
        model_api="openai-compatible/" + c["agent"],
        model_base_url="https://llm.example.org/v1",
    )
    (folder / "submission.yaml").write_text(yaml.safe_dump(spec))


def execute(p):
    args, blocked = plan(p)
    if blocked:
        raise HTTPException(409, " · ".join(blocked))
    c = s.settings()
    from .evidence import guard

    digest = guard(p, c) if p.experiment else None
    ref = uuid.uuid4().hex
    root = s.PLE / "runs"
    if root.is_symlink() or (
        p.action == "regrade"
        and (
            (root / p.previous).is_symlink()
            or (root / p.previous / "results.json").is_symlink()
        )
    ):
        raise HTTPException(409, "Unsafe run directory")
    folder = root / (ref + "-entry")
    out = root / ref
    auth = hf()

    def work(stop, event):
        child = {
            k: v
            for k, v in os.environ.items()
            if k
            in (
                "HOME",
                "PATH",
                "UV_CACHE_DIR",
                "DOCKER_HOST",
                "LANG",
                "XDG_RUNTIME_DIR",
            )
        }
        if p.action not in ("validate", "artifacts", "build"):
            if "ENTRY" in args:
                entry(folder, p, c)
            child.update(
                HF_TOKEN=auth,
                MODEL_API_KEY=os.environ["MODEL_API_KEY"],
                JUDGE_MODEL=c["judge"],
                JUDGE_BASE_URL=url(c, "judge"),
                JUDGE_API_KEY=os.environ["JUDGE_API_KEY"],
            )
        workdir = root / (ref + "-work")
        if "WORK" in args:
            workdir.mkdir(mode=0o700, parents=True)
        cmd = [
            {"ENTRY": str(folder), "OUTPUT": str(out), "WORK": str(workdir)}.get(a, a)
            for a in args
        ]
        event("Starting official " + p.action)
        with (
            tempfile.TemporaryFile() as receipt,
            subprocess.Popen(
                cmd,
                cwd=s.PLE,
                env=child,
                start_new_session=True,
                stdout=receipt if p.action == "artifacts" else subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as proc,
        ):
            end = time.monotonic() + p.minutes * 60
            completed = set()
            last_poll = 0
            while proc.poll() is None:
                if p.action == "evaluate" and time.monotonic() - last_poll > 3:
                    last_poll = time.monotonic()
                    try:
                        snapshot = read_result(out, p.tasks)
                    except (ValueError, KeyError, TypeError, OSError):
                        snapshot = None
                    if snapshot:
                        for task, item in snapshot["tasks"].items():
                            if task not in completed and item["score"] is not None:
                                completed.add(task)
                                event(
                                    f"{task} · {item['kind']} · {item['score']} · {len(completed)}/{len(p.tasks)} measured"
                                )
                if stop.wait(0.25) or time.monotonic() > end:
                    event("Stopping process group")
                    os.killpg(proc.pid, signal.SIGINT)
                    try:
                        proc.wait(15)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                    return {
                        "ok": False,
                        "executed": cmd,
                        "reason": "cancelled" if stop.is_set() else "timeout",
                    }
            event(f"Official {p.action} exit {proc.returncode}")
            result = {
                "ok": proc.returncode == 0,
                "exit": proc.returncode,
                "executed": cmd,
            }
            if p.action == "artifacts":
                receipt.seek(0)
                result["artifacts"] = artifact_summary(
                    json.loads(receipt.read(2_000_000)), catalog()["tasks"]
                )
                event(result["artifacts"]["assessment"])
            if p.action == "check":
                path = workdir / "check.json"
                if (
                    not path.is_symlink()
                    and path.is_file()
                    and path.stat().st_size < 2000000
                ):
                    result["check"] = stage_summary(json.loads(path.read_text()))
                    for stage in result["check"]["stages"]:
                        event(stage["name"] + " · " + stage["status"])
                else:
                    event("No official stage report")
                    result["ok"] = False
            if p.action in ("evaluate", "regrade"):
                result["ref"] = p.previous if p.action == "regrade" else ref
                try:
                    result["measurement"] = read_result(
                        root / result["ref"], catalog()["tasks"]
                    )
                except (KeyError, ValueError, TypeError, OSError, RecursionError):
                    event("Invalid or unavailable evaluator results")
                    return {**result, "ok": False, "reason": "invalid results"}
                if p.action == "evaluate" and set(
                    result["measurement"]["tasks"]
                ) != set(p.tasks):
                    event("Unexpected or missing cohort members")
                    result["ok"] = False
                m = result["measurement"]
                if (
                    m["score"] is None
                    or m["agent"] != "openai-compatible/" + c["agent"]
                    or m["judge"] != c["judge"]
                ):
                    event(
                        "Incomplete measurement or unexpected evaluator model identity"
                    )
                    result["ok"] = False
            return result

    return jobs.start(
        "PLE · " + p.action,
        {
            **p.model_dump(),
            "design_digest": digest,
            "models": c,
            "clean": not env.command("git", "status", "--porcelain"),
            "command": args,
        },
        work,
    )


def stage_summary(doc):
    """Only retain public stage names and official dispositions, never log text."""
    stages = []
    for stage in doc["stages"]:
        name = stage["name"]
        status = stage["status"]
        if name not in {
            "submission.yaml",
            "files",
            "model",
            "build",
            "listen",
            "smoke",
            "mcp",
            "cancel",
            "artifacts",
            "kit",
        }:
            name = "other"
        if status not in {"pass", "fail", "warn", "skip"}:
            raise ValueError("unknown disposition")
        stages.append({"name": name, "status": status})
    return {
        "stages": stages,
        "ready": doc.get("ready") is True,
        "untested_count": len(doc.get("untested", [])),
        "unready": bool(doc.get("unready")),
    }


def artifact_summary(doc, known):
    """Allowlist the official --json receipt. Never persist filenames or logs."""
    rows = doc["tasks"]
    if (
        doc["format"] != 1
        or len(rows) != len(known)
        or {r["id"] for r in rows} != set(known)
    ):
        raise ValueError("Unexpected artifact cohort")
    provenance = doc["provenance"]
    codes = {
        "manifest": {"ok", "invalid", "missing"},
        "harness": {"same", "changed", "docs-only"},
        "dev_set": {"same", "other"},
    }
    flags = {
        k: provenance.get(k) if provenance.get(k) in allowed else "unknown"
        for k, allowed in codes.items()
    }
    inventory = {}
    for row in rows:
        if row["status"] not in ("ok", "empty", "refused", "missing") or any(
            type(row[k]) is not int or row[k] < 0 for k in ("files", "bytes")
        ):
            raise ValueError("Unexpected artifact metadata")
        inventory[row["id"]] = {k: row[k] for k in ("files", "bytes", "status")}
    warnings = len(doc["warnings"]) + sum(len(r["warnings"]) for r in rows)
    usable = sum(r["status"] == "ok" for r in rows)
    consistent = (
        doc["accepted"] is True
        and doc["unreadable"] is False
        and not doc["problems"]
        and not warnings
        and usable == len(known) == 29
        and flags == {"manifest": "ok", "harness": "same", "dev_set": "same"}
        and provenance.get("edited") == []
        and all(r["edited"] is False for r in rows)
    )
    return {
        **flags,
        "tasks": inventory,
        "warnings": warnings,
        "accepted": doc["accepted"] is True,
        "assessment": f"{usable}/{len(known)} usable · "
        + (
            "matching receipt, review required"
            if consistent
            else "provenance or coverage unresolved"
        ),
    }
