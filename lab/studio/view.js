import * as T from "./three.js";
export function viewport(stage, pick) {
  const renderer = new T.WebGLRenderer({
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  const canvas = renderer.domElement;
  stage.prepend(canvas);
  const scene = new T.Scene(),
    parts = new T.Group(),
    markers = new T.Group(),
    grid = new T.GridHelper(40, 80, 0x637889, 0xced8dc);
  scene.background = new T.Color(0xe9eef0);
  const light = new T.DirectionalLight(0xffffff, 2);
  light.position.set(5, 10, 6);
  scene.add(
    light,
    new T.HemisphereLight(0xffffff, 0xb0cad4, 1.7),
    parts,
    markers,
    grid,
    new T.AxesHelper(1.5),
  );
  let camera,
    controls,
    span = 7,
    down;
  function draw() {
    renderer.render(scene, camera);
  }
  function resize() {
    const w = stage.clientWidth,
      h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h);
    if (camera.isPerspectiveCamera) camera.aspect = w / h;
    else
      Object.assign(camera, {
        left: (-span * w) / h / 2,
        right: (span * w) / h / 2,
        top: span / 2,
        bottom: -span / 2,
      });
    camera.updateProjectionMatrix();
    draw();
  }
  function fit(selection = []) {
    const box = new T.Box3();
    for (const mesh of parts.children)
      if (!selection.length || selection.includes(mesh.name))
        box.expandByObject(mesh);
    const center = box.getCenter(new T.Vector3());
    const direction = camera.position.clone().sub(controls.target).normalize();
    span =
      (box.isEmpty()
        ? 6
        : Math.max(0.001, box.getSize(new T.Vector3()).length() * 1.2)) *
      Math.max(1, stage.clientHeight / stage.clientWidth);
    controls.target.copy(center);
    camera.position.copy(center).addScaledVector(direction, span * 1.6);
    camera.zoom = 1;
    camera.near = span / 10000;
    camera.far = span * 1000;
    controls.update();
    resize();
  }
  function view(name) {
    controls?.dispose();
    camera =
      name === "Perspective"
        ? new T.PerspectiveCamera(45, 1, 0.001, 10000)
        : new T.OrthographicCamera();
    camera.position.set(
      ...({ Top: [0, 1, 0.00001], Front: [0, 0, 1], Side: [1, 0, 0] }[name] || [
        1, 1, 1,
      ]),
    );
    controls = new T.OrbitControls(camera, canvas);
    controls.addEventListener("change", draw);
    fit();
  }
  function geometry(b) {
    const { width: w, height: h, depth: d } = b;
    if (b.kind === "Cylinder")
      return new T.CylinderGeometry(w / 2, w / 2, h, 64);
    if (b.kind === "Pipe") {
      const shape = new T.Shape(),
        hole = new T.Path();
      shape.absarc(0, 0, w / 2, 0, 2 * Math.PI, false);
      hole.absarc(0, 0, b.bore / 2, 0, 2 * Math.PI, true);
      shape.holes.push(hole);
      return new T.ExtrudeGeometry(shape, {
        depth: h,
        curveSegments: 32,
        bevelEnabled: false,
      })
        .translate(0, 0, -h / 2)
        .rotateX(-Math.PI / 2);
    }
    return new T.BoxGeometry(w, h, d);
  }
  function update(p, selection, flags) {
    for (const group of [parts, markers]) {
      for (const child of group.children) {
        child.material.dispose();
        child.geometry.dispose();
      }
      group.clear();
    }
    grid.visible = !flags.grid;
    for (const b of p.bodies) {
      const l = p.layers.find((l) => l.id === b.layer);
      const active = selection.includes(b.id);
      if (!l.visible || (flags.isolate && !active)) continue;
      const opacity = b.kind === "Clearance" ? l.opacity * 0.24 : l.opacity;
      const mesh = new T.Mesh(
        geometry(b),
        new T.MeshStandardMaterial({
          color: l.color,
          side: T.DoubleSide,
          opacity,
          transparent: opacity < 1,
          wireframe: !!flags.wire,
        }),
      );
      mesh.position.set(b.x, b.y, b.z);
      mesh.rotation.y = (b.yaw * Math.PI) / 180;
      mesh.name = b.id;
      parts.add(mesh);
      if (active)
        markers.add(
          new T.Box3Helper(new T.Box3().setFromObject(mesh), 0xe77419),
        );
    }
    const center = new T.Box3().setFromObject(parts).getCenter(new T.Vector3());
    renderer.clippingPlanes = flags.clip
      ? [new T.Plane(new T.Vector3(-1, 0, 0), center.x)]
      : [];
    draw();
  }
  canvas.addEventListener(
    "pointerdown",
    (e) => (down = [e.clientX, e.clientY]),
  );
  canvas.addEventListener("pointerup", (e) => {
    if (
      !down ||
      e.button ||
      Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4
    )
      return;
    const ray = new T.Raycaster();
    ray.setFromCamera(
      new T.Vector2(
        (e.offsetX / canvas.clientWidth) * 2 - 1,
        1 - (e.offsetY / canvas.clientHeight) * 2,
      ),
      camera,
    );
    const hit = ray
      .intersectObjects(parts.children)
      .find((h) =>
        renderer.clippingPlanes.every((p) => p.distanceToPoint(h.point) >= 0),
      );
    if (hit) pick(hit.object.name, e.shiftKey);
  });
  view("Isometric");
  new ResizeObserver(resize).observe(stage);
  return {
    update,
    fit,
    view,
    stl() {
      if (!parts.children.length) throw Error("No visible objects");
      const mm = parts.clone();
      mm.scale.setScalar(1000);
      mm.updateMatrixWorld(true);
      return new T.STLExporter().parse(mm, { binary: true });
    },
  };
}
