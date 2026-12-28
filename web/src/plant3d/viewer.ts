import {
  Box3, BufferAttribute, BufferGeometry, Color, DirectionalLight, Group, HemisphereLight, LineBasicMaterial, LineSegments, Mesh, MeshLambertMaterial,
  PerspectiveCamera, Plane, PlaneGeometry, Raycaster, Scene, ShadowMaterial, Sphere, Vector2, Vector3, WebGLRenderer,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { merge, paint, UP, type Palette } from "./build";
import type { Placed, Solid } from "./model";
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

interface Entry { placed: Placed; mesh: Mesh; lines: LineSegments; tones: Uint8Array }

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
  private pipes: { pipe: Pipe; mesh: Mesh; tones: Uint8Array }[] = [];
  private faces = new MeshLambertMaterial({ vertexColors: true });
  private lines = new LineBasicMaterial({ transparent: true, opacity: 0.55 });
  private waiting = 0;
  private resize: ResizeObserver;
  private box = new Box3();
  private ray = new Raycaster();
  /** Distance of the lines on the ground. */
  grid = 1;
  /** With it, a pointer that goes down on an item moves its unit; called once, when it is let go. */
  onMove: ((unit: string, by: [number, number]) => void) | null = null;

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
    canvas.addEventListener("pointerdown", this.grab, { capture: true });
    this.setPalette(palette);
    this.fitWindow();
  }

  private aim(e: PointerEvent) {
    const r = this.canvas.getBoundingClientRect();
    this.ray.setFromCamera(new Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), this.camera);
  }

  /** The unit under the pointer. */
  unitAt(e: PointerEvent): string | null {
    this.aim(e);
    const hit = this.ray.intersectObjects(this.entries.map((x) => x.mesh), false)[0];
    return this.entries.find((x) => x.mesh === hit?.object)?.placed.item.unit ?? null;
  }

  private grab = (e: PointerEvent) => {
    if (!this.onMove || e.button !== 0) return;
    const unit = this.unitAt(e);
    if (!unit) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    const own = this.entries.filter((x) => x.placed.item.unit === unit), ground = new Plane(UP, 0), from = new Vector3(), to = new Vector3();
    // The point on a plane at the height that was grasped stays under the pointer.
    ground.constant = -(this.ray.intersectObjects(own.map((x) => x.mesh), false)[0]?.point.y ?? 0);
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
    if (!this.waiting) this.waiting = requestAnimationFrame(this.drawNow);
  };

  drawNow = () => {
    cancelAnimationFrame(this.waiting);
    this.waiting = 0;
    this.renderer.render(this.scene, this.camera);
  };

  private fitWindow() {
    const { clientWidth: w, clientHeight: h } = this.host;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.drawNow();
  }

  setPalette(palette: Palette) {
    this.palette = palette;
    this.scene.background = new Color(palette.background);
    this.lines.color.set(palette.line);
    this.entries.forEach((e) => paint(e.mesh.geometry, e.tones, palette));
    this.pipes.forEach((p) => paint(p.mesh.geometry, p.tones, palette, palette.pipe));
    if (this.entries.length) this.setStage();
    this.draw();
  }

  /** Replaces everything that is drawn. The camera stays unless `frame` asks for a new view. */
  show(placed: Placed[], pipes: Pipe[], frame: boolean) {
    this.clear(this.plant);
    this.entries = placed.map((p) => {
      const { faces, edges, tones } = merge(p.shape.solids);
      paint(faces, tones, this.palette);
      const mesh = new Mesh(faces, this.faces), lines = new LineSegments(edges, this.lines);
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.name = p.item.id;
      mesh.add(lines);
      mesh.position.set(p.at[0], 0, p.at[1]);
      mesh.rotation.y = p.turn;
      this.plant.add(mesh);
      return { placed: p, mesh, lines, tones };
    });
    this.pipes = pipes.map((pipe) => {
      const { faces, edges, tones } = merge(pipeSolids(pipe), 12);
      edges.dispose();
      paint(faces, tones, this.palette, this.palette.pipe);
      const mesh = new Mesh(faces, this.faces);
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.name = pipe.id;
      this.plant.add(mesh);
      return { pipe, mesh, tones };
    });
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
    this.controls.target.copy(ball.center);
    this.camera.position.copy(ball.center).add(new Vector3(-0.5, 0.55, 1).normalize().multiplyScalar(distance));
    this.controls.update();
    this.draw();
  }

  private clear(group: Group) {
    group.traverse((o) => {
      if (o instanceof Mesh || o instanceof LineSegments) {
        o.geometry.dispose();
        if (o.material !== this.faces && o.material !== this.lines) (o.material as LineBasicMaterial).dispose();
      }
    });
    group.clear();
  }

  dispose() {
    cancelAnimationFrame(this.waiting);
    this.resize.disconnect();
    this.controls.dispose();
    this.clear(this.plant);
    this.clear(this.stage);
    this.entries = [];
    this.pipes = [];
    this.faces.dispose();
    this.lines.dispose();
    this.sun.dispose();
    this.renderer.dispose();
    // The browser keeps only a few WebGL contexts; without this a closed view holds its own until the garbage is collected.
    this.renderer.forceContextLoss();
    this.canvas.remove();
  }
}
