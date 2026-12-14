import csv
import io
import json
import re
import uuid
from collections import Counter
from xml.sax.saxutils import escape

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from . import storage as s

router = APIRouter()
RUBRIC = [
    "Insight and failure analysis",
    "Engineering reasoning",
    "Cross-model generalizability",
    "Efficiency and scaling",
    "Clarity and visuals",
]


def read_result(folder, known):
    path = folder / "results.json"
    if (
        folder.is_symlink()
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > 5_000_000
    ):
        raise ValueError

    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("duplicate field")
        return dict(pairs)

    def invalid(_):
        raise ValueError("non-finite value")

    doc = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique,
        parse_constant=invalid,
    )

    def score(value):
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError
        return value

    def label(value):
        if not isinstance(value, str) or not re.fullmatch(
            r"[a-zA-Z0-9:._/ +@-]{1,160}", value
        ):
            raise ValueError
        return value

    if (
        not isinstance(doc, dict)
        or type(doc.get("complete")) is not bool
        or not isinstance(doc.get("tasks"), list)
    ):
        raise ValueError
    rows = {}
    for item in doc["tasks"]:
        if not isinstance(item, dict) or type(item.get("measured")) is not bool:
            raise ValueError
        key = item["id"]
        if key not in known or key in rows:
            raise ValueError
        tokens = item.get("tokens")
        if tokens is None:
            tokens = {}
        if not isinstance(tokens, dict) or any(
            type(v) is not int or v < 0 for v in tokens.values()
        ):
            raise ValueError
        seconds = item.get("seconds")
        if seconds is not None and (
            type(seconds) not in (float, int) or not 0 <= seconds < float("inf")
        ):
            raise ValueError("invalid duration")
        rows[key] = {
            "seconds": seconds,
            "score": score(item["score"]) if item["measured"] is True else None,
            "kind": label(item["kind"]),
            "tokens": {
                k: tokens[k]
                for k in ("input", "output", "cache")
                if type(tokens.get(k)) is int and tokens[k] >= 0
            },
        }
    if doc["complete"] and any(t["score"] is None for t in rows.values()):
        raise ValueError("contradictory completeness")
    if "unmeasured" in doc and sorted(doc["unmeasured"]) != sorted(
        k for k, t in rows.items() if t["score"] is None
    ):
        raise ValueError("contradictory missing tasks")
    if not rows:
        raise ValueError
    complete = doc["complete"] is True and all(
        t["score"] is not None for t in rows.values()
    )
    if (
        complete
        and abs(
            score(doc["score"]) - sum(t["score"] for t in rows.values()) / len(rows)
        )
        > 1.01e-6
    ):
        raise ValueError("inconsistent mean")
    return {
        "tasks": rows,
        "score": score(doc["score"]) if complete else None,
        "revision": label(doc["tasks_revision"]) if doc.get("tasks_revision") else None,
        "agent": label(doc["model"]),
        "judge": label(doc["judge_model"]),
        "cost": None,
    }


def frontier(points):
    """Maximize score and minimize cost, retaining ties and excluding unknowns."""
    known = [(k, x, y) for k, x, y in points if x is not None and y is not None]
    return [
        k
        for k, x, y in known
        if not any(a >= x and b <= y and (a > x or b < y) for _, a, b in known)
    ]


def groups():
    cohorts = {}
    for row in s.records("run"):
        m = row.get("measurement")
        if (
            not m
            or m["score"] is None
            or row["state"] != "complete"
            or row["config"]["action"] != "evaluate"
        ):
            continue
        config = row["config"]
        key = (
            tuple(sorted(m["tasks"])),
            m["revision"] or row["id"],
            row["upstream"],
            m["agent"],
            m["judge"],
            config["parallel"],
            config["minutes"],
            json.dumps(config["models"], sort_keys=True),
        )
        cohorts.setdefault(key, []).append(row)
    return list(cohorts.values())


class Note(BaseModel):
    category: str
    topic: str
    body: str = Field(min_length=1, max_length=4000)


@router.post("/api/notes")
def note(n: Note):
    if n.category not in RUBRIC or n.topic not in [
        "Hypothesis",
        "Configuration",
        "Observation",
        "Failure",
        "Counterevidence",
        "Decision",
        "Limitation",
        "Note",
    ]:
        raise HTTPException(422, "Invalid category")
    s.save("note", uuid.uuid4().hex, n.model_dump())
    return "Note saved"


@router.get("/api/research")
def research():
    return {
        "rubric": RUBRIC,
        "notes": s.records("note"),
        "groups": [
            {
                "id": g[0]["id"],
                "label": f"{len(g)} runs · {len(g[0]['measurement']['tasks'])} tasks · {g[0]['measurement']['agent']} · {g[0]['id'][:8]}",
                "pareto": frontier(
                    [
                        (r["id"], r["measurement"]["score"], r["measurement"]["cost"])
                        for r in g
                    ]
                ),
            }
            for g in groups()
        ],
    }


def download(data, name, mime):
    return Response(
        data,
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@router.get("/api/report")
def report():
    lines = [
        "# PITTS research notes",
        "Local evaluator previews only. Researcher notes require independent review.",
    ]
    for group in groups():
        for r in group:
            m = r["measurement"]
            lines.append(
                f"- {r['id']} · {r['config']['harness']} · {m['agent']} / {m['judge']} · {len(m['tasks'])} tasks · {m['score']}"
            )
    for n in s.records("note"):
        lines.append(f"## {n['category']} / {n['topic']}\n\n{n['body']}")
    return download("\n\n".join(lines), "research.md", "text/markdown")


@router.get("/api/csv")
def export():
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "run",
            "commit",
            "upstream",
            "harness",
            "task",
            "score",
            "status",
            "input",
            "output",
            "run_seconds",
        ]
    )
    for r in s.records("run"):
        for task, t in r.get("measurement", {}).get("tasks", {}).items():
            writer.writerow(
                [
                    r["id"],
                    r["commit"],
                    r["upstream"],
                    r["config"]["harness"],
                    task,
                    t["score"],
                    "'" + t["kind"],
                    t["tokens"].get("input"),
                    t["tokens"].get("output"),
                    r.get("seconds"),
                ]
            )
    return download(buf.getvalue(), "measurements.csv", "text/csv")


@router.get("/api/figure/{key}/{metric}")
def figure(key: str, metric: str):
    group = next((g for g in groups() if g[0]["id"] == key), [])
    values = []
    for row in group:
        m = row["measurement"]
        name = row["config"]["harness"] + " " + row["id"][:8]
        if metric == "scores":
            values.append((name, m["score"]))
        if metric == "seconds":
            values.append((name, row["seconds"]))
        if metric == "tasks":
            values.extend((name + " " + k, t["score"]) for k, t in m["tasks"].items())
        if metric == "failures":
            values.extend(
                (name + " " + k, v)
                for k, v in Counter(
                    t["kind"] for t in m["tasks"].values() if t["kind"] != "ok"
                ).items()
            )
        if metric == "tokens":
            usage = [t["tokens"] for t in m["tasks"].values()]
            if all("input" in u and "output" in u for u in usage):
                values.append((name, sum(u["input"] + u["output"] for u in usage)))
    if not group or metric not in ("scores", "seconds", "tasks", "failures", "tokens"):
        raise HTTPException(404, "No matching group")
    top = max([1] + [v for _, v in values])
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{90 + 30 * len(values)}"><rect width="100%" height="100%" fill="#101724"/><g fill="#cfe5ff" font-family="monospace" font-size="14"><text x="16" y="28">Local PLE preview / {metric} / {key[:8]}</text>'
    ]
    if not values:
        svg.append('<text x="16" y="62">No recorded values</text>')
    for i, (label, value) in enumerate(values):
        y = 65 + i * 30
        svg.append(
            f'<text x="16" y="{y}">{escape(label)}</text><rect x="720" y="{y - 12}" width="{270 * value / top}" height="12" fill="#549dff"/><text x="1000" y="{y}">{value}</text>'
        )
    return Response("".join(svg) + "</g></svg>", media_type="image/svg+xml")
