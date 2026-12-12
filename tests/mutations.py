"""Small targeted mutation set. Only run in a disposable worker."""

import subprocess
import sys
import tempfile
import time
from pathlib import Path

ENGINE = "pitts/engine.py"
SCI = "lab/research.py"
ORACLE = "tests/support/oracles.py"
MUTANTS = [
    (
        "stale evidence",
        ENGINE,
        "candidate != self.candidate",
        "False",
        "engine.py::test_evidence",
    ),
    (
        "review accepted",
        ENGINE,
        "(Status.verified, Status.na)",
        "(Status.verified, Status.na, Status.reviewed)",
        "property.py::test_review_not_proof",
    ),
    (
        "ignore cancellation",
        ENGINE,
        "cancel() or time.monotonic() >= deadline",
        "time.monotonic() >= deadline",
        "integration.py::test_stop_before_work",
    ),
    (
        "disable regression",
        ENGINE,
        "self.best and self.best.better_than(current)",
        "False",
        "protocol.py::test_checkpoint",
    ),
    (
        "missing score",
        SCI,
        'score(doc["score"]) if complete else None',
        'score(doc["score"]) if complete else 0',
        "research.py::test_parser",
    ),
    (
        "reverse dominance",
        SCI,
        "a >= x and b <= y",
        "a <= x and b <= y",
        "research.py::test_pareto",
    ),
    (
        "reject zero",
        SCI,
        "0 <= value <= 1",
        "0 < value <= 1",
        "integration.py::test_zero_score",
    ),
    (
        "free authorization",
        "lab/evaluation.py",
        'os.getenv("PITTS_FREE_LOCAL") == "yes"',
        "True",
        "integration.py::test_no_authorization",
    ),
    (
        "double artifact limit",
        "lab/submission.py",
        "512 * 1024**2",
        "1024 * 1024**2",
        "integration.py::test_artifact_limit",
    ),
    (
        "ignore units",
        ORACLE,
        'unit=obj["unit"] == unit',
        "unit=True",
        "engineering.py::test_balances[reaction]",
    ),
    (
        "false feasibility",
        ORACLE,
        'mandatory=obj["feasible"] == feasible',
        "mandatory=True",
        "engineering.py::test_balances[load]",
    ),
    (
        "wrong conversion",
        ORACLE,
        "x / 7850",
        "x / 7800",
        "engineering.py::test_balances[section]",
    ),
    (
        "allow tolerance",
        ORACLE,
        "rel_tol=1e-9",
        "rel_tol=1.0",
        "engineering.py::test_balances[heat]",
    ),
    (
        "ignore consistency",
        ORACLE,
        'if "summary.csv" in case["required_deliverables"]:',
        "if False:",
        "engineering.py::test_balances[earthwork]",
    ),
]


def mutate(event):
    from lab.verification import sandbox

    for name, path, old, new, test in MUTANTS:
        start = time.monotonic()
        status = "invalid"
        target = "tests/test_" + test
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = sandbox(root)
            code = (root / path).read_text()
            if code.count(old) == 1:

                def execute(target=target, root=root, env=env):
                    return subprocess.run(
                        [sys.executable, "-m", "pytest", "-xq", target],
                        cwd=root,
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=35,
                        check=False,
                    ).returncode

                try:
                    if execute() == 0:
                        (root / path).write_text(code.replace(old, new))
                        outcome = execute()
                        status = {0: "survived", 1: "killed"}.get(outcome, "invalid")
                except subprocess.TimeoutExpired:
                    status = "timed out"
        event(status + " " + name)
        yield {
            "id": name,
            "status": status,
            "duration": round(time.monotonic() - start, 3),
            "test": target,
            "module": path,
        }
