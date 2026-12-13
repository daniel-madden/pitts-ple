import { measure } from "./offline.js";
const detached = location.pathname === "/studio/assets/index.html";
const draftKey = detached ? "pitts.detached" : "pitts.draft";
import { drawing, markdown, schedule } from "./deliver.js";
import { viewport } from "./view.js";
const $ = (id) => document.getElementById(id),
  uid = () => crypto.randomUUID(),
  log = (t) => ($("status").textContent = t);
const el = (tag, text = "") =>
  Object.assign(document.createElement(tag), { textContent: text });
const options = (node, values) =>
  node.replaceChildren(
    ...values.map((v) =>
      Array.isArray(v) ? new Option(...v) : new Option(v, v),
    ),
  );
async function api(path, data) {
  if (detached) {
    if (path === "catalog")
      return JSON.parse(localStorage.getItem("pitts.catalog"));
    if (path === "history") return [];
    if (path === "analyze") return measure(data, catalog);
    throw Error("Requires the Python host");
  }
  const r = await fetch(
    "/studio/" + path,
    data
      ? {
          method: "POST",
          headers: { "X-Pitts": "1", "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!r.ok)
    throw Error(
      {
        409: "Newer revision exists · save a copy",
        413: "Project exceeds 64 KiB",
        403: "No approved offline runtime or model",
        502: "Local runtime unavailable or incompatible",
      }[r.status] || "Check names, positive dimensions, bore and units",
    );
  return r.json();
}
function download(name, data) {
  const a = el("a");
  a.download = name;
  a.href = URL.createObjectURL(new Blob([data]));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
const json = (x) => JSON.stringify(x, null, 2);
const catalog =
  (await api("catalog")) ||
  (await fetch("/studio/catalog")
    .then((r) => r.json())
    .then((c) => ({ ...c, extensions: [] })));
if (!detached) {
  localStorage.setItem(
    "pitts.catalog",
    JSON.stringify({ ...catalog, extensions: [] }),
  );
  if ("serviceWorker" in navigator)
    navigator.serviceWorker
      .register("/studio/assets/sw.js")
      .catch(() => ($("draft").hidden = true));
  else $("draft").hidden = true;
} else {
  for (const key of [
    "save",
    "fork",
    "load",
    "history",
    "import",
    "math",
    "model",
  ]) {
    $(key).disabled = true;
    $(key).title = "Requires the Python host";
  }
  $("draft").href = "/";
  $("draft").textContent = "Back to host · transfer via JSON";
  $("output").options[5].disabled = true;
}
const flags = {},
  links = catalog.extensions[0]?.views || {};
for (const name of Object.keys(links))
  $("workspace").add(new Option(name, name));
$("workspace").onchange = () => {
  const link = links[$("workspace").value];
  $("workspace").selectedIndex = 0;
  if (link) location.href = link;
};
let p,
  selection = [],
  report,
  sequence = 0,
  undo = [],
  redo = [],
  dirty = false,
  viewer;
try {
  viewer = viewport($("stage"), pick);
} catch {
  $("stage").prepend(
    el("p", "WebGL 2 unavailable. Use the project tree and numeric inspector."),
  );
}
function layer(name = "Layer") {
  return {
    id: uid(),
    name,
    group: "General",
    visible: true,
    locked: false,
    color: "#287e89",
    opacity: 1,
  };
}
function body(kind, id) {
  return {
    kind,
    id: uid(),
    name: kind,
    layer: id,
    x: 0,
    y: 0.5,
    z: 0,
    yaw: 0,
    width: 1,
    height: 1,
    depth: 1,
    bore: kind === "Pipe" ? 0.75 : null,
    density: null,
    material: "Unknown",
    simple_span: false,
    load: null,
    modulus_gpa: null,
    limit_mm: null,
    ...(kind === "Beam" ? { width: 4, height: 0.2, depth: 0.1, y: 0.1 } : {}),
  };
}
function blank() {
  return {
    version: "1",
    id: uid(),
    revision: 0,
    name: "Untitled",
    unit: "m",
    layers: [layer("Structure")],
    bodies: [],
  };
}
const active = () => p.bodies.find((b) => b.id === selection.at(-1));
const factor = () => catalog.units[p.unit],
  fmt = (x) => Number(x.toPrecision(7));
const locked = (b) => p.layers.find((l) => l.id === b.layer)?.locked;
function pick(id, multi) {
  selection = multi
    ? selection.includes(id)
      ? selection.filter((x) => x !== id)
      : [...selection, id]
    : [id];
  if (report) viewer?.update(p, selection, flags);
  render();
}
function edit(fn) {
  undo.push(structuredClone(p));
  if (undo.length > 60) undo.shift();
  redo = [];
  fn();
  refresh();
}
function travel(from, to) {
  if (!from.length) return;
  to.push(p);
  p = { ...from.pop(), revision: p.revision };
  refresh();
}
function start(data, changed = false) {
  p = data;
  selection = p.bodies.slice(0, 1).map((b) => b.id);
  undo = [];
  redo = [];
  flags.isolate = false;
  $("isolate").setAttribute("aria-pressed", "false");
  refresh(changed, true);
}
function refresh(changed = true, reframe = false) {
  dirty = changed;
  selection = selection.filter((id) => p.bodies.some((b) => b.id === id));
  const n = ++sequence;
  report = null;
  $("stage").classList.add("stale");
  log("Recalculating…");
  render();
  api("analyze", p)
    .then((data) => {
      if (n !== sequence) return;
      report = data;
      $("stage").classList.remove("stale");
      viewer?.update(p, selection, flags);
      if (reframe) viewer?.fit();
      analysis();
      localStorage.setItem(draftKey, JSON.stringify({ p, dirty }));
      if (detached)
        return log(
          "Browser draft · volume and mass only · autosaved on device",
        );
      log(
        (dirty ? "Unsaved" : "Revision " + p.revision) +
          " · " +
          p.bodies.length +
          " bodies · " +
          report.pairs.filter((a) => a.possible_overlap).length +
          " potential overlaps",
      );
    })
    .catch((e) => {
      if (n === sequence) log(e.message);
    });
}
function field(root, label, value, set, type = "text", disabled = false) {
  const row = el("label", label),
    node = el(Array.isArray(type) ? "select" : "input");
  if (Array.isArray(type)) options(node, type);
  else node.type = type;
  if (type === "checkbox") node.checked = value;
  else node.value = value ?? "";
  if (type === "number") node.step = "any";
  node.disabled = disabled;
  node.onchange = () =>
    set(
      type === "checkbox"
        ? node.checked
        : type === "number"
          ? node.value === ""
            ? null
            : node.valueAsNumber
          : node.value,
    );
  row.append(node);
  root.append(row);
  return node;
}
function button(root, text, fn) {
  const b = el("button", text);
  b.onclick = fn;
  root.append(b);
  return b;
}
function render() {
  $("title").value = p.name;
  $("unit").value = p.unit;
  const tree = $("tree"),
    fields = $("fields");
  tree.replaceChildren();
  fields.replaceChildren();
  const groups = new Map();
  for (const [i, l] of p.layers.entries()) {
    if (!groups.has(l.group)) {
      const g = el("details");
      g.open = true;
      g.append(el("summary", l.group));
      tree.append(g);
      groups.set(l.group, g);
    }
    const row = el("article");
    groups.get(l.group).append(row);
    for (const [k, t] of Object.entries({
      name: "text",
      group: "text",
      visible: "checkbox",
      locked: "checkbox",
      color: "color",
      opacity: "number",
    }))
      field(row, k, l[k], (v) => edit(() => (l[k] = v)), t);
    button(row, "↑", () => {
      if (i) edit(() => p.layers.splice(i - 1, 0, ...p.layers.splice(i, 1)));
    });
    button(row, "Remove", () => {
      if (
        l.locked ||
        p.layers.length === 1 ||
        p.bodies.some((b) => b.layer === l.id)
      )
        return log("Unlock and empty layer first · retain one layer");
      if (confirm("Remove layer?")) edit(() => p.layers.splice(i, 1));
    });
    for (const b of p.bodies.filter((b) => b.layer === l.id)) {
      const node = button(row, b.name, (e) => pick(b.id, e.shiftKey));
      node.className = "entity";
      node.style.borderLeftColor = l.color;
      node.setAttribute("aria-pressed", selection.includes(b.id));
    }
  }
  const b = active();
  $("dimensions").textContent = b
    ? [b.width, b.height, b.depth].map((v) => fmt(v / factor())).join(" × ") +
      " " +
      p.unit +
      " · " +
      selection.length +
      " selected"
    : "Y up · " + p.unit;
  if (b) {
    const map = {
      name: "Name",
      layer: "Layer",
      x: "X",
      y: "Y",
      z: "Z",
      yaw: "Yaw °",
      width: "Width",
      height: "Height",
      depth: "Depth",
      material: "Material",
      density: "Density kg/m³",
    };
    const round = ["Cylinder", "Pipe"].includes(b.kind);
    if (round) {
      map.width = "Diameter";
      delete map.depth;
    }
    if (b.kind === "Pipe") map.bore = "Bore";
    if (b.kind === "Beam")
      Object.assign(map, {
        load: "Point load N",
        modulus_gpa: "E GPa",
        limit_mm: "Limit mm",
      });
    fields.append(
      el("p", b.kind + " · " + (locked(b) ? "Locked" : "User assumptions")),
    );
    if (b.kind === "Beam")
      field(
        fields,
        "Simple supports at ends · centre point load only",
        b.simple_span,
        (v) => edit(() => (b.simple_span = v)),
        "checkbox",
        locked(b),
      );
    field(
      fields,
      "Reference · 20 °C",
      b.reference ? b.material : "",
      (v) =>
        edit(() => {
          b.reference = v ? "elements/1" : null;
          b.material = v || "Unknown";
          b.density = catalog.materials[v] ?? null;
          b.modulus_gpa = null;
        }),
      [["Custom", ""], ...Object.keys(catalog.materials)],
      locked(b),
    );
    if (b.reference) fields.append(el("p", catalog.material_source));
    for (const [k, label] of Object.entries(map)) {
      const length = [
        "x",
        "y",
        "z",
        "width",
        "height",
        "depth",
        "bore",
      ].includes(k);
      const type =
        k === "layer"
          ? p.layers
              .filter((l) => !l.locked || l.id === b.layer)
              .map((l) => [l.name, l.id])
          : ["name", "material"].includes(k)
            ? "text"
            : "number";
      field(
        fields,
        label + (length ? " " + p.unit : ""),
        length ? fmt(b[k] / factor()) : b[k],
        (v) =>
          edit(() => {
            if (length && v !== null) v *= factor();
            if (["x", "y", "z"].includes(k) && flags.snap)
              v = Math.round(v * 10) / 10;
            if (length && v === null) v = 0;
            if (k === "material") {
              b.reference = null;
              b.density = null;
              b.modulus_gpa = null;
            }
            if (k === "density") b.reference = null;
            b[k] = v;
            if (round && k === "width") b.depth = v;
          }),
        type,
        locked(b),
      );
    }
  } else fields.textContent = "Add or select a body";
  analysis();
}
function analysis() {
  const b = active(),
    r = report?.results[b?.id];
  $("note").textContent = report
    ? report.assumptions + " " + report.source
    : "";
  $("deps").textContent = Object.entries(report?.dependencies?.[b?.id] || {})
    .map(([k, v]) => k + " ← " + v.join(", "))
    .join(" · ");
  $("check").textContent = !report
    ? "Stale"
    : r?.within_limit == null
      ? "No limit verified"
      : r.within_limit
        ? "Deflection within limit"
        : "Deflection exceeds limit";
  $("check").classList.toggle("fail", r?.within_limit === false);
  $("analysis").textContent = !report
    ? "Stale · awaiting valid inputs"
    : !r
      ? "Select a body"
      : Object.entries(r)
          .map(
            ([k, v]) =>
              k.replaceAll("_", " ") +
              " · " +
              (v === null ? "unknown" : typeof v === "number" ? fmt(v) : v),
          )
          .join("\n");
  if (r && !detached && selection.length === 2) {
    const pair = report.pairs.find((a) =>
      a.ids.every((id) => selection.includes(id)),
    );
    $("analysis").textContent +=
      "\nCentre distance " +
      fmt(pair.distance_m) +
      " m\nEnvelope gap " +
      fmt(pair.envelope_gap_m) +
      " m";
  }
}
options($("unit"), Object.keys(catalog.units));
$("unit").onchange = () => edit(() => (p.unit = $("unit").value));
$("title").onchange = () => edit(() => (p.name = $("title").value));
$("newLayer").onclick = () => edit(() => p.layers.push(layer()));
$("add").onclick = () => {
  const l = p.layers.find((l) => l.visible && !l.locked);
  if (!l) return log("Show and unlock a layer");
  edit(() => {
    const b = body($("kind").value, l.id);
    p.bodies.push(b);
    selection = [b.id];
  });
};
$("delete").onclick = () =>
  edit(() => {
    p.bodies = p.bodies.filter((b) => !selection.includes(b.id) || locked(b));
  });
$("undo").onclick = () => travel(undo, redo);
$("redo").onclick = () => travel(redo, undo);
$("view").onchange = () => viewer?.view($("view").value);
$("fit").onclick = () => viewer?.fit();
$("focus").onclick = () => viewer?.fit(selection);
for (const k of ["snap", "wire", "clip", "isolate", "grid"])
  $(k).onclick = () => {
    flags[k] = !flags[k];
    $(k).setAttribute("aria-pressed", flags[k]);
    if (report) viewer?.update(p, selection, flags);
  };
const narrow = matchMedia("(max-width:800px)").matches;
for (const [k, id] of [
  ["layersToggle", "left"],
  ["inspectToggle", "right"],
]) {
  $(id).hidden = narrow;
  $(k).onclick = () => {
    $(id).hidden = !$(id).hidden;
    if (narrow) $(id === "right" ? "left" : "right").hidden = true;
  };
}
async function historyList() {
  const rows = await api("history");
  options(
    $("history"),
    rows.map(([id, r, name]) => [name + " · r" + r, id + "/" + r]),
  );
}
$("examples").disabled = detached;
$("examples").onchange = async () => {
  const name = $("examples").value;
  $("examples").selectedIndex = 0;
  if (!name || !discard()) return;
  try {
    const source = await fetch(
      "/studio/assets/examples/" + encodeURIComponent(name) + ".json",
    );
    const data = await api("analyze", await source.json());
    start({ ...data.inputs, id: uid(), revision: 0 }, true);
  } catch {
    log("Example unavailable");
  }
};
const discard = () => !dirty || confirm("Discard unsaved changes?");
$("fresh").onclick = () => {
  if (discard()) start(blank());
};
$("load").onclick = async () => {
  if ($("history").value && discard())
    start(await api("open/" + $("history").value));
};
for (const key of ["save", "fork"])
  $(key).onclick = async () => {
    if (!report) return log("Resolve stale inputs first");
    const n = sequence;
    try {
      const saved = await api(
        "save",
        key === "save" ? p : { ...p, id: uid(), revision: 0 },
      );
      if (n === sequence) {
        if (key === "fork") start(saved);
        else {
          p = saved;
          refresh(false);
        }
      }
      await historyList();
    } catch (e) {
      log(e.message);
    }
  };
$("import").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f || !discard()) return;
  try {
    if (f.size > 65536) throw Error();
    const data = JSON.parse(await f.text());
    const { inputs } = await api("analyze", data);
    start({ ...inputs, id: uid(), revision: 0 }, true);
  } catch {
    log("Invalid project · limit 64 KiB");
  }
};
$("export").onclick = () => {
  if (!report) return log("Resolve stale inputs first");
  try {
    switch ($("output").selectedIndex) {
      case 0:
        return download("project.json", JSON.stringify(p));
      case 1:
        return download("analysis.json", json(report));
      case 2:
        return download("quantities.csv", schedule(p, report));
      case 4:
        return download(
          "concept-r" + p.revision + ".svg",
          drawing(p, selection),
        );
      case 5:
        return download("calculation.md", markdown(p, report));
      case 6:
        if (!viewer) throw Error("WebGL required");
        document
          .querySelector("canvas")
          .toBlob((data) => download("concept-r" + p.revision + ".png", data));
        return;
      case 3:
        if (viewer) return download("visible-mm.stl", viewer.stl());
        throw Error("WebGL required");
    }
  } catch (e) {
    log(e.message);
  }
};
$("math").onclick = () => $("tools").showModal();
options($("op"), Object.keys(catalog.operations));
$("source").textContent = catalog.source;
let inputs = {};
$("op").onchange = () => {
  const entry = catalog.operations[$("op").value];
  $("solve").disabled = !entry;
  if (!entry) {
    $("formula").textContent = "No matching relationships";
    $("inputs").replaceChildren();
    $("answer").textContent = "";
    $("source").textContent = "";
    return;
  }
  const [names, unit, formula, source] = entry;
  $("source").textContent = source + " · v1";
  $("formula").textContent = formula + " → " + unit + " · positive inputs";
  $("answer").textContent = "";
  $("inputs").replaceChildren();
  inputs = {};
  for (const n of names.split("|"))
    field(
      $("inputs"),
      n,
      "",
      (v) => {
        inputs[n] = v;
        $("answer").textContent = "";
      },
      "number",
    );
};
$("search").oninput = () => {
  options(
    $("op"),
    Object.keys(catalog.operations).filter((k) =>
      [k, ...catalog.operations[k]]
        .join(" ")
        .toLowerCase()
        .includes($("search").value.toLowerCase()),
    ),
  );
  $("op").onchange();
};
$("op").onchange();
$("solve").onclick = async () => {
  const data = { operation: $("op").value, inputs };
  const key = json(data);
  try {
    const r = await api("calculate", data);
    if (key === json({ operation: $("op").value, inputs }))
      $("answer").textContent = fmt(r.value) + " " + r.unit;
  } catch (e) {
    $("answer").textContent = e.message;
  }
};
$("model").onclick = () => $("models").showModal();
function settings() {
  return {
    protocol: $("protocol").value,
    port: +$("port").value,
    model: $("ids").value,
    tokens: +$("tokens").value,
  };
}
$("config").onclick = () => download("model.json", json(settings()));
let attempt = 0,
  candidate;
function cancelProposal() {
  candidate = null;
  attempt++;
  $("approve").disabled = true;
  $("finding").textContent = "";
}
$("proposal").oninput =
  $("objective").oninput =
  $("models").onclose =
    cancelProposal;
$("suggest").onclick = async () => {
  cancelProposal();
  const n = attempt;
  $("proposal").value = "";
  try {
    const r = await api("models", {
      ...settings(),
      mode: "propose",
      objective: $("objective").value,
    });
    if (n === attempt) $("proposal").value = json(r.change);
  } catch (e) {
    if (n === attempt) $("finding").textContent = e.message;
  }
};
$("previewBox").onclick = async () => {
  cancelProposal();
  const n = attempt,
    revision = sequence;
  try {
    const layer = p.layers.find((l) => l.visible && !l.locked);
    if (!layer || !report)
      throw Error("Show and unlock a layer and resolve stale inputs");
    const id = uid();
    const r = await api("preview", {
      change: JSON.parse($("proposal").value),
      project: p,
      identifier: id,
      layer: layer.id,
    });
    if (n !== attempt || revision !== sequence) return;
    const b = r.inputs.bodies.at(-1);
    candidate = { revision, b };
    $("finding").textContent =
      layer.name +
      " · " +
      [b.width, b.height, b.depth].join(" × ") +
      " m at " +
      [0, b.y, 0].join(", ") +
      " m · " +
      fmt(r.results[id].volume_m3) +
      " m³ · " +
      r.pairs.filter((a) => a.ids.includes(id) && a.possible_overlap).length +
      " possible overlaps";
    $("approve").disabled = false;
  } catch (e) {
    $("finding").textContent = e.message;
  }
};
$("approve").onclick = () => {
  if (!candidate || candidate.revision !== sequence) return cancelProposal();
  const b = candidate.b;
  edit(() => {
    p.bodies.push(b);
    selection = [b.id];
  });
  $("models").close();
};

function disconnect() {
  cancelProposal();
  attempt++;
  $("ids").replaceChildren();
  $("message").textContent = "Disconnected";
}
$("disconnect").onclick =
  $("protocol").onchange =
  $("port").onchange =
    disconnect;
for (const id of ["discover", "probe"])
  $(id).onclick = async () => {
    const n = ++attempt;
    $("message").textContent = "Checking…";
    try {
      const r = await api("models", {
        ...settings(),
        mode: id === "discover" ? "list" : $("mode").value,
      });
      if (n !== attempt) return;
      if (r.models) options($("ids"), r.models);
      $("message").textContent = r.models
        ? r.models.length + " approved models"
        : r.matched
          ? "Matched test response"
          : "Unexpected response";
    } catch (e) {
      if (n === attempt) $("message").textContent = e.message;
    }
  };
await historyList();
try {
  const draft = JSON.parse(
    localStorage.getItem(draftKey) || localStorage.getItem("pitts.draft"),
  );
  start((await api("analyze", draft.p)).inputs, draft.dirty);
} catch {
  const sample = blank();
  sample.name = "Beam study";
  sample.bodies.push({
    ...body("Beam", sample.layers[0].id),
    y: 1.3,
    simple_span: true,
    load: 1000,
    modulus_gpa: 200,
    limit_mm: 1,
  });
  const supports = { ...layer("Seats"), group: "Reference", color: "#596f86" };
  sample.layers.push(supports);
  for (const x of [-2, 2]) {
    sample.bodies.push(
      {
        ...body("Box", supports.id),
        x,
        y: 0.65,
        name: x < 0 ? "Left seat" : "Right seat",
        width: 0.22,
        depth: 0.42,
        height: 1.1,
      },
      {
        ...body("Plate", supports.id),
        x,
        y: 0.05,
        name: "Base plate",
        width: 0.55,
        depth: 0.75,
        height: 0.1,
      },
    );
  }
  start(sample, true);
}
