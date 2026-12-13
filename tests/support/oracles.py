"""Independent residual equations. No candidate generators or PITTS imports."""

import csv
import io
import json
import math
from fractions import Fraction


def verify(case, files):
    result = {
        "exists": all(files.get("/app/" + f) for f in case["required_deliverables"]),
        "format": False,
        "numerical": False,
        "unit": False,
        "mandatory": False,
        "provenance": False,
        "consistent": False,
    }
    try:
        row = next(csv.DictReader(io.StringIO(case["input_files"]["inputs.csv"])))
        a, b, c = [Fraction(row[k]) for k in "abc"]
        obj = json.loads(files["/app/result.json"])
        x = obj["value"]
        if (
            type(x) not in (int, float)
            or not math.isfinite(x)
            or type(obj["feasible"]) is not bool
        ):
            return result

        def eq(lhs, rhs):
            return math.isclose(lhs, rhs, rel_tol=1e-9, abs_tol=1e-10)

        checks = {
            "reaction": ("kN", eq(b * x, c * a), True),
            "deflection": ("mm", eq(48 * c * 10**6 * x / 1000, a * b * b * b), True),
            "utilization": ("ratio", eq(b * x, a + c), a <= b - c),
            "section": ("kg", eq(x / 7850, a / 100 * b / 100 * c), True),
            "earthwork": ("m3", eq(x / a, c + (b - c) / 2), True),
            "channel": ("m3/s", eq(x / (a * c), b / 100), True),
            "layout": ("m", eq(x * 2 + c, b), b >= c + a / 50),
            "estimate": ("USD", eq(x - a * b, a * b * c / 100), True),
            "series": ("A", eq(b * x + c * x, a), True),
            "drop": ("V", eq(x / (2 * c), a * b / 1000), True),
            "load": ("W", eq(x + c * b, a * b), a * b <= 300 + c * b),
            "rating": ("kW", x % b == 0 and x - b < a + c <= x, True),
            "heat": ("W", eq(x / b, a * c), True),
            "head": ("kPa", eq(1000 * x / b, 100 * a * Fraction("9.81")), True),
            "fit": ("mm", eq(2 * x + c, b), 5 * (b - c) >= a),
            "lifecycle": ("USD", eq(x * 100 / c * 0.8, a * b), True),
            "plant": ("USD", eq(x * 100, a * b * c), 10 * a <= 180),
        }
        unit, numeric, feasible = checks[case["grading_oracle_reference"]]
        result.update(
            format=True,
            numerical=numeric,
            unit=obj["unit"] == unit,
            mandatory=obj["feasible"] == feasible,
            provenance=obj["source"] == row["revision"],
        )
        if "summary.csv" in case["required_deliverables"]:
            header, line = csv.reader(io.StringIO(files["/app/summary.csv"].decode()))
            value, label = line
            result["consistent"] = (
                header == ["value", "unit"] and label == unit and eq(float(value), x)
            )
        else:
            result["consistent"] = True
    except (
        KeyError,
        TypeError,
        ValueError,
        ArithmeticError,
        RecursionError,
        csv.Error,
    ):
        pass
    return result
