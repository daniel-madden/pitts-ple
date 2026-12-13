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


class LinkedSnapshot:
    """A task-local JSON/one-row CSV pair sharing explicitly named scalar fields."""

    def __init__(self, primary, summary, fields):
        from pathlib import PurePosixPath

        for path, suffix in [(primary, ".json"), (summary, ".csv")]:
            p = PurePosixPath(path)
            if not p.is_absolute() or ".." in p.parts or p.suffix != suffix:
                raise ValueError("Invalid deliverable path")
        if (
            not fields
            or len(set(fields)) != len(fields)
            or any(not x.strip() for x in fields)
        ):
            raise ValueError("Missing or duplicate shared fields")
        self.paths = (primary, summary)
        self.fields = tuple(fields)
        self.snapshot = None

    def consistent(self, data):
        import csv
        import io

        try:
            raw, report = data
            if len(raw) + len(report) > 2_000_000 or inspect_json(raw, {}).failures:
                return False
            obj = json.loads(raw)
            header, row = csv.reader(io.StringIO(report.decode("utf8")), strict=True)
            if len(set(header)) != len(header) or len(header) != len(row):
                return False
            values = dict(zip(header, row, strict=True))
            return all(
                type(obj[k]) in (str, float, int) and str(obj[k]) == values[k]
                for k in self.fields
            )
        except (ValueError, KeyError, csv.Error, TypeError, RecursionError):
            return False

    async def read(self, session):
        return tuple([await session.read_file(path) for path in self.paths])

    async def capture(self, session):
        data = await self.read(session)
        if not self.consistent(data):
            return False
        self.snapshot = data
        return True

    async def restore(self, session):
        if self.snapshot is None:
            raise ValueError("No consistent snapshot")
        for path, data in zip(self.paths, self.snapshot, strict=True):
            if session.cancelled.is_set():
                raise InterruptedError
            await session.write_file(path, data)
        if await self.read(session) != self.snapshot:
            raise OSError("Incomplete restore")
