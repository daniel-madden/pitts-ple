import json
import os

import pytest

from tests.support.peqb import FAMILIES, control, generate, run_case, script, verify
from tests.support.simulator import OUTPUT, harness


@pytest.mark.parametrize("family", FAMILIES)
def test_balances(family):
    for seed in range(int(os.getenv("VV_VARIANTS", "3"))):
        case = generate(family, seed, difficulty=5)
        obj = control(case)
        files = {
            OUTPUT: json.dumps(obj).encode(),
            "/app/summary.csv": f"value,unit\n{obj['value']},{obj['unit']}\n".encode(),
        }
        assert all(verify(case, files).values()), case
        for key, bad, metric in [
            ("value", obj["value"] + 1, "numerical"),
            ("unit", "?", "unit"),
            ("feasible", not obj["feasible"], "mandatory"),
            ("source", "A", "provenance"),
        ]:
            assert not verify(
                case, {**files, OUTPUT: json.dumps({**obj, key: bad}).encode()}
            )[metric]
        assert not verify(case, {**files, "/app/summary.csv": b"value,unit\n0,kg"})[
            "consistent"
        ]
        assert not verify(case, {OUTPUT: b""})["exists"]
        assert not verify(case, {})["format"]


def test_transform():
    c = generate("reaction", 1)
    c["input_files"]["inputs.csv"] = "revision,a,b,c\nB,10,20,4\n"
    assert control(c)["value"] == 2
    c["input_files"]["inputs.csv"] = "revision,a,b,c\nB,20,20,4\n"
    assert control(c)["value"] == 4
    c["input_files"] = dict(reversed(list(c["input_files"].items())))
    assert control(c)["value"] == 4


def test_peqb():
    cases = [generate(f, 82, difficulty=5) for f in FAMILIES]
    with harness({c["instruction"]: script(c) for c in cases}) as server:
        for case in cases:
            report = run_case(server, case)
            assert all(report["checks"].values()), report
