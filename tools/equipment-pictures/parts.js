/**
 * Building blocks of the equipment models (T168): shells with a cut-out window, nozzles, supports,
 * pipes, motors and internals. Lengths are arbitrary units; y points up and the ground is y = 0.
 */
import * as THREE from "three";

export const V = (x, y, z) => new THREE.Vector3(x, y, z);
const { PI } = Math;

// ---- materials -------------------------------------------------------------------------------

const cache = new Map();
/** Painted metal in one of the family colours (design/tokens.css), or any colour. */
export const FAMILY = {
  column: "#3b93cc", vessel: "#e3ad1c", reactor: "#4ea23c", heat: "#bf7434", rotating: "#d2402f",
  mixing: "#7d94a6", feed: "#e8702a", product: "#35a99f",
};
function mat(key, make) {
  if (!cache.has(key)) cache.set(key, make());
  return cache.get(key);
}
export const paint = (color) => mat(`p${color}`, () => new THREE.MeshPhysicalMaterial({
  color: FAMILY[color] ?? color, metalness: 0.15, roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.3, side: THREE.DoubleSide,
}));
const metal = (key, color, roughness, metalness = 0.85) => mat(key, () => new THREE.MeshStandardMaterial({ color, metalness, roughness, side: THREE.DoubleSide }));
export const steel = metal("steel", "#c3cad0", 0.32);
export const inside = metal("inside", "#dfe4e8", 0.5, 0.45);
export const iron = metal("iron", "#59636c", 0.5, 0.6);
export const dark = metal("dark", "#333a40", 0.55, 0.4);
export const copper = metal("copper", "#d08a55", 0.3);
export const brass = metal("brass", "#d9b04c", 0.3);
export const concrete = metal("concrete", "#b9b6ae", 0.95, 0);
export const white = paint("#e9ecee");
export const yellow = paint("#f2b90f");
export const motorBlue = paint("#3c6e99");
const clear = (key, color, opacity) => mat(key, () => new THREE.MeshPhysicalMaterial({ color, transparent: true, opacity, roughness: 0.1, metalness: 0, side: THREE.DoubleSide, depthWrite: false }));
export const water = clear("water", "#3e8fd0", 0.72);
export const crude = clear("crude", "#a85a1c", 0.8);
export const oil = clear("oil", "#e9a63a", 0.75);
export const glass = clear("glass", "#bfe0ef", 0.28);
const glow = (key, color) => mat(key, () => new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.7, roughness: 0.6 }));
export const flame = glow("flame", "#ff8a1f");
export const hot = glow("hot", "#d8431c");

/** Cross-hatched sheet for structured packing. */
const hatch = (flip) => mat(`hatch${flip}`, () => {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const g = c.getContext("2d"); g.fillStyle = "#cfd6db"; g.fillRect(0, 0, 64, 64); g.strokeStyle = "#6d7a84"; g.lineWidth = 9;
  for (let i = -64; i < 128; i += 32) { g.beginPath(); g.moveTo(flip ? i : i + 64, 0); g.lineTo(flip ? i + 64 : i, 64); g.stroke(); }
  const map = new THREE.CanvasTexture(c); map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(16, 1.4); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8;
  return new THREE.MeshStandardMaterial({ map, metalness: 0.4, roughness: 0.5 });
});

// ---- basics ----------------------------------------------------------------------------------

export const group = (...items) => { const g = new THREE.Group(); add(g, ...items); return g; };
export const add = (g, ...items) => { for (const i of items.flat(Infinity)) if (i) g.add(i); return g; };
const moved = (o) => o.position.lengthSq() > 0;
const turned = (o) => Math.abs(o.quaternion.w) < 1 - 1e-9;
/** Moves an object. One that already has a place is wrapped, so that moves add up. */
export const at = (o, x = 0, y = 0, z = 0) => { const g = moved(o) ? group(o) : o; g.position.set(x, y, z); return g; };
/** Turns an object around the origin, after any earlier turn or move. */
export const turn = (o, x = 0, y = 0, z = 0) => { const g = moved(o) || turned(o) ? group(o) : o; g.rotation.set(x, y, z); return g; };
/** Puts an object built along y on the x axis (y → x). */
export const lay = (o) => group(turn(o, 0, 0, -PI / 2));
export const range = (n, f) => Array.from({ length: n }, (_, i) => f(i, n > 1 ? i / (n - 1) : 0));

export const box = (w, h, d, m = iron, x = 0, y = 0, z = 0) => at(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m), x, y, z);
export const ball = (r, m = steel, x = 0, y = 0, z = 0) => at(new THREE.Mesh(new THREE.SphereGeometry(r, 48, 32), m), x, y, z);
export const ring = (r, t, m = steel, y = 0) => at(turn(new THREE.Mesh(new THREE.TorusGeometry(r, t, 10, 72), m), PI / 2), 0, y);
/** Cylinder between two points; a cone when r2 (radius at b) differs. */
export function rod(a, b, r, m = steel, r2 = r, seg = 40) {
  const d = b.clone().sub(a);
  const o = new THREE.Mesh(new THREE.CylinderGeometry(r2, r, d.length(), seg), m);
  o.position.copy(a).addScaledVector(d, 0.5);
  o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
  return o;
}
/** Upright cylinder from y1 to y2. */
export const cyl = (r, y1, y2, m = steel, r2 = r, x = 0, z = 0) => rod(V(x, y1, z), V(x, y2, z), r, m, r2, 64);
/** Body turned around y from [radius, y] points. */
export const lathe = (points, m, start = 0, length = 2 * PI) =>
  new THREE.Mesh(new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), 72, start, length), m);

/** Pipe through points with rounded corners. */
export function pipe(points, r = 0.12, m = steel, bend = r * 2.4) {
  const p = points.map((q) => (q.isVector3 ? q : V(...q)));
  const path = new THREE.CurvePath();
  let from = p[0];
  for (let i = 1; i < p.length; i++) {
    if (i === p.length - 1) { path.add(new THREE.LineCurve3(from, p[i])); break; }
    const u = p[i].clone().sub(p[i - 1]), w = p[i + 1].clone().sub(p[i]);
    const b = Math.min(bend, u.length() * 0.49, w.length() * 0.49);
    const s = p[i].clone().addScaledVector(u.normalize(), -b), e = p[i].clone().addScaledVector(w.normalize(), b);
    path.add(new THREE.LineCurve3(from, s)); path.add(new THREE.QuadraticBezierCurve3(s, p[i], e)); from = e;
  }
  return new THREE.Mesh(new THREE.TubeGeometry(path, p.length * 28, r, 20), m);
}
class Helix extends THREE.Curve {
  constructor(r, h, turns, r2 = r) { super(); Object.assign(this, { r, h, turns, r2 }); }
  getPoint(t, out = V(0, 0, 0)) {
    const a = t * this.turns * 2 * PI, r = this.r + (this.r2 - this.r) * t;
    return out.set(r * Math.sin(a), t * this.h, r * Math.cos(a));
  }
}
export const helix = (r, h, turns, t, m = steel, r2 = r) =>
  new THREE.Mesh(new THREE.TubeGeometry(new Helix(r, h, turns, r2), Math.ceil(turns * 56), t, 14), m);

// ---- shells ----------------------------------------------------------------------------------

/** Wall of a cylinder from y1 to y2 without the sector `w` (radians) around direction `phi`. */
export function wall(R, y1, y2, m, w = 0, phi = 0.55, t = R * 0.07) {
  const c = phi - PI / 2, s = new THREE.Shape();
  if (w) {
    const a = c + w / 2, b = c - w / 2 + 2 * PI;
    s.absarc(0, 0, R, a, b, false); s.absarc(0, 0, R - t, b, a, true); s.closePath();
  } else {
    s.absarc(0, 0, R, 0, 2 * PI, false);
    s.holes.push(new THREE.Path().absarc(0, 0, R - t, 0, 2 * PI, true));
  }
  const o = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: y2 - y1, bevelEnabled: false, curveSegments: 72 }), m);
  return at(turn(o, -PI / 2), 0, y1);
}
const headPoints = (R, h, up) => range(19, (_, f) => [R * Math.cos(f * PI / 2), (up ? 1 : -1) * h * Math.sin(f * PI / 2)]);
export const dome = (R, h, m, y, up = true) => at(lathe(headPoints(R, h, up), m), 0, y);

/**
 * Upright vessel with dished heads; tangent lines at y1 and y2. `win: [from, to, angle]` cuts a
 * window into the wall and shows the inside.
 */
export function vessel(R, y1, y2, m, { win, head = R * 0.5, phi = 0.55, heads = [true, true], seams = [] } = {}) {
  const g = group();
  if (win) {
    const [a, b, w = 1.9] = win;
    if (a > y1) add(g, wall(R, y1, a, m));
    if (b < y2) add(g, wall(R, b, y2, m));
    add(g, wall(R, a, b, m, w, phi), at(lathe([[R * 0.925, 0], [R * 0.925, b - a]], inside, phi + w / 2, 2 * PI - w), 0, a));
  } else add(g, wall(R, y1, y2, m));
  if (heads[0]) add(g, dome(R, head, m, y1, false), ring(R, R * 0.018, m, y1));
  if (heads[1]) add(g, dome(R, head, m, y2), ring(R, R * 0.018, m, y2));
  return add(g, seams.map((y) => ring(R, R * 0.018, m, y)));
}

export function flange(a, dir, r, m = steel, t = r * 0.35) {
  const d = dir.clone().normalize(), b = a.clone().addScaledVector(d, t);
  const g = group(rod(a, b, r * 1.75, m)), side = Math.abs(d.y) > 0.9 ? V(1, 0, 0) : V(0, 1, 0);
  const u = side.clone().cross(d).normalize(), w = d.clone().cross(u);
  return add(g, range(8, (i) => {
    const q = u.clone().multiplyScalar(Math.cos((i + 0.5) * PI / 4)).addScaledVector(w, Math.sin((i + 0.5) * PI / 4)).multiplyScalar(r * 1.42);
    return rod(a.clone().add(q).addScaledVector(d, -t * 0.5), b.clone().add(q).addScaledVector(d, t * 0.5), r * 0.17, iron, r * 0.17, 6);
  }));
}
/** Short pipe with a flange, starting inside the shell. */
export function nozzle(x, y, z, dx, dy, dz, len = 0.45, r = 0.13, m = steel) {
  const a = V(x, y, z), d = V(dx, dy, dz).normalize(), b = a.clone().addScaledVector(d, len);
  return group(rod(a, b, r, m), flange(b.clone().addScaledVector(d, -r * 0.35), d, r, m));
}
/** Round access opening with a bolted cover. */
export const manway = (x, y, z, dx, dy, dz, r = 0.26, len = 0.22) => {
  const a = V(x, y, z), d = V(dx, dy, dz).normalize(), b = a.clone().addScaledVector(d, len);
  return group(rod(a, b, r, steel), flange(b, d, r * 0.8, steel, 0.07));
};

// ---- supports --------------------------------------------------------------------------------

export const legs = (R, y, n = 4, m = iron, r = 0.07) => range(n, (i) => {
  const a = (i + 0.5) * 2 * PI / n + 0.2, x = R * Math.sin(a), z = R * Math.cos(a);
  return [cyl(r, 0, y, m, r, x, z), box(r * 4, 0.05, r * 4, m, x, 0.025, z)];
});
export const skirt = (R, y, m) => group(wall(R * 1.0, 0, y, m, 0), cyl(R * 1.22, 0, 0.09, iron), cyl(0.18, y * 0.35, y * 0.36, dark));
/** Saddles below a lying drum with its axis at height y. */
export const saddles = (R, y, xs) => xs.map((x) => {
  const w = R * 1.5, s = new THREE.Shape();
  s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(R * 0.86, y - R * 0.45); s.absarc(0, y, R * 1.01, -0.47, PI + 0.47, true); s.closePath();
  const o = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.2, bevelEnabled: false, curveSegments: 30 }), iron);
  return group(at(turn(o, 0, PI / 2), x - 0.1, 0, 0), box(0.42, 0.06, w * 1.1, iron, x, 0.03));
});
export const base = (w, d, x = 0, z = 0, h = 0.16) => group(box(w, h, d, concrete, x, h / 2, z));
export const skid = (w, d, x = 0, z = 0) => group(
  box(w, 0.14, 0.1, iron, x, 0.07, z - d / 2), box(w, 0.14, 0.1, iron, x, 0.07, z + d / 2),
  box(w, 0.04, d, dark, x, 0.15, z), box(0.1, 0.14, d, iron, x - w / 2, 0.07, z), box(0.1, 0.14, d, iron, x + w / 2, 0.07, z));

/** Ring platform with a handrail on part of the circumference. */
export function platform(R, y, w = 0.42, from = -2.9, to = 0.1) {
  const s = new THREE.Shape(), a = from - PI / 2, b = to - PI / 2;
  s.absarc(0, 0, R + w, a, b, false); s.absarc(0, 0, R, b, a, true); s.closePath();
  const deck = at(turn(new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.05, bevelEnabled: false, curveSegments: 40 }), iron), -PI / 2), 0, y);
  const p = (f, h) => { const q = from + (to - from) * f; return V((R + w) * Math.sin(q), y + h, (R + w) * Math.cos(q)); };
  const n = 9, rail = (h) => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(range(25, (_, f) => p(f, h))), 60, 0.018, 6), yellow);
  return group(deck, rail(0.42), rail(0.22), range(n, (_, f) => rod(p(f, 0), p(f, 0.42), 0.018, yellow, 0.018, 6)));
}
/** Straight ladder at angle `phi` outside radius R. */
export function ladder(R, y1, y2, phi = -0.6) {
  const g = group(box(0.03, y2 - y1, 0.03, yellow, -0.13, (y1 + y2) / 2, R + 0.16), box(0.03, y2 - y1, 0.03, yellow, 0.13, (y1 + y2) / 2, R + 0.16),
    range(Math.round((y2 - y1) / 0.2), (i) => box(0.26, 0.022, 0.022, yellow, 0, y1 + 0.1 + i * 0.2, R + 0.16)));
  return turn(g, 0, phi, 0);
}
export const railing = (x1, x2, z1, z2, y) => {
  const c = [V(x1, y, z1), V(x2, y, z1), V(x2, y, z2), V(x1, y, z2), V(x1, y, z1)];
  return range(4, (i) => [0.22, 0.42].map((h) => rod(c[i].clone().add(V(0, h, 0)), c[i + 1].clone().add(V(0, h, 0)), 0.018, yellow, 0.018, 6))
    .concat(range(4, (_, f) => { const q = c[i].clone().lerp(c[i + 1], f); return rod(q, q.clone().add(V(0, 0.42, 0)), 0.018, yellow, 0.018, 6); })));
};

// ---- internals -------------------------------------------------------------------------------

/** Sieve tray with a downcomer, alternating sides. */
export function tray(R, y, odd, wet = true) {
  const s = new THREE.Shape(), k = 0.85, q = R * 0.92;
  s.absarc(0, 0, q, k, 2 * PI - k, false); s.closePath();
  const flat = (h, m) => turn(new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: h, bevelEnabled: false, curveSegments: 40 }), m), -PI / 2);
  const x = q * Math.cos(k), z = 2 * q * Math.sin(k);
  const g = group(flat(0.035, steel), wet && at(flat(0.075, water), 0, 0.036), box(0.03, 0.3, z, steel, x, -0.05));
  return at(turn(g, 0, odd ? PI : 0, 0), 0, y);
}
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
/** Loose fill of short tubes ("rings") or balls between y1 and y2. */
export function fill(R, y1, y2, kind = "rings", size = 0.085, m = steel) {
  seed = 7;
  const geo = kind === "rings" ? new THREE.CylinderGeometry(size, size, size * 2, 12, 1, true) : new THREE.SphereGeometry(size, 14, 10);
  const n = Math.min(9000, Math.round(R * R * PI * (y2 - y1) / (size ** 3 * 7)));
  const o = new THREE.InstancedMesh(geo, m, n), d = new THREE.Object3D(), q = R * 0.92 - size;
  for (let i = 0; i < n; i++) {
    const a = rnd() * 2 * PI, r = q * Math.sqrt(rnd());
    d.position.set(r * Math.sin(a), y1 + size + rnd() * (y2 - y1 - 2 * size), r * Math.cos(a));
    d.rotation.set(rnd() * 6, rnd() * 6, rnd() * 6); d.updateMatrix(); o.setMatrixAt(i, d.matrix);
  }
  return o;
}
export const grid = (R, y) => cyl(R * 0.92, y - 0.03, y + 0.03, iron);
/** Blocks of corrugated sheets with alternating direction. */
export const sheets = (R, y1, y2, n) => range(n, (i) => {
  const h = (y2 - y1) / n;
  return [cyl(R * 0.9, y1 + i * h + 0.02, y1 + (i + 1) * h - 0.02, hatch(i % 2)), ring(R * 0.905, 0.012, iron, y1 + i * h + 0.02)];
});
/** Tubes along y in a hexagonal grid inside radius R. */
export const bundle = (R, y1, y2, pitch = 0.17, r = 0.055, m = copper) => {
  const out = [];
  for (let i = -30; i <= 30; i++) for (let j = -30; j <= 30; j++) {
    const x = (i + j / 2) * pitch, z = j * pitch * 0.866;
    if (Math.hypot(x, z) < R - r) out.push(cyl(r, y1, y2, m, r, x, z));
  }
  return out;
};
export const liquid = (R, y1, y2, m = water, bottom = 0) => group(cyl(R * 0.915, y1, y2, m), bottom ? dome(R * 0.915, bottom * 0.9, m, y1, false) : null);
/** Shaft with paddles; `y` is the height of the impeller. */
export const impeller = (y, r, m = steel, blades = 4) => group(cyl(r * 0.2, y - 0.1, y + 0.1, m), range(blades, (i) => {
  const b = box(r, 0.2, 0.035, m, r / 2); b.rotation.x = 0.7; return at(turn(group(b), 0, i * 2 * PI / blades + 0.3, 0), 0, y);
}));

// ---- drives ----------------------------------------------------------------------------------

/** Electric motor along x, its shaft end at x = 0 pointing to -x, axis at y = 0. */
export function motor(r = 0.42, len = 1.1, m = motorBlue) {
  const g = group(rod(V(0, 0, 0), V(len, 0, 0), r * 0.86, m), rod(V(-0.04, 0, 0), V(0.08, 0, 0), r, m), rod(V(len - 0.08, 0, 0), V(len + 0.04, 0, 0), r, m),
    rod(V(len, 0, 0), V(len + r * 0.6, 0, 0), r * 0.97, dark, r * 0.8), rod(V(-0.3, 0, 0), V(0, 0, 0), r * 0.16, steel),
    box(len * 0.36, r * 0.42, r * 0.7, m, len * 0.45, r * 1.05), box(len * 0.8, r * 0.16, r * 1.7, m, len * 0.5, -r * 1.02));
  return add(g, range(28, (i) => { const a = i * 2 * PI / 28; const f = box(len - 0.14, r * 0.16, 0.022, m, len / 2, r * 0.9); return turn(group(f), a, 0, 0); }));
}
export const coupling = (x, y, r = 0.15) => group(rod(V(x - 0.13, y, 0), V(x - 0.02, y, 0), r, iron), rod(V(x + 0.02, y, 0), V(x + 0.13, y, 0), r, iron), rod(V(x - 0.25, y, 0), V(x + 0.25, y, 0), r * 0.45, steel));
/** Upright drive for agitators: gearbox and motor above height y. */
export const topDrive = (y, r = 0.3) => group(cyl(r * 0.75, y, y + 0.3, iron), cyl(r * 1.15, y + 0.3, y + 0.38, iron), at(turn(motor(r, r * 2.4), 0, 0, PI / 2), 0, y + 0.42));
export function handwheel(y, r = 0.36, m = paint("#c23b2a")) {
  return group(ring(r, r * 0.09, m, y), range(3, (i) => at(turn(box(r * 2, 0.04, 0.06, m), 0, i * PI / 3, 0), 0, y)), cyl(r * 0.16, y - 0.05, y + 0.08, iron));
}
/** Arrow lying on the ground, showing the flow. */
export function arrow(x1, x2, y, z, m, w = 0.16) {
  const s = new THREE.Shape([[x1, -w], [x2 - w * 2.6, -w], [x2 - w * 2.6, -w * 2.2], [x2, 0], [x2 - w * 2.6, w * 2.2], [x2 - w * 2.6, w], [x1, w]].map(([a, b]) => new THREE.Vector2(a, b)));
  return at(new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.08, bevelEnabled: false }), m), 0, y, z);
}
/** Finned fan ring with blades, axis y. */
export const fan = (R, y, m = steel, blades = 5) => group(wall(R, y - 0.18, y + 0.18, m, 0, 0, 0.05), cyl(R * 0.18, y - 0.1, y + 0.12, iron), range(blades, (i) => {
  const b = box(R * 0.8, 0.03, R * 0.3, yellow, R * 0.52); b.rotation.x = 0.45; return at(turn(group(b), 0, i * 2 * PI / blades, 0), 0, y);
}));
