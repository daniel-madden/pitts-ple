"""Worker runs only inside a disposable source copy."""

import json
import platform
import re
import resource
import sys
import time
from pathlib import Path

import pytest
from coverage import Coverage

results = []
modules = {
    "eval": "AUTH",
    "engine": "CORE",
    "property": "CORE",
    "stateful": "CORE",
    "engineering": "PEQB",
    "workstation": "CAD",
    "lab": "APP",
    "security": "AUTH",
    "protocol": "WS",
    "simulation": "WS",
    "contract": "WS",
    "research": "SCI",
    "integration": "APP",
    "resilience": "JOB",
    "browser": "APP",
}


def event(text):
    with Path("progress").open("a") as f:
        f.write(text + "\n")


def pytest_collection_finish(session):
    ids = [t.nodeid for t in session.items]
    Path("collection.json").write_text(json.dumps(ids))
    event(f"Collected {len(ids)} cases")


def pytest_runtest_logstart(nodeid, location):
    event("Running " + nodeid)


def pytest_runtest_logreport(report):
    if report.when != "call" and not report.failed and not report.skipped:
        return
    name = Path(report.nodeid.split("::")[0]).stem[5:]
    diagnostic = ""
    if report.failed or report.skipped:
        message = str(report.longrepr).splitlines()
        diagnostic = (
            " ".join(t for t in message if t.startswith(("E ", "tests/", "SKIPPED")))[
                :600
            ]
            or message[-1][:300]
        )
        diagnostic = re.sub(
            r"(?i)(bearer\s+|(?:key|token|secret)\S*\s*[=:]\s*)\S+",
            r"\1[redacted]",
            diagnostic,
        )
    status = report.outcome
    results.append(
        {
            "id": report.nodeid,
            "requirement": modules.get(name, "APP"),
            "suite": name,
            "status": status,
            "duration": round(report.duration, 5),
            "diagnostic": diagnostic,
            "replay": "./scripts/test.sh offline " + repr(report.nodeid),
        }
    )
    event(status + " " + report.nodeid)


def measure():
    c = Coverage(branch=True, source=["pitts", "lab", "serve", "taskbridge"])
    c.start()
    return c


def summary(c):
    c.stop()
    for file in ["serve.py", "taskbridge.py"]:
        c.get_data().touch_file(str(Path(file).resolve()))
    c.save()
    c.json_report(outfile="coverage.json")
    c.html_report(directory="htmlcov")
    files = json.loads(Path("coverage.json").read_text())["files"]

    def count(owned):
        selected = [
            v["summary"] for k, v in files.items() if (k != "taskbridge.py") == owned
        ]
        return {
            k: sum(r[k] for r in selected)
            for k in (
                "covered_lines",
                "num_statements",
                "covered_branches",
                "num_branches",
            )
        }

    return {"owned": count(True), "bridge": count(False)}


def scenario(data):
    from tests.support.peqb import generate, run_case, script
    from tests.support.simulator import harness

    for index in range(data["variants"]):
        case = generate(
            data["family"],
            data["seed"] + index,
            data["profile"],
            data["difficulty"],
            data["fault"],
            data["budget"],
            data["seconds"],
            data["repairs"],
        )
        event("PEQB " + case["scenario_id"])
        with harness({case["instruction"]: script(case)}, case["repairs"]) as server:
            observation = run_case(server, case, event)
            failures = [k for k, v in observation["checks"].items() if not v]
            item = {
                "id": case["scenario_id"],
                "requirement": "PEQB",
                "status": "failed" if failures else "passed",
                "diagnostic": "Unmet checks: " + ", ".join(failures)
                if failures
                else "",
                "duration": observation["trace"]["seconds"],
                **observation,
            }
            results.append(item)
            event(item["status"] + " " + item["diagnostic"])
    return int(any(r["status"] != "passed" for r in results))


def main():
    plugin = sys.modules[__name__]
    if sys.argv[1] == "discover":
        return pytest.main(["--collect-only", "-q", "tests"], plugins=[plugin])
    data = json.loads(Path("selection.json").read_text())
    start = time.monotonic()
    report = {
        "python": platform.python_version(),
        "platform": platform.system(),
        "pytest": pytest.__version__,
        "results": results,
        "scope": "VVQL internal only",
        "limitations": [
            "No official runtime or grading",
            "Scripted endpoints only",
            "No provider billing",
        ],
        "official": "Not executed by this worker",
    }
    if data["suite"] == "scenario":
        code = scenario(data)
    elif data["suite"] == "mutation":
        from tests.mutations import mutate

        results.extend(mutate(event))
        code = int(any(r["status"] != "killed" for r in results))
    else:
        cov = measure()
        targets = data["cases"] or data["files"]
        code = pytest.main(
            ["-q", "--tb=short", "--junitxml=junit.xml", *targets], plugins=[plugin]
        )
        report["coverage"] = summary(cov)
    facets = {
        "Q1 unit": {"engine", "research"},
        "Q2 integration": {"lab", "integration"},
        "Q3 internal simulation": {"simulation", "protocol", "contract", "engineering"},
        "Q4 adversarial": {"security", "resilience"},
    }
    report["qualification"] = {}
    for name, required in facets.items():
        selected = [r for r in results if r.get("suite") in required]
        covered = {r["suite"] for r in selected}
        if any(r["status"] == "failed" for r in selected):
            state = "failed"
        elif (
            data["cases"]
            or covered != required
            or code
            or not all(r["status"] == "passed" for r in selected)
        ):
            state = "not established"
        else:
            state = "tested scope passed"
        report["qualification"][name] = state
    if Path("soak.json").exists():
        report["fd_rss_kib_seconds"] = json.loads(Path("soak.json").read_text())
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["resources"] = {
        "worker_peak_kib": usage.ru_maxrss,
        "worker_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "wall_seconds": time.monotonic() - start,
    }
    Path("report.json").write_text(json.dumps(report, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
