"""Task-local verification and bounded candidate selection."""

import json
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256


class Kind(StrEnum):
    mandatory = "mandatory"
    physical = "physical"
    objective = "objective"
    preference = "preference"
    unresolved = "unresolved"


class Status(StrEnum):
    unknown = "unverified"
    verified = "independently verified"
    reviewed = "model reviewed"
    failed = "failed"
    blocked = "blocked"
    na = "not applicable"


@dataclass(frozen=True)
class Requirement:
    id: str
    description: str
    source: str
    method: str
    acceptance: str
    kind: Kind = Kind.mandatory
    status: Status = Status.unknown
    candidate: str = ""
    evidence: str = ""

    def review(self, candidate, claim):
        return replace(
            self, candidate=candidate, status=Status.reviewed, evidence=claim
        )

    def invalidate(self, candidate):
        return (
            replace(self, candidate=candidate, status=Status.unknown, evidence="")
            if candidate != self.candidate
            else self
        )


@dataclass(frozen=True)
class Candidate:
    data: bytes
    ledger: tuple[Requirement, ...]

    @property
    def failures(self):
        return tuple(
            r.id
            for r in self.ledger
            if r.status in (Status.failed, Status.blocked, Status.unknown)
        )


def inspect_json(data: bytes, checks: dict[Requirement, Callable]):
    key = sha256(data).hexdigest()
    rows = []

    def record(req, ok, evidence):
        rows.append(
            replace(
                req,
                candidate=key,
                status=Status.verified if ok else Status.failed,
                evidence=evidence,
            )
        )

    try:
        obj = json.loads(data)
        valid = isinstance(obj, dict)
    except (ValueError, RecursionError):
        obj = None
        valid = False
    record(
        Requirement(
            "format", "Deliverable", "brief", "JSON parser", "Readable JSON object"
        ),
        valid,
        f"{len(data)} bytes",
    )
    for req, test in checks.items():
        if not valid:
            rows.append(
                replace(
                    req,
                    candidate=key,
                    status=Status.blocked,
                    evidence="Unreadable deliverable",
                )
            )
            continue
        try:
            ok, evidence = test(obj)
        except (KeyError, ValueError, TypeError, ArithmeticError):
            ok, evidence = False, "Missing or invalid field"
        record(req, ok, evidence)
    return Candidate(data, tuple(rows))


def select_best(initial, verify, repair, emit, cancel, limit, deadline):
    seen = set()
    best = None
    data = initial
    for step in range(limit + 1):
        if cancel() or time.monotonic() >= deadline:
            break
        item = verify(data)
        emit(step, item)
        if data in seen or (best and not set(item.failures) < set(best.failures)):
            break
        seen.add(data)
        best = item
        if (
            not item.failures
            or step == limit
            or cancel()
            or time.monotonic() >= deadline
        ):
            break
        data = repair(item)
    return best


def cistern(data):
    def volume(o):
        v = o["volume"]
        return type(v) in (float, int) and math.isclose(
            v, 2 * 1.5 * 0.8 * 1000, rel_tol=1e-9
        ), f"Observed {v} vs 2 × 1.5 × 0.8 m³ × 1000 L/m³"

    return inspect_json(
        data,
        {
            Requirement("units", "Storage unit", "brief", "symbol", "L"): lambda o: (
                o["unit"] == "L",
                o["unit"],
            ),
            Requirement(
                "volume",
                "Rectangular cistern capacity",
                "brief",
                "geometry",
                "Length × width × depth in litres",
                Kind.physical,
            ): volume,
        },
    )
