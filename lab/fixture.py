import math

from pitts.engine import Kind, Requirement, inspect_json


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
