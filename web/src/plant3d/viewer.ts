import {
  Box3, BufferAttribute, BufferGeometry, Color, ConeGeometry, DirectionalLight, DoubleSide, Group, HemisphereLight, InstancedMesh, LineBasicMaterial, LineSegments, Matrix4, Mesh, MeshLambertMaterial,
  PerspectiveCamera, Plane, PlaneGeometry, Quaternion, Raycaster, Scene, ShadowMaterial, Sphere, Spherical, Vector2, Vector3, WebGLRenderer,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { halves } from "./arrange";
import { Pace } from "./pace";
import { merge, paint, UP, type Palette } from "./build";
import type { Placed, Solid } from "./model";
import type { Colouring } from "./colours";
import { marks, MOST, SPEED } from "./flow";
import { insideOf, type View } from "./inside";
import { copies, single } from "./shapes";
import { repeated } from "./vessels";
import { pipeSolids, type Pipe } from "./pipes";

/** Steps of the grid on the ground, in metres. */
const GRID = [1, 2, 5, 10, 20, 50];
/** A person of 1.75 m, for the scale. */
export const PERSON = 1.75;
const FIGURE: Solid[] = [
  { kind: "cylinder", at: [0, 0.42, 0], size: [0.1, 0.16, 0.84], tone: "body" },
  { kind: "cylinder", at: [0, 1.14, 0], size: [0.17, 0.21, 0.6], tone: "body" },
  { kind: "dome", at: [0, 1.6, 0], size: [0.13, 0.15], tone: "body" },
  { kind: "dome", at: [0, 1.6, 0], size: [0.13, 0.13], flip: true, tone: "body" },
];

/** The step in which equipment moves, in metres. */
export const STEP = 0.5;

export type Pick = { kind: "unit" | "stream"; id: string } | null;
export type Way = "left" | "right" | "up" | "down" | "near" | "far";
/** Height of the eyes when walking, and steps in metres per second. */
const EYES = 1.65, PACE = 5;
const KEYS: Record<string, Way> = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down", "+": "near", "=": "near", "-": "far", a: "left", d: "right", w: "up", s: "down" };

const PIPE_SIDES = [10, 8, 6], SHARPNESS = [2, 1.25, 1];

interface Entry { placed: Placed; mesh: Mesh; tones: Uint8Array; /** The shell on its own, while one looks inside. */ shell?: { mesh: Mesh; tones: Uint8Array } }
const parts = (x: Entry) => (x.shell ? [x.mesh, x.shell.mesh] : [x.mesh]);

/** The one place that talks to three.js while the view is open. It draws only when something changed. */
export class Viewer {
  private renderer: WebGLRenderer;
  private scene = new Scene();
  private camera = new PerspectiveCamera(36, 1, 0.1, 2000);
  private controls: OrbitControls;
  private sky = new HemisphereLight(0xffffff, 0x8a8378, 2.1);
  private sun = new DirectionalLight(0xffffff, 1.9);
  private plant = new Group();
  private stage = new Group();
  private entries: Entry[] = [];
  /** All pipes are one geometry, so that a large plant stays one draw call; `spans` says which corners and triangles belong to which. */
  private lineup: { mesh: Mesh; tones: Uint8Array; spans: { pipe: Pipe; corners: number; triangles: number }[] } | null = null;
  /** Pipes that something flows through; without results all of them. */
  flowing: Pipe[] = [];
  private shown: { placed: Placed[]; pipes: Pipe[] } = { placed: [], pipes: [] };
  /** 0 full, 1 without shadows and with fewer points, 2 also without outlines and with coarser rounding. */
  detail = 0;
  onDetail: ((detail: number) => void) | null = null;
  private pace = new Pace();
  private colours: Colouring | null = null;
  private flow: { mesh: InstancedMesh; moving: boolean; from: number } | null = null;
  private visible = true;
  private seen = new IntersectionObserver((entries) => { this.visible = entries[entries.length - 1].isIntersecting; if (this.visible) this.draw(); });
  private faces = new MeshLambertMaterial({ vertexColors: true });
  private glass = new MeshLambertMaterial({ vertexColors: true, transparent: true, opacity: 0.24, depthWrite: false, side: DoubleSide });
  private opened = new MeshLambertMaterial({ vertexColors: true, side: DoubleSide });
  /** How the shells are drawn (T1549). */
  view: View = "closed";
  private lines = new LineBasicMaterial({ transparent: true, opacity: 0.55 });
  private waiting = 0;
  private closed = false;
  private resize: ResizeObserver;
  private box = new Box3();
  private ray = new Raycaster();
  /** Distance of the lines on the ground. */
  grid = 1;
  /** With it, a pointer that goes down on an item moves its unit; called once, when it is let go. */
  onMove: ((unit: string, by: [number, number]) => void) | null = null;
  /** A click or tap on equipment, on a pipe or beside them. */
  onPick: ((pick: Pick) => void) | null = null;
  private picked: Pick = null;
  private labels = document.createElement("div");
  private walking = false;
  private look = { yaw: 0, pitch: 0 };
  private held = new Set<Way>();
  private last = 0;

  /** Throws when the browser offers no WebGL. */
  constructor(private host: HTMLElement, private palette: Palette) {
    this.renderer = new WebGLRenderer({ antialias: true, powerPreference: "low-power" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.autoUpdate = false;
    const canvas = this.renderer.domElement;
    canvas.style.cssText = "display:block;width:100%;height:100%;touch-action:none";
    host.append(canvas);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.normalBias = 0.05;
    this.scene.add(this.sky, this.sun, this.sun.target, this.stage, this.plant);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.maxPolarAngle = Math.PI / 2 - 0.02;
    this.controls.addEventListener("change", this.draw);
    this.resize = new ResizeObserver(() => this.fitWindow());
    this.resize.observe(host);
    this.seen.observe(host);
    canvas.addEventListener("pointerdown", this.grab, { capture: true });
    canvas.addEventListener("pointerdown", this.down);
    canvas.addEventListener("plant-measure", this.measure);
    this.labels.style.cssText = "position:absolute;inset:0;overflow:hidden;pointer-events:none";
    this.labels.setAttribute("aria-hidden", "true");
    host.append(this.labels);
    this.setPalette(palette);
    this.fitWindow();
  }

  /** A click selects; a drag turns the plant, or the head of who walks. */
  private down = (e: PointerEvent) => {
    let [x, y] = [e.clientX, e.clientY], far = 0;
    const move = (m: PointerEvent) => {
      const [dx, dy] = [m.clientX - x, m.clientY - y];
      far += Math.abs(dx) + Math.abs(dy);
      [x, y] = [m.clientX, m.clientY];
      if (!this.walking) return;
      this.look.yaw += dx * 0.004;
      this.look.pitch = Math.max(-1.2, Math.min(1.4, this.look.pitch + dy * 0.004));
      this.head();
    };
    const up = (u: PointerEvent) => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      if (u.type === "pointerup" && far < 6 && e.button === 0) this.onPick?.(this.under(u));
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };

  private under(e: PointerEvent): Pick {
    this.aim(e);
    const hit = this.ray.intersectObjects([...this.entries.flatMap(parts), ...(this.lineup ? [this.lineup.mesh] : [])], false)[0];
    const entry = this.entries.find((x) => hit && parts(x).includes(hit.object as Mesh)), pipe = hit && hit.object === this.lineup?.mesh ? this.lineup.spans.find((s) => hit.faceIndex! < s.triangles)?.pipe : undefined;
    return entry ? { kind: "unit", id: entry.placed.item.unit } : pipe ? (pipe.stream ? { kind: "stream", id: pipe.stream } : { kind: "unit", id: pipe.id.split("/")[0] }) : null;
  }

  select(pick: Pick) {
    this.picked = pick;
    this.colour();
    this.draw();
  }

  /** Paints everything: what is selected in the accent colour. */
  private colour() {
    const { palette, picked, colours } = this, accent = colours ? palette.frame : palette.accent, chosen = (kind: string, id?: string) => picked?.kind === kind && picked.id === id;
    this.entries.forEach((e) => {
      const body = chosen("unit", e.placed.item.unit) ? accent : e.placed.item.role ? undefined : colours?.units[e.placed.item.unit];
      paint(e.mesh.geometry, e.tones, palette, body);
      if (e.shell) paint(e.shell.mesh.geometry, e.shell.tones, palette, body);
    });
    if (!this.lineup) return;
    const { mesh, tones, spans } = this.lineup;
    spans.forEach(({ pipe, corners }, k) => paint(mesh.geometry, tones, palette, chosen("stream", pipe.stream) ? accent : (pipe.stream && colours?.streams[pipe.stream]) || palette.pipe, k ? spans[k - 1].corners : 0, corners));
  }

  /** Colours by a result; null goes back to the greys. */
  setColours(colours: Colouring | null) {
    this.colours = colours;
    this.colour();
    this.paintFlow();
    this.draw();
  }

  /** Marks that point along the pipes. Without `moving` they stand still, for people who asked their system for less movement. */
  setFlow(on: boolean, moving: boolean) {
    if (this.flow) {
      this.scene.remove(this.flow.mesh);
      this.flow.mesh.geometry.dispose();
      (this.flow.mesh.material as MeshLambertMaterial).dispose();
      this.flow.mesh.dispose();
      this.flow = null;
    }
    if (on) {
      const mesh = new InstancedMesh(new ConeGeometry(1, 2.6, 10), new MeshLambertMaterial(), MOST);
      mesh.frustumCulled = false;
      this.scene.add(mesh);
      this.flow = { mesh, moving, from: performance.now() };
      this.paintFlow();
    }
    this.draw();
  }

  private paintFlow() {
    if (this.flow) (this.flow.mesh.material as MeshLambertMaterial).color.set(this.colours ? this.palette.frame : this.palette.accent);
  }

  private flowTo(now: number) {
    if (!this.flow) return;
    const { mesh, moving, from } = this.flow, place = new Matrix4(), turn = new Quaternion(), wide = new Vector3(), at = new Vector3(), along = new Vector3();
    const list = marks(this.flowing, moving ? (Math.max(0, now - from) / 1000) * SPEED : 0);
    list.forEach((m, k) => {
      const r = Math.max(0.09, m.radius * 1.9);
      mesh.setMatrixAt(k, place.compose(at.set(...m.at), turn.setFromUnitVectors(UP, along.set(...m.along)), wide.set(r, r, r)));
    });
    mesh.count = list.length;
    mesh.instanceMatrix.needsUpdate = true;
    if (moving && this.visible) this.draw();
  }

  /** Names over the units; where two would cover each other, the nearer one stays. */
  setLabels(on: boolean) {
    this.labels.replaceChildren();
    if (on) for (const e of this.entries) if (!e.placed.item.role) {
      const tag = document.createElement("span");
      tag.textContent = e.placed.item.unit;
      tag.dataset.unit = e.placed.item.unit;
      tag.className = "plant-label";
      this.labels.append(tag);
    }
    this.draw();
  }

  private placeLabels() {
    if (!this.labels.childElementCount) return;
    const w = this.host.clientWidth, h = this.host.clientHeight, taken: [number, number, number, number][] = [], v = new Vector3();
    const tags = [...this.labels.children].map((tag, k) => {
      const { at, shape } = this.mains[k].placed;
      v.set(at[0], shape.height + 0.4, at[1]);
      const distance = v.distanceTo(this.camera.position);
      v.project(this.camera);
      return { tag: tag as HTMLElement, distance, x: ((v.x + 1) / 2) * w, y: ((1 - v.y) / 2) * h, shown: v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05 };
    }).sort((a, b) => a.distance - b.distance);
    for (const { tag, x, y, shown } of tags) {
      const half = (tag.textContent!.length * 7 + 12) / 2, box: [number, number, number, number] = [x - half, x + half, y - 20, y], chosen = this.picked?.kind === "unit" && this.picked.id === tag.dataset.unit;
      const free = shown && (chosen || !taken.some((b) => box[0] < b[1] && box[1] > b[0] && box[2] < b[3] && box[3] > b[2]));
      tag.style.display = free ? "" : "none";
      tag.toggleAttribute("data-chosen", chosen);
      if (!free) continue;
      taken.push(box);
      tag.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -100%)`;
    }
  }

  private get mains() { return this.entries.filter((e) => !e.placed.item.role); }

  /** Down on the ground, at the edge of the plant, looking at its middle; or back above it. */
  walk(on: boolean) {
    this.walking = on;
    this.controls.enabled = !on;
    this.held.clear();
    if (!on) return this.frame();
    const middle = this.box.getCenter(new Vector3());
    this.camera.position.set(this.box.min.x - 1, EYES, this.box.max.z + 3);
    this.look = { yaw: Math.atan2(this.camera.position.x - middle.x, this.camera.position.z - middle.z), pitch: 0.12 };
    this.head();
  }

  private head() {
    this.camera.rotation.set(this.look.pitch, this.look.yaw, 0, "YXZ");
    this.draw();
  }

  /** Holds a direction, by key or by a button on the screen, until it is let go. */
  hold(way: Way, on: boolean) {
    if (!on) { this.held.delete(way); return; }
    if (this.held.has(way)) return;
    this.held.add(way);
    this.last = 0;
    this.draw();
  }

  /** Answers whether the key means something here. */
  key(key: string, on: boolean): boolean {
    const way = KEYS[key.length === 1 ? key.toLowerCase() : key];
    if (way) this.hold(way, on);
    else if (key === "Home" && on && !this.walking) this.frame();
    else return key === "Home";
    return true;
  }

  private step(now: number) {
    if (!this.held.size) return;
    const time = this.last ? Math.min(0.1, (now - this.last) / 1000) : 1 / 60, has = (w: Way) => (this.held.has(w) ? 1 : 0);
    this.last = now;
    const side = has("right") - has("left"), ahead = has("up") - has("down"), zoom = has("near") - has("far");
    if (this.walking) {
      const go = (ahead || zoom) * PACE * time;
      this.look.yaw -= side * 1.4 * time;
      const to = this.camera.position.clone().add(new Vector3(-Math.sin(this.look.yaw) * go, 0, -Math.cos(this.look.yaw) * go));
      const wall = this.entries.some(({ placed }) => { const [x, z] = halves(placed); return Math.abs(to.x - placed.at[0]) < x + 0.3 && Math.abs(to.z - placed.at[1]) < z + 0.3 && placed.shape.height > 1; });
      if (!wall) this.camera.position.copy(to);
      this.head();
    } else {
      const way = new Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target));
      way.theta += side * 1.3 * time;
      way.phi = Math.max(0.05, Math.min(this.controls.maxPolarAngle, way.phi - ahead * 1.1 * time));
      way.radius = Math.max(1, Math.min(this.controls.maxDistance, way.radius * (1 - zoom * 1.2 * time)));
      this.camera.position.setFromSpherical(way).add(this.controls.target);
      this.controls.update();
      this.draw();
    }
  }

  private aim(e: PointerEvent) {
    const r = this.canvas.getBoundingClientRect();
    this.ray.setFromCamera(new Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), this.camera);
  }

  /** The unit under the pointer. */
  unitAt(e: PointerEvent): string | null {
    this.aim(e);
    const hit = this.ray.intersectObjects(this.entries.flatMap(parts), false)[0];
    return this.entries.find((x) => hit && parts(x).includes(hit.object as Mesh))?.placed.item.unit ?? null;
  }

  private grab = (e: PointerEvent) => {
    if (!this.onMove || e.button !== 0) return;
    const unit = this.unitAt(e);
    if (!unit) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    const own = this.entries.filter((x) => x.placed.item.unit === unit), ground = new Plane(UP, 0), from = new Vector3(), to = new Vector3();
    // The point on a plane at the height that was grasped stays under the pointer.
    ground.constant = -(this.ray.intersectObjects(own.flatMap(parts), false)[0]?.point.y ?? 0);
    this.ray.ray.intersectPlane(ground, from);
    let by: [number, number] = [0, 0];
    const move = (m: PointerEvent) => {
      this.aim(m);
      if (!this.ray.ray.intersectPlane(ground, to)) return;
      by = [Math.round((to.x - from.x) / STEP) * STEP, Math.round((to.z - from.z) / STEP) * STEP];
      own.forEach((x) => x.mesh.position.set(x.placed.at[0] + by[0], 0, x.placed.at[1] + by[1]));
      this.renderer.shadowMap.needsUpdate = true;
      this.draw();
    };
    const drop = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", drop);
      window.removeEventListener("pointercancel", drop);
      if (by[0] || by[1]) this.onMove?.(unit, by);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", drop);
    window.addEventListener("pointercancel", drop);
  };

  get canvas() { return this.renderer.domElement; }
  /** What three.js holds at the moment, for the tests of the memory. */
  get memory() { return { ...this.renderer.info.memory, calls: this.renderer.info.render.calls, triangles: this.renderer.info.render.triangles }; }

  draw = () => {
    if (this.waiting || this.closed) return;
    this.pace.ask(performance.now());
    this.waiting = requestAnimationFrame(this.drawNow);
  };

  drawNow = (now = performance.now()) => {
    cancelAnimationFrame(this.waiting);
    this.waiting = 0;
    if (document.hidden) this.pace.forget();
    else if (this.pace.drawn(performance.now()) && this.detail < 2) this.setDetail(this.detail + 1);
    this.step(now);
    this.flowTo(now);
    this.renderer.render(this.scene, this.camera);
    this.placeLabels();
  };

  setView(view: View) {
    if (view === this.view) return;
    this.view = view;
    this.show(this.shown.placed, this.shown.pipes, false);
  }

  setDetail(detail: number) {
    const rebuilt = detail === 2 || this.detail === 2;
    this.detail = detail;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, SHARPNESS[detail]));
    this.sun.castShadow = detail === 0;
    if (rebuilt) this.show(this.shown.placed, this.shown.pipes, false);
    this.fitWindow();
    this.onDetail?.(detail);
  }

  /**
   * One turn around the plant at one detail, for `web/scripts/plant-speed.mjs`: the same pictures from the same places at every detail,
   * each finished before the next begins. Answers milliseconds per picture.
   */
  private measure = (e: Event) => {
    const ask = (e as CustomEvent<{ detail: number; pictures: number; answer?: object }>).detail, gl = this.renderer.getContext(), pixel = new Uint8Array(4), times: number[] = [];
    cancelAnimationFrame(this.waiting);
    this.setDetail(ask.detail);
    this.frame();
    const from = new Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target)), theta = from.theta;
    // The first turn of two pictures prepares shaders and shadows and is not counted.
    for (let k = -2; k < ask.pictures; k++) {
      from.theta = theta + (2 * Math.PI * k) / ask.pictures;
      this.camera.position.setFromSpherical(from).add(this.controls.target);
      this.camera.lookAt(this.controls.target);
      const start = performance.now();
      this.renderer.render(this.scene, this.camera);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel); // waits until the picture is there
      if (k >= 0) times.push(performance.now() - start);
    }
    ask.answer = { times, ...this.memory, width: this.canvas.width, height: this.canvas.height };
    this.pace.forget();
  };

  private fitWindow() {
    const { clientWidth: w, clientHeight: h } = this.host;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  setPalette(palette: Palette) {
    this.palette = palette;
    this.scene.background = new Color(palette.background);
    this.lines.color.set(palette.line);
    this.colour();
    this.paintFlow();
    if (this.entries.length) this.setStage();
    this.draw();
  }

  /** Replaces everything that is drawn. The camera stays unless `frame` asks for a new view. */
  show(placed: Placed[], pipes: Pipe[], frame: boolean) {
    this.shown = { placed, pipes };
    this.clear(this.plant);
    const sides = this.detail === 2 ? 10 : placed.length > 150 ? 16 : placed.length > 60 ? 22 : 32;
    const tubed = placed.filter((p) => p.item.dimensions.tubes).length, most = Math.max(20, Math.min(600, Math.floor([12000, 6000, 2000][this.detail] / Math.max(1, tubed))));
    this.entries = placed.map((p): Entry => {
      const inside = this.view === "closed" ? null : insideOf(p.item, most), { solids } = p.shape, isShell = (s: Solid) => s.tone === "body" && s.kind !== "box";
      const inner = inside ? repeated({ solids: inside.solids, footprint: single(p.item), height: 0 }, copies(p.item)).solids : [];
      const { faces, edges, tones } = merge(inside ? [...solids.filter((s) => !isShell(s)), ...inner] : solids, sides);
      const mesh = new Mesh(faces, this.faces), lines = new LineSegments(edges, this.lines);
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.name = p.item.id;
      lines.visible = this.detail < 2;
      mesh.add(lines);
      mesh.position.set(p.at[0], 0, p.at[1]);
      mesh.rotation.y = p.turn;
      this.plant.add(mesh);
      if (!inside) return { placed: p, mesh, tones };
      const cut = this.view === "cut", own = merge(solids.filter(isShell), sides, cut), shell = new Mesh(own.faces, cut ? this.opened : this.glass);
      own.edges.dispose();
      shell.castShadow = cut;
      shell.renderOrder = 1;
      mesh.add(shell);
      return { placed: p, mesh, tones, shell: { mesh: shell, tones: own.tones } };
    });
    this.lineup = null;
    if (pipes.length) {
      const solids = pipes.map(pipeSolids), { faces, edges, tones, ends } = merge(solids.flat(), PIPE_SIDES[this.detail]);
      edges.dispose();
      let last = -1;
      const spans = pipes.map((pipe, k) => ({ pipe, ...ends[(last += solids[k].length)] }));
      const mesh = new Mesh(faces, this.faces);
      mesh.castShadow = mesh.receiveShadow = true;
      this.plant.add(mesh);
      this.lineup = { mesh, tones, spans };
    }
    this.colour();
    this.box.setFromObject(this.plant);
    if (this.box.isEmpty()) this.box.set(new Vector3(-2, 0, -2), new Vector3(2, 2, 2));
    this.setStage();
    if (frame) this.frame();
    this.draw();
  }

  /** Ground with its grid, the figure for scale, and the sun, all by the size of the plant. */
  private setStage() {
    this.clear(this.stage);
    const centre = this.box.getCenter(new Vector3()), extent = this.box.getSize(new Vector3());
    const wide = Math.max(extent.x, extent.z, 4);
    this.grid = GRID.find((step) => wide / step <= 24) ?? 50;
    const n = Math.ceil(wide / this.grid / 2) + 3, half = n * this.grid;
    const [cx, cz] = [Math.round(centre.x / this.grid) * this.grid, Math.round(centre.z / this.grid) * this.grid];
    const points: number[] = [];
    for (let k = -n; k <= n; k++) {
      const s = k * this.grid;
      points.push(cx + s, 0, cz - half, cx + s, 0, cz + half, cx - half, 0, cz + s, cx + half, 0, cz + s);
    }
    const geometry = new BufferGeometry().setAttribute("position", new BufferAttribute(new Float32Array(points), 3));
    this.stage.add(new LineSegments(geometry, new LineBasicMaterial({ color: this.palette.grid })));
    const ground = new Mesh(new PlaneGeometry(half * 4, half * 4).rotateX(-Math.PI / 2), new ShadowMaterial({ opacity: 0.16 }));
    ground.position.set(cx, -0.01, cz);
    ground.receiveShadow = true;
    const person = merge(FIGURE, 12);
    paint(person.faces, person.tones, this.palette, this.palette.person);
    person.edges.dispose();
    const figure = new Mesh(person.faces, new MeshLambertMaterial({ vertexColors: true }));
    figure.position.set(this.box.min.x - 1.2, 0, this.box.max.z + 1.2);
    figure.castShadow = true;
    this.stage.add(ground, figure);
    const ball = this.box.getBoundingSphere(new Sphere()), r = Math.max(ball.radius, 3);
    this.sun.position.copy(ball.center).add(new Vector3(-0.55, 1.1, 0.7).multiplyScalar(r * 2));
    this.sun.target.position.copy(ball.center);
    Object.assign(this.sun.shadow.camera, { left: -r * 1.3, right: r * 1.3, top: r * 1.3, bottom: -r * 1.3, near: 0.1, far: r * 6 });
    this.sun.shadow.camera.updateProjectionMatrix();
    this.renderer.shadowMap.needsUpdate = true;
    this.camera.far = r * 40;
    this.camera.near = Math.max(0.05, r / 500);
    this.controls.maxDistance = r * 12;
    this.camera.updateProjectionMatrix();
  }

  /** The whole plant in the window. */
  frame() {
    const ball = this.box.getBoundingSphere(new Sphere());
    const angle = (this.camera.fov * Math.PI) / 360, narrow = Math.min(1, this.camera.aspect);
    const distance = (Math.max(ball.radius, 1.5) / Math.sin(Math.atan(Math.tan(angle) * narrow))) * 0.92;
    if (this.walking) return;
    this.controls.target.copy(ball.center);
    this.camera.position.copy(ball.center).add(new Vector3(-0.5, 0.55, 1).normalize().multiplyScalar(distance));
    this.controls.update();
    this.draw();
  }

  private clear(group: Group) {
    group.traverse((o) => {
      if (o instanceof Mesh || o instanceof LineSegments) {
        o.geometry.dispose();
        if (![this.faces, this.lines, this.glass, this.opened].includes(o.material as MeshLambertMaterial)) (o.material as LineBasicMaterial).dispose();
      }
    });
    group.clear();
  }

  dispose() {
    this.closed = true;
    cancelAnimationFrame(this.waiting);
    this.resize.disconnect();
    this.seen.disconnect();
    this.setFlow(false, false);
    this.controls.dispose();
    this.clear(this.plant);
    this.clear(this.stage);
    this.entries = [];
    this.lineup = null;
    this.faces.dispose();
    this.lines.dispose();
    this.glass.dispose();
    this.opened.dispose();
    this.sun.dispose();
    this.renderer.dispose();
    // The browser keeps only a few WebGL contexts; without this a closed view holds its own until the garbage is collected.
    this.renderer.forceContextLoss();
    this.labels.remove();
    this.canvas.remove();
  }
}
