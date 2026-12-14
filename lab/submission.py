import os
import re
import stat
import subprocess
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

from . import environment as env
from . import evaluation as ev
from . import storage as s
from .research import download

router = APIRouter()


def inventory(folder):
    if folder.is_symlink():
        return "Unsafe link"
    if not folder.is_dir():
        return "Missing · generate via eval/run.py"
    size = count = 0

    def fail(exc):
        raise exc

    for root, dirs, files in os.walk(folder, onerror=fail):
        for name in dirs + files:
            path = Path(root) / name
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                return "Link or special file detected"
            count += 1
            size += info.st_size
            if count > 10000 or size > 512 * 1024**2:
                return "Over artifact limits"
            with path.open("rb") as stream:
                if stream.read(48).startswith(
                    b"version https://git-lfs.github.com/spec"
                ):
                    return "Git LFS pointer detected"
    return f"{count} files · {size} bytes · official review required"


def scan():
    pattern = r"(hf_[A-Za-z0-9]{25,}|sk-[a-zA-Z0-9_-]{24,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[A-Za-z0-9]{30,})"
    result = subprocess.run(
        ["git", "grep", "-qI", "-E", pattern, "HEAD"],
        cwd=s.ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return {
        0: "Possible credential · inspect locally",
        1: "No common patterns in HEAD · manual review required",
    }.get(result.returncode, "Unknown")


@router.get("/api/submission")
def status():
    commit = env.command("git", "rev-parse", "HEAD")
    dirty = bool(env.command("git", "status", "--porcelain"))
    files = {
        name: "Present"
        if (s.ROOT / name).is_file() and not (s.ROOT / name).is_symlink()
        else "Missing or linked"
        for name in [
            "serve.py",
            "pitts/engine.py",
            "taskbridge.py",
            "submission.yaml",
            "requirements.txt",
            "LICENSE",
        ]
    }
    model = "Unknown"
    if files["submission.yaml"] == "Present":
        try:
            model = yaml.safe_load((s.ROOT / "submission.yaml").read_text())[
                "model_api"
            ]
        except (yaml.YAMLError, TypeError, KeyError):
            pass
    allowed = ["google-cloud/" + k for k in ev.catalog()["models"]]
    checks = {
        "validate": "Not verified for clean HEAD",
        "check": "Final sponsored runtime unverified",
        "artifacts": "Not verified for clean HEAD",
    }
    for r in reversed(s.records("run")):
        if (
            r["kind"] in ("PLE · validate", "PLE · artifacts")
            and r["commit"] == commit
            and not dirty
            and r["config"].get("clean")
            and r["state"] in ("complete", "failed")
        ):
            if r.get("artifacts"):
                receipt = r["artifacts"]
                checks["Artifact provenance"] = (
                    receipt["assessment"]
                    + " · harness "
                    + receipt["harness"]
                    + " · dataset "
                    + receipt["dev_set"]
                    + " · warnings "
                    + str(receipt["warnings"])
                )
            checks[r["config"]["action"]] = (
                r["state"] + " · exit " + str(r.get("exit", "unknown"))
            )
    return {
        "Commit": commit,
        "Working tree": "Modified" if dirty else "Clean",
        **files,
        "Sponsored model": model if model in allowed else "Unconfirmed",
        "Artifacts": inventory(s.ROOT / "artifacts"),
        "Credential scan": scan(),
        **checks,
        "Writeup": "Manual review pending",
        "Submission": "Not established",
    }


@router.get("/api/target/{model}")
def target(model: str):
    if model not in ev.catalog()["models"]:
        raise HTTPException(422, "Unknown sponsored model")
    path = s.ROOT / "submission.yaml"
    if path.is_symlink():
        raise HTTPException(400, "Unsafe link")
    content = re.sub(
        r"^model_api: .*",
        "model_api: google-cloud/" + model,
        path.read_text(),
        flags=re.MULTILINE,
    )
    return download(content, "submission.yaml", "text/yaml")
