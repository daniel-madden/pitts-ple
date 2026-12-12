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
