// Browser-only draft. Deliberately excludes solver, history, model and file-import APIs.
export function measure(p, catalog) {
  const results = {};
  const positive = (v) => Number.isFinite(v) && v >= 1e-6 && v <= 1e5;
  for (const b of p.bodies) {
    const { width: w, height: h, depth: d, density, bore } = b;
    const round = ["Cylinder", "Pipe"].includes(b.kind);
    if (
      ![w, h, d].every(positive) ||
      ![b.x, b.y, b.z, b.yaw].every(Number.isFinite) ||
      (density != null && !positive(density)) ||
      (b.reference && catalog.materials[b.material] !== density) ||
      (round && w !== d) ||
      (b.kind === "Pipe" && (!positive(bore) || bore >= w))
    )
      throw Error("Invalid geometry or density");
    const volume = round
      ? (Math.PI * (w * w - (bore || 0) ** 2) * h) / 4
      : w * h * d;
    results[b.id] = {
      volume_m3: volume,
      mass_kg: density && b.kind !== "Clearance" ? volume * density : null,
    };
  }
  return {
    inputs: structuredClone(p),
    operation: "browser/1",
    source: "Prism area × height. Uniform density.",
    results,
    pairs: [],
    assumptions:
      "Browser only · volume and mass. Connect to Python to check limits and overlaps.",
  };
}
