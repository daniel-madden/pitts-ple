import json

import pytest

from lab.research import frontier, read_result


def test_pareto():
    assert frontier(
        [
            ("a", 1, 2),
            ("b", 1, 2),
            ("c", 0.9, 2),
            ("d", 1, 3),
            ("e", 0.7, 1),
            ("f", 1, None),
        ]
    ) == ["a", "b", "e"]


def test_parser(tmp_path):
    path = tmp_path / "results.json"
    doc = {
        "model": "agent",
        "judge_model": "judge",
        "score": 0,
        "complete": False,
        "tasks": [
            {
                "id": "test",
                "kind": "no reward",
                "measured": False,
                "score": 0,
                "status": "private",
            }
        ],
    }
    path.write_text(json.dumps(doc))
    result = read_result(tmp_path, ["test"])
    assert result["score"] is None and "private" not in str(result)
    doc.update(score=0.75, complete=True)
    doc["tasks"][0].update(measured=True, score=0.75)
    path.write_text(json.dumps(doc))
    assert read_result(tmp_path, ["test"])["score"] == 0.75
    with pytest.raises(ValueError):
        read_result(tmp_path, [])
    other = tmp_path / "elsewhere"
    path.rename(other)
    path.symlink_to(other)
    with pytest.raises(ValueError):
        read_result(tmp_path, ["test"])


def test_seal(tmp_path, monkeypatch):
    from fastapi import HTTPException

    from lab import storage as s

    monkeypatch.setattr(s, "HOME", tmp_path)
    s.init()
    for state in ("running", "failed"):
        s.save("run", "id", {"state": state})
    with pytest.raises(HTTPException):
        s.save("run", "id", {"state": "complete"})
    assert s.records("run") == [{"state": "failed"}]
    with s.db() as db:
        db.execute("UPDATE records SET value='{}'")
        db.commit()
    with pytest.raises(HTTPException):
        s.records("run")


def test_ambiguous_results(tmp_path):
    path = tmp_path / "results.json"
    row = {"id": "a", "score": 0, "kind": "ok", "measured": True}
    doc = {
        "tasks": [row],
        "complete": True,
        "score": 0,
        "model": "m",
        "judge_model": "j",
    }
    for invalid in [
        dict(doc, unmeasured=["a"]),
        dict(doc, tasks=[row, row]),
        dict(doc, score=1),
        dict(doc, tasks=[dict(row, measured=False)]),
        dict(doc, tasks=[dict(row, seconds=-1)]),
    ]:
        path.write_text(json.dumps(invalid))
        with pytest.raises(ValueError):
            read_result(tmp_path, ["a"])
    path.write_text('{"score":0,' + json.dumps(doc)[1:])
    with pytest.raises(ValueError):
        read_result(tmp_path, ["a"])
