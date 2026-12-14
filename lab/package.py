"""Deterministic allowlisted research exports, separate from kit artifacts."""

import csv
import hashlib
import io
import json
import zipfile
from xml.sax.saxutils import escape

from fastapi import APIRouter, HTTPException

from . import evidence
from . import storage as s
from .research import download

EXCLUDED = "Excludes credentials, commands, free text, raw evaluator output, paths, task contents, notes and reviewer identities. Development model IDs and dataset references are hashed. Unknown costs and measurements remain blank. Official artifacts must be handled separately."


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def figure(points):
    height = 62 + len(points) * 30
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}"><rect width="100%" height="100%" fill="white"/><text x="12" y="22">Selected task means · local research only · 0 to 1</text>'
    ]
    for i, (name, value) in enumerate(points):
        y = 50 + 30 * i
        svg.append(
            f'<text x="12" y="{y}">{escape(name)}</text><rect x="416" y="{y - 14}" width="{value * 365}" height="16" fill="#1967d2"/><text x="792" y="{y}">{value:.5f}</text>'
        )
    return "".join(svg) + "</svg>"


def public(items, runs):
    specs, results, pairs, tasks, failures, points = [], [], [], [], [], []
    for entry in items:
        d = entry["design"]
        key = d["id"]
        synthetic = d["mode"] == "synthetic"
        spec = {
            k: d[k]
            for k in (
                "id",
                "schema",
                "parent",
                "digest",
                "mode",
                "tasks",
                "domains",
                "budget",
                "arms",
                "scoring",
                "trials",
                "independent",
                "dependent",
                "controls",
                "registered",
                "commit",
                "upstream",
                "environment",
            )
        }
        spec["models"] = (
            d["models"]
            if synthetic
            else {k: s.digest(d["models"][k]) for k in ("agent", "judge")}
        )
        specs.append(spec)
        results.append(
            {
                "id": key,
                "summary": entry["summary"],
                "resources": entry.get("resources"),
                "token_frontier": entry.get("token_frontier"),
                "blockers": entry["blockers"],
                "runs": entry["runs"],
            }
        )
        for p in entry["paired"]:
            pairs.append({"experiment": key, **p})
        for r in entry["reviews"]:
            failures.append(
                {
                    "experiment": key,
                    "run": r["run"],
                    "task": r["task"],
                    "assessment": r["assessment"],
                    "criterion": r["category"],
                    "hypothesized_causes": " | ".join(r["causes"]),
                }
            )
        for sample in entry["samples"]:
            for name, t in sample["tasks"].items():
                tokens = t.get("tokens") or {}
                tasks.append(
                    {
                        "experiment": key,
                        "run": sample.get("run", entry["runs"][0]),
                        "arm": sample["arm"],
                        "trial": sample["trial"],
                        "task": name,
                        "score": t["score"],
                        "status": t["kind"]
                        if synthetic or t["kind"] == "ok"
                        else "review locally",
                        "seconds": t.get("seconds"),
                        "input_tokens": tokens.get("input"),
                        "output_tokens": tokens.get("output"),
                        "cached_tokens": tokens.get("cache"),
                        "dataset": s.digest(sample["dataset"])
                        if sample["dataset"]
                        else None,
                        "agent": s.digest(sample["agent"]),
                        "judge": s.digest(sample["judge"]),
                    }
                )
        if entry["summary"]:
            for arm, k in zip(d["arms"], ("baseline", "candidate"), strict=True):
                points.append(
                    (
                        f"{d['mode']} {key[:8]} · {arm} · n={len(entry['paired'])}",
                        entry["summary"][k],
                    )
                )
    provenance = [
        {
            k: r.get(k)
            for k in (
                "id",
                "commit",
                "upstream",
                "started",
                "finished",
                "state",
                "purpose",
                "seconds",
                "exit",
                "billed_usd",
                "environment",
                "check",
                "artifacts",
            )
        }
        for r in runs
    ]
    files = {
        "README.md": "# PITTS research record\n\n"
        + EXCLUDED
        + "\n\nVerify with `sha256sum -c checksums.sha256`.\n",
        "methodology.md": "Each trial pairs every registered task once. Differences are candidate minus baseline. Relative change uses the baseline denominator and is undefined at zero. Standard deviations are across trial means. Synthetic cistern controls use a scripted repair and integer dimensions 20 × 15 × 8 dm. No significance inference.",
        "limitations.md": EXCLUDED
        + " No hidden-task predictions. An empty comparison means insufficient evidence. Analyst claims stay local.",
        "reproduction.md": "Check out the recorded revision. Use Evaluation to register the same controls. Synthetic trials replay through Reproduce experiment. For each trial, recompute both arm means from task-results.csv before averaging across trials. Missing tasks block pairing. Development replay requires a verified dataset and model build.",
    }
    for name, obj in [
        ("experiment", specs),
        (
            "configuration",
            [
                {"experiment": x["id"], "models": x["models"], "budget": x["budget"]}
                for x in specs
            ],
        ),
        ("results", results),
        ("provenance", provenance),
        ("validation-results", [r for r in provenance if r["check"] or r["artifacts"]]),
    ]:
        if obj:
            files[name + ".json"] = json.dumps(
                obj, indent=2, sort_keys=True, allow_nan=False
            )
    for name, rows in [
        ("task-results", tasks),
        ("failure-analysis", failures),
        ("comparisons", pairs),
        (
            "resource-usage",
            [
                {k: r[k] for k in ("id", "state", "seconds", "billed_usd")}
                for r in provenance
            ],
        ),
    ]:
        if rows:
            files[name + ".csv"] = table(rows)
    if points:
        files["figures/selected-means.svg"] = figure(points)
        files["findings.md"] = "\n".join(
            f"- {name} · {value:.6f}" for name, value in points
        )
    return files


router = APIRouter(prefix="/api/evidence")


@router.get("/package/{key}")
def package(key: str):
    items = evidence.overview()["items"]
    runs = s.records("run")
    if key != "all":
        items = [x for x in items if x["design"]["id"] == key]
        if not items:
            raise HTTPException(404, "Unknown experiment")
        runs = evidence.linked(items[0]["design"], runs)
    if not items and not runs:
        raise HTTPException(409, "No evidence yet")
    files = public(items, runs)
    files["checksums.sha256"] = "".join(
        f"{hashlib.sha256(v.encode()).hexdigest()}  {k}\n"
        for k, v in sorted(files.items())
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, value in sorted(files.items()):
            archive.writestr(
                zipfile.ZipInfo(name), value, compress_type=zipfile.ZIP_DEFLATED
            )
    return download(buf.getvalue(), f"research-{key}.zip", "application/zip")
