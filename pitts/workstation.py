"""Model-free scene. SI, right-handed Y up, centre origins, yaw about Y."""

from math import cos, dist, pi, radians, sin
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]
Label = Annotated[
    str, Field(min_length=1, max_length=80, pattern=r"^[\p{L}\p{N} _.-]+$")
]
Size = Annotated[float, Field(ge=1e-6, le=1e5)]
Coord = Annotated[float, Field(ge=-1e6, le=1e6)]
UNITS = {"m": 1, "mm": 0.001, "ft": 0.3048, "in": 0.0254}
SOURCE = "PITTS scene v1. Prismatic geometry and Euler-Bernoulli derivation in docs/WORKSTATION.md."


MATERIALS = {
    "Aluminium": 2698.9,
    "Iron": 7874,
    "Titanium": 4540,
    "Copper": 8960,
    "Silver": 10500,
}
MATERIAL_SOURCE = "elements/1 · Paul Kienzle, periodictable/density.py c84e81fde0d34e2cf2092c95097787813ae06a9f · public domain · nominal pure elements at 20 °C, uncertainty unknown. No alloy or strength data."


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True
    )


class Layer(Record):
    id: Key
    name: Label
    group: Label = "General"
    visible: bool = True
    locked: bool = False
    opacity: float = Field(default=1, ge=0, le=1)
    color: str = Field(pattern="^#[0-9a-fA-F]{6}$")


class Body(Record):
    id: Key
    name: Label
    layer: Key
    kind: Literal["Box", "Beam", "Plate", "Cylinder", "Pipe", "Equipment", "Clearance"]
    x: Coord
    y: Coord
    z: Coord
    yaw: float = Field(ge=-360, le=360)
    width: Size
    height: Size
    depth: Size
    bore: Size | None = None
    reference: Literal["elements/1"] | None = None
    material: Label = "Unknown"
    density: Size | None = None
    simple_span: bool = False
    load: Size | None = None
    modulus_gpa: Size | None = None
    limit_mm: Size | None = None

    @model_validator(mode="after")
    def dimensions(self):
        if self.reference and (
            self.material not in MATERIALS or MATERIALS[self.material] != self.density
        ):
            raise ValueError("Inconsistent material reference")
        if self.kind in ("Cylinder", "Pipe") and self.depth != self.width:
            raise ValueError("Round section requires matching diameters")
        if (self.kind == "Pipe") != (self.bore is not None) or (
            self.bore and self.bore >= self.width
        ):
            raise ValueError("Check pipe bore")
        if self.kind != "Beam" and (
            self.simple_span
            or any(x is not None for x in (self.load, self.modulus_gpa, self.limit_mm))
        ):
            raise ValueError("Beam inputs only")
        return self


class Project(Record):
    version: Literal["1"]
    id: Key
    revision: int = Field(ge=0, le=10**8)
    name: Label
    unit: Literal["m", "mm", "ft", "in"]
    layers: list[Layer] = Field(min_length=1, max_length=40)
    bodies: list[Body] = Field(max_length=100)

    @model_validator(mode="after")
    def references(self):
        ids = {x.id for x in self.layers}
        if (
            len(ids) != len(self.layers)
            or len({b.id for b in self.bodies}) != len(self.bodies)
            or any(b.layer not in ids for b in self.bodies)
        ):
            raise ValueError("Duplicate or dangling ID")
        return self


def properties(b: Body):
    w, h, d = b.width, b.height, b.depth
    a = radians(b.yaw)
    dx, dz = abs(cos(a)) * w + abs(sin(a)) * d, abs(sin(a)) * w + abs(cos(a)) * d
    area = w * d
    perimeter = 2 * (w + d)
    if b.kind in ("Cylinder", "Pipe"):
        bore = b.bore or 0
        area = pi * (w**2 - bore**2) / 4
        perimeter = pi * (w + bore)
        dx = dz = w
    centre = [b.x, b.y, b.z]
    volume = area * h
    data = {
        "centroid_m": centre,
        "envelope_m": [dx, h, dz],
        "section_xz_m2": area,
        "volume_m3": volume,
        "surface_m2": 2 * area + perimeter * h,
        "mass_kg": volume * b.density if b.density and b.kind != "Clearance" else None,
    }
    if b.kind == "Beam":
        inertia = d * h**3 / 12
        data.update(I_m4=inertia, deflection_mm=None, within_limit=None)
        if b.simple_span and b.load and b.modulus_gpa:
            delta = b.load * w**3 / (48 * b.modulus_gpa * 1e9 * inertia) * 1000
            valid = w / h >= 10 and delta <= w * 10
            data.update(
                reaction_each_N=b.load / 2,
                peak_moment_Nm=b.load * w / 4,
                deflection_mm=delta,
                screening_domain=valid,
                within_limit=delta <= b.limit_mm if valid and b.limit_mm else None,
            )
    return data


def analyze(p: Project):
    results = {b.id: properties(b) for b in p.bodies}
    pairs = []
    for i, b in enumerate(p.bodies):
        for c in p.bodies[:i]:
            gap = [
                abs(x - y) - (u + v) / 2
                for x, y, u, v in zip(
                    results[b.id]["centroid_m"],
                    results[c.id]["centroid_m"],
                    results[b.id]["envelope_m"],
                    results[c.id]["envelope_m"],
                )
            ]
            pairs.append(
                {
                    "ids": [b.id, c.id],
                    "distance_m": dist(
                        results[b.id]["centroid_m"], results[c.id]["centroid_m"]
                    ),
                    "envelope_gap_m": dist([max(0, x) for x in gap], [0] * 3),
                    "possible_overlap": max(gap) < -1e-9,
                }
            )
    return {
        "operation": "scene/1",
        "inputs": p.model_dump(),
        "results": results,
        "pairs": pairs,
        "source": SOURCE,
        "material_source": MATERIAL_SOURCE,
        "dependencies": {
            b.id: {
                "mass_kg": ["volume_m3", "density"],
                "volume_m3": ["width", "height", "depth", "bore"],
                "envelope_m": ["yaw", "width", "height", "depth"],
                **(
                    {
                        "deflection_mm": [
                            "simple_span",
                            "load",
                            "width",
                            "modulus_gpa",
                            "I_m4",
                        ],
                        "I_m4": ["height", "depth"],
                    }
                    if b.kind == "Beam"
                    else {}
                ),
            }
            for b in p.bodies
        },
        "assumptions": "Uniform extrusions. Conservative axis-aligned envelopes, overlap tolerance 1 nm. Simply supported rectangular beam, central point load only, constant E, linear elastic, ignores self-weight. Screening L/h ≥ 10 and δ/L ≤ 1%. Reference seats are independent geometry. Verify supports separately. User assumptions only. Regulatory review outstanding.",
    }


# Explicit scalar operations. Positive SI magnitudes only. Never evaluate input code.
OPS = {
    "Force": ("mass kg|acceleration m/s²", "N", "m a", lambda m, a: m * a),
    "Axial stress": ("force N|area m²", "Pa", "F/A", lambda f, a: f / a),
    "Elastic strain": (
        "stress Pa|modulus Pa",
        "1",
        "σ/E (linear elastic)",
        lambda s, e: s / e,
    ),
    "Moment": ("force N|perpendicular arm m", "N m", "F r", lambda f, r: f * r),
    "Capacity margin": (
        "capacity N|demand N",
        "N",
        "capacity − demand",
        lambda c, d: c - d,
    ),
    "Hydrostatic pressure": (
        "density kg/m³|gravity m/s²|depth m",
        "Pa",
        "ρgh (constant density, gauge)",
        lambda r, g, h: r * g * h,
    ),
    "Volume flow": ("mean velocity m/s|area m²", "m³/s", "v A", lambda v, a: v * a),
    "Mass flow": ("density kg/m³|flow m³/s", "kg/s", "ρ Q", lambda r, q: r * q),
    "Pipe friction": (
        "Darcy factor|length m|diameter m|density kg/m³|velocity m/s",
        "Pa",
        "f L ρ v²/(2D), steady full pipe",
        lambda f, l, d, r, v: f * l * r * v * v / (2 * d),
    ),
    "DC current": ("voltage V|resistance Ω", "A", "V/R", lambda v, r: v / r),
    "DC power": ("voltage V|current A", "W", "V I", lambda v, i: v * i),
    "Voltage drop": ("current A|loop resistance Ω", "V", "I R", lambda i, r: i * r),
    "Series": ("R1 Ω|R2 Ω", "Ω", "R1 + R2", lambda a, b: a + b),
    "Parallel": ("R1 Ω|R2 Ω", "Ω", "R1 R2/(R1 + R2)", lambda a, b: a * b / (a + b)),
    "Sensible heat": (
        "mass kg|specific heat J/kg/K|temperature rise K",
        "J",
        "m c ΔT (constant c)",
        lambda m, c, t: m * c * t,
    ),
    "Conduction": (
        "conductivity W/m/K|area m²|difference K|thickness m",
        "W",
        "k A ΔT/L (steady plane wall)",
        lambda k, a, t, l: k * a * t / l,
    ),
    "Expansion": (
        "length m|coefficient 1/K|rise K",
        "m",
        "L α ΔT (free)",
        lambda l, a, t: l * a * t,
    ),
    "Estimate": (
        "quantity|unit price",
        "currency",
        "quantity × rate",
        lambda q, r: q * r,
    ),
}


def reference(name: str):
    for section, operations in {
        "I ch. 5": ["Force"],
        "I ch. 12": ["Axial stress", "Elastic strain", "Moment"],
        "I ch. 14": ["Hydrostatic pressure", "Volume flow", "Mass flow"],
        "II ch. 1": ["Sensible heat", "Conduction", "Expansion"],
        "II ch. 9–10": ["DC current", "DC power", "Voltage drop", "Series", "Parallel"],
    }.items():
        if name in operations:
            return "OpenStax University Physics " + section + " · related reading"
    return (
        "Darcy–Weisbach definition, specified Darcy factor"
        if name == "Pipe friction"
        else "PITTS arithmetic definition"
    )


class Calculation(Record):
    operation: str
    inputs: dict[str, Annotated[float, Field(gt=1e-15, le=1e18)]]

    def solve(self):
        keys, unit, formula, fn = OPS[self.operation]
        names = keys.split("|")
        if set(names) != self.inputs.keys():
            raise ValueError("Check units")
        return dict(
            **self.model_dump(),
            version=1,
            source=reference(self.operation),
            formula=formula,
            value=fn(*(self.inputs[k] for k in names)),
            unit=unit,
        )


class CreateBox(Record):
    operation: Literal["create_box"]
    unit: Literal["m", "mm", "ft", "in"]
    width: Size
    height: Size
    depth: Size

    def apply(self, project: Project, layer: Key, identifier: Key):
        if not any(
            l.id == layer and l.visible and not l.locked for l in project.layers
        ):
            raise ValueError("No editable layer")
        factor = UNITS[self.unit]
        b = Body(
            id=identifier,
            name="Box",
            kind="Box",
            layer=layer,
            x=0,
            y=self.height * factor / 2,
            z=0,
            yaw=0,
            width=self.width * factor,
            height=self.height * factor,
            depth=self.depth * factor,
        )
        return Project.model_validate(
            {**project.model_dump(), "bodies": [*project.bodies, b]}
        )


class Preview(Record):
    project: Project
    layer: Key
    identifier: Key
    change: CreateBox
