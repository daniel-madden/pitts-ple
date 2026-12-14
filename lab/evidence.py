"""Research-only paired experiments. The autonomous entry cannot import this module."""

import json
import statistics
import time
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from pitts.engine import select_best

from . import evaluation as ev
from . import jobs
from . import storage as s
from .environment import command
from .fixture import cistern
from .research import RUBRIC, frontier

router = APIRouter(prefix="/api/evidence")
Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)
]
Key = Annotated[str, StringConstraints(pattern="^[a-f0-9]{32}$")]
CASES = {"conversion": (2.4, 2400), "resistant": (24, 24), "correct": (2400, 2400)}
FAILURES = [
    "Requirement omission",
    "Incorrect source interpretation",
    "Drawing interpretation error",
    "Incorrect units",
    "Mathematical error",
    "Physical inconsistency",
    "Incorrect material assumption",
    "Unsupported regulatory assumption",
    "Tool execution failure",
    "Missing deliverable",
    "Invalid file format",
    "Context loss",
    "Ineffective repair",
    "Regression",
    "Premature completion",
    "Timeout",
    "Infrastructure failure",
    "Judge failure",
    "Unknown cause",
]
ACTIONS = [
    "Classify failures and link counterexamples.",
    "Document assumptions, boundary conditions and independent checks.",
    "Repeat with a second eligible model.",
    "Compare runtime, tokens and cost with common accounting.",
    "Review cover, architecture, cost plot and 29-task breakdown.",
]


class Design(BaseModel, extra="forbid"):
    mode: Literal["synthetic", "development"] = "synthetic"
    question: Text
    hypothesis: Text
    acceptance: Text
    limitations: Text
    trials: int = Field(1, ge=1, le=5, strict=True)
    parent: Key | None = None
    plan: ev.Plan | None = None


def find(kind, key):
    for r in s.records(kind):
        if r["id"] == key:
            return r
    raise HTTPException(404, "Unknown " + kind)


def revision():
    return command("git", "rev-parse", "HEAD") or None


@router.post("/design")
def register(data: Design):
    if data.parent:
        find("design", data.parent)
    synthetic = data.mode == "synthetic"
    if synthetic:
        tasks = list(CASES)
        models = {"agent": "scripted-cistern/1", "judge": "integer-volume/1"}
        budget = {"seconds_per_case": 2, "max_repairs": 1, "authorized_usd": 0}
        arms = ["no repair", "bounded repair"]
        domains = {k: "Synthetic capacity" for k in tasks}
    else:
        p = data.plan
        if not p or p.action != "evaluate" or not p.tasks or p.experiment:
            raise HTTPException(422, "Select an exploratory evaluation cohort first")
        _, blocked = ev.plan(p)
        if blocked:
            raise HTTPException(409, " · ".join(blocked))
        tasks = sorted(p.tasks)
        domains = {k: ev.catalog()["tasks"][k] for k in tasks}
        models = s.settings()
        budget = {
            "minutes": p.minutes,
            "parallel": p.parallel,
            "export": p.export,
            "authorized_usd": 0,
        }
        arms = ["minimal", "PITTS"]
    spec = {
        **data.model_dump(exclude={"plan"}),
        "id": uuid.uuid4().hex,
        "schema": 1,
        "registered": time.time(),
        "tasks": tasks,
        "domains": domains,
        "models": models,
        "budget": budget,
        "arms": arms,
        "independent": "repair enabled" if synthetic else "harness implementation",
        "dependent": ["task score", "elapsed seconds"],
        "controls": ["tasks", "models", "scoring", "budget", "source"],
        "scoring": "exact litres and unit / v1"
        if synthetic
        else "PLE normalized local grader",
        "commit": revision(),
        "upstream": None if synthetic else ev.PIN,
        "environment": jobs.sources(),
    }
    spec["digest"] = s.digest(spec)
    s.save("design", spec["id"], spec)
    return spec


def drift(spec):
    now = jobs.sources()
    reasons = []
    if revision() != spec["commit"]:
        reasons.append("Git revision changed")
    for key in now:
        if spec["mode"] == "synthetic" and key in ("PITTS", "minimal"):
            continue
        if now[key] != spec["environment"][key]:
            reasons.append(key + " changed")
    if spec["mode"] == "development":
        if not ev.pinned():
            reasons.append("Evaluator revision unavailable or changed")
        if spec["models"] != s.settings():
            reasons.append("Model or judge settings changed")
    return reasons


def linked(spec, runs):
    return sorted(
        [r for r in runs if r.get("config", {}).get("experiment") == spec["id"]],
        key=lambda r: r["started"],
    )


def guard(plan, models):
    spec = find("design", plan.experiment)
    reasons = drift(spec)
    if spec["mode"] != "development" or plan.action != "evaluate":
        reasons.append("Wrong experiment type")
    if models != spec["models"] or sorted(plan.tasks) != spec["tasks"]:
        reasons.append("Cohort or model mismatch")
    if any(
        spec["budget"].get(k) != getattr(plan, k)
        for k in ("parallel", "minutes", "export")
    ):
        reasons.append("Execution budget or export changed")
    existing = [
        r
        for r in linked(spec, s.records("run"))
        if r["config"].get("harness") == plan.harness
    ]
    if len(existing) >= spec["trials"]:
        reasons.append("Registered attempts exhausted. Register a follow-up.")
    if reasons:
        raise HTTPException(409, " · ".join(reasons))
    return spec["digest"]


def simulate(stop, event, spec):
    samples = []
    for trial in range(1, spec["trials"] + 1):
        for limit, arm in enumerate(spec["arms"]):
            event(f"Synthetic trial {trial} · {arm}")
            tasks = {}
            for name, (first, second) in CASES.items():
                start = time.monotonic()
                attempts = []

                def candidate(v):
                    return json.dumps({"volume": v, "unit": "L"}).encode()

                def observe(i, c, log=attempts):
                    log.append(
                        {
                            "step": i,
                            "candidate": json.loads(c.data),
                            "discrepancies": sorted(c.failures),
                        }
                    )

                best = select_best(
                    candidate(first),
                    cistern,
                    lambda c, v=second: candidate(v),
                    observe,
                    stop.is_set,
                    limit,
                    start + 2,
                )
                if not best or stop.is_set():
                    return {"ok": False, "samples": samples}
                output = json.loads(best.data)
                # Independent decimetre calculation. No production test verdict used.
                score = int(output == {"volume": 20 * 15 * 8, "unit": "L"})
                tasks[name] = {
                    "score": score,
                    "kind": "ok" if score else "incorrect capacity",
                    "tokens": None,
                    "seconds": time.monotonic() - start,
                    "attempts": attempts,
                    "deliverable": output,
                }
            samples.append(
                {
                    "trial": trial,
                    "arm": arm,
                    "tasks": tasks,
                    "dataset": "cistern/1",
                    "agent": spec["models"]["agent"],
                    "judge": spec["models"]["judge"],
                }
            )
    return {
        "ok": True,
        "samples": samples,
        "billed_usd": 0,
        "cost_method": "offline script · no inference",
        "method": "Rectangular internal dimensions 20 × 15 × 8 dm. One cubic decimetre equals one litre. Ignore freeboard and wall thickness.",
    }


@router.post("/launch/{key}")
def launch(key: str):
    spec = find("design", key)
    issues = drift(spec)
    if issues:
        raise HTTPException(409, " · ".join(issues))
    if spec["mode"] != "synthetic":
        raise HTTPException(409, "Use Evaluation preflight for each registered arm")
    if linked(spec, s.records("run")):
        raise HTTPException(409, "Already attempted. Use Reproduce experiment.")
    return jobs.start(
        "Synthetic · paired repair control",
        {"experiment": key, "design_digest": spec["digest"], "action": "simulation"},
        lambda stop, event: simulate(stop, event, spec),
    )


@router.post("/reproduce/{key}")
def reproduce(key: str):
    spec = find("design", key)
    reasons = drift(spec)
    if not linked(spec, s.records("run")):
        reasons.append("No original execution")
    if spec["mode"] == "development":
        p = ev.Plan(
            tasks=spec["tasks"],
            minutes=spec["budget"]["minutes"],
            parallel=spec["budget"]["parallel"],
        )
        if ev.pinned():
            reasons.extend(ev.plan(p)[1])
        reasons.append(
            "Pinned evaluator fetches the latest dataset. Exact dataset and model builds cannot be guaranteed."
        )
    if reasons:
        raise HTTPException(409, " · ".join(reasons))
    child = register(
        Design(
            **{
                k: spec[k]
                for k in (
                    "mode",
                    "question",
                    "hypothesis",
                    "acceptance",
                    "limitations",
                    "trials",
                )
            },
            parent=key,
        )
    )
    return {"experiment": child["id"], "run": launch(child["id"])}


def compare(spec, rows):
    reasons = []
    samples = []
    if not rows:
        reasons.append("No executions")
    synthetic = spec["mode"] == "synthetic"
    for row in rows:
        cfg = row["config"]
        if row["state"] != "complete":
            reasons.append(row["id"] + " " + row["state"])
        if (
            cfg.get("design_digest") != spec["digest"]
            or row.get("commit") != spec["commit"]
        ):
            reasons.append("Design or commit mismatch")
        if synthetic:
            samples.extend(row.get("samples", []))
            continue
        if (
            row.get("environment") != spec["environment"]
            or row.get("upstream") != spec["upstream"]
        ):
            reasons.append("Source, host or evaluator mismatch")
        if cfg.get("models") != spec["models"] or any(
            cfg.get(k) != spec["budget"][k] for k in ("parallel", "minutes", "export")
        ):
            reasons.append("Model configuration or budget mismatch")
        m = row.get("measurement")
        if not m:
            reasons.append("No measurement")
            continue
        values = [t["score"] for t in m["tasks"].values()]
        if not values or None in values or m.get("score") is None:
            reasons.append("Unmeasured run")
        elif abs(statistics.mean(values) - m["score"]) > 1.01e-6:
            reasons.append("Inconsistent aggregate")
        if (
            m["agent"] != "openai-compatible/" + spec["models"]["agent"]
            or m["judge"] != spec["models"]["judge"]
        ):
            reasons.append("Evaluator model or judge conflicts with design")
        samples.append(
            {
                "arm": cfg["harness"],
                "trial": 1 + sum(t["arm"] == cfg["harness"] for t in samples),
                "dataset": m["revision"],
                "tasks": m["tasks"],
                "agent": m["agent"],
                "judge": m["judge"],
                "run": row["id"],
            }
        )
    if samples and (
        not all(t["dataset"] for t in samples)
        or len({t["dataset"] for t in samples}) != 1
    ):
        reasons.append("Unknown or unequal dataset revision")
    if any(
        set(t["tasks"]) != set(spec["tasks"])
        or any(q["score"] is None for q in t["tasks"].values())
        for t in samples
    ):
        reasons.append("Missing or unmeasured tasks")
    index = {(t["arm"], t["trial"]): t for t in samples}
    requested = {(a, i + 1) for a in spec["arms"] for i in range(spec["trials"])}
    if set(index) != requested or len(index) != len(samples):
        reasons.append("Missing or duplicate arm trials")
    result = {
        "samples": samples,
        "blockers": list(dict.fromkeys(reasons)),
        "paired": [],
        "summary": None,
    }
    if reasons:
        return result
    for i in range(1, spec["trials"] + 1):
        for task in spec["tasks"]:
            a, b = [index[arm, i]["tasks"][task]["score"] for arm in spec["arms"]]
            result["paired"].append(
                {
                    "trial": i,
                    "task": task,
                    "baseline": a,
                    "candidate": b,
                    "delta": b - a,
                    "relative_percent": 100 * (b - a) / a if a else None,
                }
            )
    pairs = result["paired"]
    by_trial = [
        statistics.mean(p["delta"] for p in pairs if p["trial"] == i)
        for i in range(1, spec["trials"] + 1)
    ]
    a, b = [statistics.mean(p[k] for p in pairs) for k in ("baseline", "candidate")]
    result["summary"] = {
        "tasks": len(spec["tasks"]),
        "trials": len(by_trial),
        "pairs": len(pairs),
        "baseline": a,
        "candidate": b,
        "delta": b - a,
        "relative_percent": 100 * (b - a) / a if a else None,
        "trial_delta_sample_sd": statistics.stdev(by_trial)
        if len(by_trial) > 1
        else None,
    }
    resources = []
    for arm in spec["arms"]:
        tasks = [
            t
            for sample in samples
            if sample["arm"] == arm
            for t in sample["tasks"].values()
        ]
        usage = [t.get("tokens") or {} for t in tasks]
        elapsed = [t.get("seconds") for t in tasks]
        resources.append(
            {
                "arm": arm,
                "score": statistics.mean(t["score"] for t in tasks),
                "tasks": len(tasks),
                "task_seconds": sum(elapsed) if None not in elapsed else None,
                "reported_tokens": sum(u["input"] + u["output"] for u in usage)
                if all("input" in u and "output" in u for u in usage)
                else None,
            }
        )
    result["resources"] = resources
    result["token_frontier"] = (
        frontier([(v["arm"], v["score"], v["reported_tokens"]) for v in resources])
        if all(v["reported_tokens"] is not None for v in resources)
        else None
    )
    return result


class Review(BaseModel, extra="forbid"):
    experiment: Key
    run: Key
    task: Text
    category: Text
    observation: Text
    causes: list[str] = Field(default_factory=list, max_length=19)
    hypothesis: str = Field("", max_length=1200)
    contrary: Text
    limitations: Text
    assessment: Literal[
        "untested hypothesis", "preliminary observation", "demonstrated within scope"
    ]
    reviewer: str = Field("", max_length=120)
    case: str = Field("", max_length=3500)


@router.post("/review")
def review(data: Review):
    spec = find("design", data.experiment)
    row = find("run", data.run)
    paired = compare(spec, linked(spec, s.records("run")))
    if (
        row["config"].get("experiment") != data.experiment
        or data.task not in spec["tasks"]
        or data.category not in RUBRIC
        or not set(data.causes) <= set(FAILURES)
    ):
        raise HTTPException(422, "Invalid evidence link or failure taxonomy")
    if data.assessment.startswith("demonstrated") and not paired["summary"]:
        raise HTTPException(409, "Missing matched evidence")
    key = uuid.uuid4().hex
    s.save("review", key, {**data.model_dump(), "id": key, "recorded": time.time()})
    return key


@router.get("")
def overview():
    runs = s.records("run")
    reviews = s.records("review")
    items = []
    for spec in s.records("design"):
        rows = linked(spec, runs)
        items.append(
            {
                "design": spec,
                "runs": [r["id"] for r in rows],
                "reviews": [r for r in reviews if r["experiment"] == spec["id"]],
                **compare(spec, rows),
            }
        )
    eligible = {
        x["design"]["id"]
        for x in items
        if x["summary"] and x["design"]["mode"] == "development"
    }
    rubric = [
        {
            "criterion": cat,
            "action": action,
            "linked": sorted(
                {
                    r["experiment"]
                    for r in reviews
                    if r["category"] == cat and r["experiment"] in eligible
                }
            ),
        }
        for cat, action in zip(RUBRIC, ACTIONS, strict=True)
    ]
    return {
        "items": items,
        "failures": FAILURES,
        "rubric": rubric,
        "commit": revision(),
    }
