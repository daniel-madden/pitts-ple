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

    def __post_init__(self):
        if any(
            not isinstance(v, str) or not v.strip() or "\0" in v
            for v in (self.id, self.source)
        ):
            raise ValueError("missing requirement identity or source")
        if not isinstance(self.kind, Kind) or not isinstance(self.status, Status):
            raise TypeError("invalid ledger classification")
        if self.status == Status.verified and (
            not self.candidate or not self.evidence or not self.method
        ):
            raise ValueError("verification requires evidence")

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

    def __post_init__(self):
        key = sha256(self.data).hexdigest()
        if (
            not self.ledger
            or len({r.id for r in self.ledger}) != len(self.ledger)
            or any(r.candidate != key for r in self.ledger)
        ):
            raise ValueError("invalid candidate binding")

    def better_than(self, other):
        def identity(c):
            return {(r.id, r.kind, r.source, r.method, r.acceptance) for r in c.ledger}

        if identity(self) != identity(other):
            return False

        def hard(c):
            return {
                r.id
                for r in c.ledger
                if r.kind not in (Kind.preference, Kind.objective)
                and r.id in c.failures
            }

        if hard(self) != hard(other):
            return hard(self) < hard(other)
        return set(self.failures) < set(other.failures)

    @property
    def failures(self):
        return tuple(
            r.id
            for r in self.ledger
            if r.status not in (Status.verified, Status.na) or r.kind == Kind.unresolved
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

        def unique(items):
            if len(dict(items)) != len(items):
                raise ValueError
            return dict(items)

        def finite(value):
            if not math.isfinite(float(value)):
                raise ValueError
            return float(value)

        obj = json.loads(
            data, object_pairs_hook=unique, parse_float=finite, parse_constant=finite
        )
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
        if data in seen or (best and not item.better_than(best)):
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


class Checkpoint:
    """Track a single model-declared JSON object. Never assume semantic correctness."""

    def __init__(self, path, fields, source):
        if (
            len(fields) != len(set(fields))
            or not isinstance(source, str)
            or not source.strip()
        ):
            raise ValueError("ambiguous declaration")
        self.path = path
        self.best = None
        self.checks = {
            Requirement(
                "field:" + name, "Required key", source, "membership", name
            ): lambda obj, k=name: (k in obj, "present" if k in obj else "absent")
            for name in fields
        }

    def inspect(self, data):
        candidate = inspect_json(data, self.checks)
        if self.best is None or candidate.better_than(self.best):
            self.best = candidate
        return candidate

    def regression(self, current):
        return self.best if self.best and self.best.better_than(current) else None
