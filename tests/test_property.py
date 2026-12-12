import hashlib
import json
from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lab.fixture import cistern
from lab.research import frontier
from pitts.engine import Candidate, Checkpoint, Kind, Requirement, Status


def candidate(data, status, soft):
    key = hashlib.sha256(data).hexdigest()
    r = Requirement(
        "capacity",
        "limit",
        "drawing",
        "calc",
        "positive",
        candidate=key,
        status=status,
        evidence="e",
    )
    return Candidate(
        data, (r, replace(r, id="paint", kind=Kind.preference, status=soft))
    )


def test_review_not_proof():
    a = candidate(b"a", Status.reviewed, Status.verified)
    assert a.failures == ("capacity",)
    assert candidate(b"b", Status.verified, Status.failed).better_than(a)
    with pytest.raises(ValueError):
        Candidate(b"new", a.ledger)
    with pytest.raises(ValueError):
        Candidate(a.data, a.ledger * 2)
    with pytest.raises(ValueError):
        Checkpoint("/a.json", ["a", "a"], "brief")
    with pytest.raises(ValueError):
        replace(a.ledger[0], source=" ")
    with pytest.raises(ValueError):
        replace(a.ledger[0], id="")


@given(st.floats(allow_nan=True, allow_infinity=True))
def test_volume(value):
    c = cistern(json.dumps({"unit": "L", "volume": value}).encode())
    if not c.failures:
        assert abs(value - 2400) <= 2.401e-6


@given(st.lists(st.tuples(st.integers(-20, 20), st.integers(0, 20)), max_size=25))
def test_pareto(points):
    expected = set()
    for i, (score, cost) in enumerate(points):
        if (
            max(s for s, c in points if c <= cost) == score
            and min(c for s, c in points if s >= score) == cost
        ):
            expected.add(i)
    assert set(frontier([(i, *p) for i, p in enumerate(points)])) == expected


@pytest.mark.parametrize(
    "payload", [b'{"a":NaN}', b'{"a":1,"a":2}', b'{"a":Infinity}', b'{"a":1e999}']
)
def test_ambiguous(payload):
    assert "format" in Checkpoint("/a.json", ["a"], "brief").inspect(payload).failures
