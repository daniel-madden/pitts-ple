const status = "Conceptual · professional and regulatory review required";
const clean = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const num = (v) => Number(v.toPrecision(9));
export function schedule(p, r) {
  const rows = [
    [
      "id",
      "kind",
      "volume_m3",
      "mass_kg",
      "name",
      "quantity",
      "width_m",
      "height_m",
      "depth_m",
      "material",
      "density_kg_m3",
      "source",
      "revision",
      "status",
    ],
  ];
  for (const b of p.bodies) {
    if (b.kind === "Clearance") continue;
    const result = r.results[b.id];
    rows.push([
      b.id,
      b.kind,
      result.volume_m3,
      result.mass_kg,
      b.name,
      1,
      b.width,
      b.height,
      b.depth,
      b.material,
      b.density,
      b.reference || "user or unknown",
      p.revision,
      status,
    ]);
  }
  return rows
    .map((row) =>
      row
        .map((x) =>
          typeof x === "string" && /^[\s=+@-]/.test(x) ? "'" + x : x,
        )
        .join(","),
    )
    .join("\r\n");
}
export function markdown(p, r) {
  return [
    "# " + p.name + " · revision " + p.revision,
    status,
    r.operation,
    r.source,
    r.assumptions,
    "Volume = cross section × extrusion length. Mass = volume × uniform density. For confirmed simple spans, I = depth × height³ / 12 and δ = P L³ / (48 E I). Compare δ to the user limit only in the screening domain. Null means unresolved or inapplicable.",
    ...p.bodies.map(
      (b) =>
        "## " +
        b.name +
        "\n\n    " +
        JSON.stringify(b) +
        "\n\n    " +
        JSON.stringify(r.results[b.id]),
    ),
    "## Pair checks in metres",
    ...r.pairs.map((pair) => "    " + JSON.stringify(pair)),
  ].join("\n\n");
}
export function drawing(p, selection) {
  const bodies = p.bodies.filter(
    (b) => !selection.length || selection.includes(b.id),
  );
  if (!bodies.length) throw Error("Select geometry first");
  // One dimensioned sheet per selected body. Scale each view uniformly.
  const sheets = bodies.map((b, index) => {
    const a = (b.yaw * Math.PI) / 180,
      c = Math.cos(a),
      s = Math.sin(a);
    const round = ["Pipe", "Cylinder"].includes(b.kind);
    const w = b.width,
      d = b.depth,
      h = b.height;
    const points = [
      [-1, -1],
      [1, -1],
      [1, 1],
      [-1, 1],
    ].map(([x, z]) => [
      (x * w * c + z * d * s) / 2,
      (-x * w * s + z * d * c) / 2,
    ]);
    const ex = round ? w : Math.abs(w * c) + Math.abs(d * s),
      ez = round ? w : Math.abs(d * c) + Math.abs(w * s);
    const k = Math.min(330 / Math.max(ex, ez), 200 / Math.max(ez, h));
    const scale = 1000 / ((k * 297) / 1122);
    function view(label, x, y, width, height, plan) {
      const W = k * width,
        H = k * height;
      let shape =
        '<rect x="' +
        -W / 2 +
        '" y="' +
        -H / 2 +
        '" width="' +
        W +
        '" height="' +
        H +
        '"/>';
      if (plan)
        shape = round
          ? '<circle r="' +
            W / 2 +
            '"/>' +
            (b.bore
              ? '<circle fill="white" r="' + (k * b.bore) / 2 + '"/>'
              : "")
          : '<polygon points="' +
            points.map(([u, v]) => [k * u, k * v].join(",")).join(" ") +
            '"/>';
      return (
        '<g transform="translate(' +
        x +
        " " +
        y +
        ')"><g stroke="#173844" fill="#d0e6e7">' +
        shape +
        '</g><path stroke="#455c6a" fill="none" d="M' +
        -W / 2 +
        " " +
        -H / 2 +
        " V-125 h" +
        W +
        " V" +
        -H / 2 +
        " M" +
        W / 2 +
        " " +
        -H / 2 +
        " H190 v" +
        H +
        " H" +
        W / 2 +
        '"/><text y="-133" text-anchor="middle">' +
        num(width * 1000) +
        '</text><text transform="translate(207 0) rotate(90)" text-anchor="middle">' +
        num(height * 1000) +
        '</text><text y="130" text-anchor="middle">' +
        label +
        "</text></g>"
      );
    }
    return (
      '<g transform="translate(0 ' +
      index * 794 +
      ')"><rect x="16" y="16" width="1090" height="762" fill="white" stroke="#153644"/><text x="40" y="51">' +
      clean(p.name) +
      " · " +
      clean(b.name) +
      " · " +
      b.kind +
      " · local dimensions in mm</text>" +
      view("PLAN · X/Z", 270, 235, ex, ez, true) +
      view("FRONT · X/Y", 810, 235, ex, h, false) +
      view("SIDE · Z/Y", 270, 570, ez, h, false) +
      '<text x="555" y="440">W × H × D　' +
      [w, h, d].map((v) => num(v * 1000)).join(" × ") +
      '</text><text x="555" y="475">Centre XYZ　' +
      [b.x, b.y, b.z].map((v) => num(v * 1000)).join(", ") +
      '</text><text x="555" y="510">Yaw ' +
      b.yaw +
      "°　" +
      (b.bore ? "Bore Ø " + num(b.bore * 1000) : "") +
      '</text><text x="555" y="545">Envelope dimensions · hidden edges omitted</text><text x="555" y="580">Scale 1 : ' +
      num(scale) +
      ' at 297 mm sheet width</text><text x="555" y="615">PITTS · ' +
      clean(b.id) +
      '</text><text x="555" y="650">D-' +
      (index + 1) +
      " · r" +
      p.revision +
      " · " +
      new Date().toISOString().slice(0, 10) +
      '</text><text x="40" y="751">' +
      status +
      "</text></g>"
    );
  });
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="' +
    ((794 * 297) / 1122) * bodies.length +
    'mm" viewBox="0 0 1122 ' +
    794 * bodies.length +
    '" font-family="sans-serif" font-size="15" fill="#123241">' +
    sheets.join("") +
    "</svg>"
  );
}
