import math

import pytest

from pitts.workstation import OPS, Body, Calculation, Project, analyze, properties


def scene():
    return Project(
        version="1",
        id="p",
        name="Bench",
        revision=0,
        unit="m",
        layers=[{"id": "a", "name": "Base", "color": "#008080"}],
        bodies=[
            Body(
                id="b",
                name="Rail",
                kind="Beam",
                layer="a",
                x=0,
                y=0,
                z=0,
                width=4,
                height=0.2,
                depth=0.1,
                yaw=0,
                load=1000,
                modulus_gpa=200,
                limit_mm=0.1,
                density=1000,
            )
        ],
    )


def test_scene():
    p = scene()
    r = analyze(p)["results"]["b"]
    assert r["mass_kg"] == pytest.approx(80) and r["peak_moment_Nm"] == 1000
    assert r["deflection_mm"] == pytest.approx(0.1)
    p.bodies[0].width = 8
    assert analyze(p)["results"]["b"]["within_limit"] is False
    p.bodies.append(p.bodies[0].model_copy(update={"id": "c", "x": 9}))
    pair = analyze(p)["pairs"][0]
    assert pair["envelope_gap_m"] == 1 and not pair["possible_overlap"]
    p.bodies[1].yaw = 90
    assert analyze(p)["pairs"][0]["envelope_gap_m"] == pytest.approx(4.95)
    p.bodies[1].x = 0
    assert analyze(p)["pairs"][0]["possible_overlap"]
    for bad in (
        {"layer": "orphan"},
        {"width": 0},
        {"width": math.inf},
        {"kind": "Pipe"},
        {"x": True},
    ):
        row = p.model_dump()
        row["bodies"][0].update(bad)
        with pytest.raises(ValueError):
            Project(**row)
    with pytest.raises(ValueError):
        Project(**(p.model_dump() | {"layers": p.layers * 2}))


def test_pipe():
    b = Body(
        id="a",
        name="Pipe",
        kind="Pipe",
        layer="a",
        width=2,
        height=3,
        depth=2,
        bore=1,
        x=0,
        y=0,
        z=0,
        yaw=23,
    )
    r = properties(b)
    assert r["volume_m3"] == pytest.approx(2.25 * math.pi)
    assert r["surface_m2"] == pytest.approx(10.5 * math.pi)
    assert r["mass_kg"] is None
    with pytest.raises(ValueError):
        Body(**(b.model_dump() | {"bore": 2}))


def test_formulas():
    expected = {
        "Force": 6,
        "Axial stress": 2 / 3,
        "Elastic strain": 2 / 3,
        "Moment": 6,
        "Capacity margin": -1,
        "Hydrostatic pressure": 24,
        "Volume flow": 6,
        "Mass flow": 6,
        "Pipe friction": 135,
        "DC current": 2 / 3,
        "DC power": 6,
        "Voltage drop": 6,
        "Series": 5,
        "Parallel": 1.2,
        "Sensible heat": 24,
        "Conduction": 4.8,
        "Expansion": 24,
        "Estimate": 6,
    }
    assert OPS.keys() == expected.keys()
    for name, total in expected.items():
        inputs = dict(zip(OPS[name][0].split("|"), range(2, 8)))
        assert Calculation(operation=name, inputs=inputs).solve()[
            "value"
        ] == pytest.approx(total)
        with pytest.raises(ValueError):
            Calculation(operation=name, inputs={"length mm": 1}).solve()
