import time

from lab import jobs, storage
from lab.fixture import cistern
from pitts.engine import Status, select_best

GOOD = b'{"unit":"L","volume":2400}'
BAD = b'{"unit":"L","volume":24}'


def test_evidence():
    assert not cistern(GOOD).failures
    assert cistern(BAD).failures == ("volume",)
    assert "format" in cistern(b"[broken").failures
    r = cistern(GOOD).ledger[-1]
    assert r.review("x", "fine").status == Status.reviewed
    assert r.invalidate("changed").status == Status.unknown
    assert not r.invalidate("changed").evidence


def test_regression():
    for replacement in (BAD, b"{}", b"not json"):
        attempts = []
        best = select_best(
            BAD,
            cistern,
            lambda c, value=replacement: value,
            lambda i, c, history=attempts: history.append(i),
            lambda: False,
            5,
            time.monotonic() + 1,
        )
        assert attempts == [0, 1] and best.data == BAD
    assert select_best(BAD, cistern, None, None, lambda: True, 1, 0) is None


def test_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "HOME", tmp_path)
    storage.init()
    for state in ["cancelled", "complete"]:
        key = jobs.demo(2)
        if state == "cancelled":
            jobs.cancel(key)
        for _ in range(100):
            if key not in jobs.active:
                break
            time.sleep(0.05)
        row = storage.records("run")[0]
        assert row["state"] == state
    assert row["deliverable"]["volume"] == 2400
    assert len(storage.records("run")) == 2
