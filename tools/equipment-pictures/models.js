/**
 * One model per equipment picture (T168). Own designs built from `parts.js`; nothing is traced or
 * copied from other products. Windows are cut into walls where the inside explains the equipment.
 */
import * as THREE from "three";
import {
  V, add, arrow, at, ball, base, box, brass, bundle, concrete, copper, coupling, crude, cyl, dark, dome, fan, fill, flame, flange, glass, grid, group,
  handwheel, helix, hot, impeller, inside, iron, ladder, lathe, lay, legs, liquid, manway, motor, motorBlue, nozzle, oil, paint, pipe, platform,
  railing, range, ring, rod, saddles, sheets, skid, skirt, steel, topDrive, tray, turn, vessel, wall, water, white, yellow,
} from "./parts.js";

const { PI } = Math;
const col = paint("column"), ves = paint("vessel"), rea = paint("reactor"), heat = paint("heat"), rot = paint("rotating"), mix = paint("mixing");
const SIDE = -0.35; // where the viewer looks into a lying shell

/** Drops, bubbles or grains far apart: a part of a full bed. */
const sparse = (R, y1, y2, size, m, part) => { const f = fill(R, y1, y2, "balls", size, m); f.count = Math.round(f.count * part); return f; };

/** Lying shell with its axis at height y; the window is given along x. */
const drum = (R, L, y, m, opts = {}) => at(lay(vessel(R, -L / 2, L / 2, m, { phi: SIDE, ...opts })), 0, y);
/** The same place for things built along y. */
const within = (y, ...items) => at(lay(group(...items)), 0, y);
/** Liquid in a lying drum up to height h above the axis. */
function pool(R, L, y, h, m = water, bottom = -R) {
  const r = R * 0.92, s = new THREE.Shape(), n = 40, w = (q) => Math.sqrt(Math.max(0, r * r - q * q));
  const lo = Math.max(bottom, -r), pts = range(n, (_, f) => lo + (h - lo) * f);
  pts.forEach((q, i) => (i ? s.lineTo(w(q), q) : s.moveTo(w(q), q))); pts.reverse().forEach((q) => s.lineTo(-w(q), q));
  return at(turn(new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: L, bevelEnabled: false }), m), 0, PI / 2), -L / 2, y);
}

// ---- tanks and pipes -------------------------------------------------------------------------

const stair = (R, h) => range(24, (_, f) => { const a = -1.5 + f * 1.75; return at(turn(box(0.34, 0.03, 0.1, yellow), 0, a + PI / 2, 0), (R + 0.17) * Math.sin(a), 0.12 + f * (h - 0.15), (R + 0.17) * Math.cos(a)); })
  .concat(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(range(30, (_, f) => { const a = -1.5 + f * 1.75; return V((R + 0.34) * Math.sin(a), 0.5 + f * (h - 0.15), (R + 0.34) * Math.cos(a)); })), 80, 0.02, 6), yellow));
const line = (m) => group(base(0.5, 0.7, -1.1), base(0.5, 0.7, 1.1), box(0.16, 0.6, 0.4, iron, -1.1, 0.4), box(0.16, 0.6, 0.4, iron, 1.1, 0.4),
  rod(V(-1.9, 1, 0), V(1.9, 1, 0), 0.4, m), flange(V(-1.9, 1, 0), V(-1, 0, 0), 0.4), flange(V(1.9, 1, 0), V(1, 0, 0), 0.4), flange(V(-0.02, 1, 0), V(1, 0, 0), 0.4, steel, 0.12), flange(V(0, 1, 0), V(-1, 0, 0), 0.4, steel, 0.12),
  arrow(-1.2, 1.3, 1.75, 0, m, 0.14));
const tank = (R, h, roof) => group(cyl(R * 1.08, 0, 0.1, concrete), wall(R, 0.1, h, white, 0, 0, 0.05), ring(R, 0.03, white, h), range(3, (i) => ring(R, 0.012, white, 0.1 + (i + 1) * (h - 0.1) / 4)),
  stair(R, h), nozzle(R * 0.92 * Math.sin(1.1), 0.42, R * 0.92 * Math.cos(1.1), Math.sin(1.1), 0, Math.cos(1.1), 0.5, 0.13), manway(R * 0.96 * Math.sin(0.55), 0.6, R * 0.96 * Math.cos(0.55), Math.sin(0.55), 0, Math.cos(0.55), 0.26), roof);

const tee = (m, out) => group(rod(V(-1.2, 1.2, 0), V(1.2, 1.2, 0), 0.36, m), rod(V(0, 1.2, 0), V(0, 2.3, 0), 0.36, m), ring(0.37, 0.03, m, 1.58),
  flange(V(-1.2, 1.2, 0), V(-1, 0, 0), 0.36), flange(V(1.2, 1.2, 0), V(1, 0, 0), 0.36), flange(V(0, 2.3, 0), V(0, 1, 0), 0.36),
  box(0.3, 0.84, 0.3, iron, 0, 0.42), base(1, 0.8),
  arrow(-2.3, -1.45, 1.2, 0, out ? paint("feed") : paint("feed"), 0.08), arrow(1.45, 2.3, 1.2, 0, paint("product"), 0.08),
  at(turn(arrow(-0.45, 0.45, 0, 0, out ? paint("product") : paint("feed"), 0.08), 0, 0, out ? PI / 2 : -PI / 2), 0, 3.0, 0));
const mixBox = (out) => group(base(2.4, 1.6), box(1.7, 1.5, 1.2, mix, 0, 1.05), range(5, (i) => box(0.05, 1.5, 0.06, iron, -0.7 + i * 0.35, 1.05, 0.62)), box(1.8, 0.07, 1.3, iron, 0, 1.82), box(1.8, 0.07, 1.3, iron, 0, 0.3),
  [0.65, 1.45].map((y) => nozzle(out ? 0.8 : -0.8, y, 0, out ? 1 : -1, 0, 0, 0.55, 0.16)), nozzle(out ? -0.8 : 0.8, 1.05, 0, out ? -1 : 1, 0, 0, 0.55, 0.22));

// ---- vessels ---------------------------------------------------------------------------------

const uprightDrum = (m, opts, ...items) => group(vessel(0.8, 1, 3.4, m, { seams: [1.8, 2.6], ...opts }), legs(0.68, 1.1), nozzle(0, 3.75, 0, 0, 1, 0, 0.35), nozzle(0, 0.65, 0, 0, -1, 0, 0.3, 0.11), nozzle(-0.75, 2.45, 0, -1, 0, 0), items);
const lyingDrum = (m, opts, ...items) => group(drum(0.8, 3.4, 1.6, m, opts), saddles(0.8, 1.6, [-1.15, 1.15]), nozzle(-1.3, 2.35, 0, 0, 1, 0), nozzle(1.3, 2.35, 0, 0, 1, 0), items);

// ---- columns ---------------------------------------------------------------------------------

const H = 6.4;
function column(m, win, ...items) {
  return group(skirt(0.7, 0.9, m), vessel(0.7, 0.9, H, m, { win, seams: win ? [] : [2.2, 3.5, 4.8] }), platform(0.7, H - 0.35), platform(0.7, 3.1, 0.4, -2.9, -0.55), ladder(0.7, 0.1, H, -0.95),
    nozzle(0, H + 0.3, 0, 0, 1, 0, 0.35), nozzle(0.65, H - 0.75, 0, 1, 0, 0.1), nozzle(0.65, 1.15, 0, 1, 0, 0.1), nozzle(-0.65, 1.7, 0, -1, 0, 0), items);
}
const W = [1.7, 5.7, 1.9];
const trays = (from = 1.95, to = 5.5, n = 8, R = 0.7) => range(n, (i, f) => tray(R, from + (to - from) * f, i % 2 === 1));
const packed = (R = 0.7) => [grid(R, 1.95), fill(R, 2, 3.5), grid(R, 3.95), fill(R, 4, 5.35), cyl(0.06, 3.65, 3.7, steel, 0.5)];
const structured = () => [grid(0.7, 1.9), sheets(0.7, 1.95, 3.6, 5), grid(0.7, 4), sheets(0.7, 4.05, 5.4, 4)];
/** Condenser, reflux drum and reboiler beside a column. */
const still = (win, ...items) => group(column(col, win, items),
  at(lay(vessel(0.32, -0.7, 0.7, heat)), 2.3, 5.5, 0), pipe([[0, H + 0.6, 0], [0, H + 0.95, 0], [2.3, H + 0.95, 0], [2.3, 5.8, 0]], 0.1), box(0.1, 1.2, 0.5, iron, 1.8, 4.62), box(0.1, 1.2, 0.5, iron, 2.8, 4.62),
  at(lay(vessel(0.36, -0.75, 0.75, ves)), 2.3, 4, 0), pipe([[2.3, 5.2, 0], [2.3, 4.3, 0]], 0.08), pipe([[1.7, 3.7, 0], [1.7, 3.3, 0], [1.15, 3.3, 0], [1.15, H - 0.75, 0.05], [0.7, H - 0.75, 0.05]], 0.07),
  range(4, (i) => box(0.09, 3.7, 0.09, iron, i % 2 ? 3 : 1.6, 1.85, i < 2 ? 0.32 : -0.32)), box(1.6, 0.08, 0.8, iron, 2.3, 3.6),
  at(lay(vessel(0.34, -0.7, 0.7, heat)), 2.2, 1, 0), box(0.12, 0.65, 0.5, iron, 1.85, 0.33), box(0.12, 0.65, 0.5, iron, 2.6, 0.33),
  pipe([[0, 0.55, 0.3], [0, 0.3, 0.3], [1.4, 0.3, 0.3], [2, 0.3, 0.1], [2, 0.75, 0]], 0.07), pipe([[2.2, 1.3, 0], [2.2, 1.75, 0], [0.65, 1.75, 0]], 0.1));

// ---- heat exchangers -------------------------------------------------------------------------

const baffles = (R, xs) => xs.map((x, i) => at(turn(new THREE.Mesh(new THREE.CylinderGeometry(R * 0.9, R * 0.9, 0.035, 48, 1, false, 0.62, 2 * PI - 1.24), steel), 0, i % 2 ? PI / 2 : -PI / 2, 0), 0, x, 0));
/** Shell with tubes; the front channel stands at the left. */
function shellTube(m, { win = [-1.15, 1.15, 2.1], u = false } = {}) {
  const R = 0.6, y = 1.35;
  return group(drum(R, 3, y, m, { win, heads: [false, u] }), within(y, bundle(R * 0.84, -1.5, u ? 1.2 : 1.5, 0.19, 0.06), baffles(R, [-0.85, -0.28, 0.28, 0.85]),
    cyl(R * 1.22, -1.6, -1.5, steel), cyl(R * 1.22, -1.5, -1.42, iron), !u && [cyl(R * 1.22, 1.5, 1.6, steel), cyl(R * 1.22, 1.42, 1.5, iron)]),
    u && range(9, (k) => range(4, (i) => { const j = k - 4, r = (i + (j % 2 ? 0.5 : 1)) * 0.19, z = j * 0.19 * 0.866;
      return Math.hypot(r, z) < R * 0.84 - 0.06 && at(turn(new THREE.Mesh(new THREE.TorusGeometry(r, 0.06, 10, 24, PI), copper), 0, 0, -PI / 2), 1.2, y, z); })),
    at(lay(vessel(R, 0, 0.55, m, { heads: [true, false], head: 0.25 })), -2.15, y), !u && at(lay(vessel(R, 0, 0.45, m, { heads: [false, true], head: 0.25 })), 1.6, y),
    nozzle(-1.9, y + 0.5, 0, 0, 1, 0, 0.4), nozzle(-1.9, y - 0.5, 0, 0, -1, 0, 0.4), nozzle(1.3, y + 0.5, 0, 0, 1, 0, 0.4), nozzle(-1.3, y - 0.5, 0, 0, -1, 0, 0.4), saddles(R, y, [-0.9, 0.9]));
}
const airCooler = group(range(4, (i) => box(0.12, 1.9, 0.12, iron, i % 2 ? 1.5 : -1.5, 0.95, i < 2 ? 0.8 : -0.8)), box(3.2, 0.14, 0.12, iron, 0, 1.0, 0.8), box(3.2, 0.14, 0.12, iron, 0, 1.0, -0.8),
  box(0.18, 0.5, 1.9, heat, -1.7, 2.15), box(0.18, 0.5, 1.9, heat, 1.7, 2.15), box(3.3, 0.5, 0.06, heat, 0, 2.15, -0.92), box(3.3, 0.12, 0.06, heat, 0, 1.95, 0.92),
  range(3, (k) => range(11, (i) => rod(V(-1.65, 2.02 + k * 0.14, -0.8 + i * 0.16), V(1.65, 2.02 + k * 0.14, -0.8 + i * 0.16), 0.05, copper, 0.05, 12))), range(48, (i) => box(0.012, 0.42, 1.76, steel, -1.55 + i * 0.066, 2.16)),
  [-0.78, 0.78].map((x) => group(at(group(fan(0.66, 0)), x, 1.55, 0), cyl(0.05, 1.05, 1.5, steel, 0.05, x), at(turn(motor(0.17, 0.4), 0, 0, -PI / 2), x, 1.05))), nozzle(-1.7, 2.35, 0.5, 0, 1, 0, 0.4), nozzle(1.7, 2, 0.5, 0, -1, 0, 0.45));
const airCoolerInduced = group(range(4, (i) => box(0.12, 1.2, 0.12, iron, i % 2 ? 1.5 : -1.5, 0.6, i < 2 ? 0.8 : -0.8)), box(3.2, 0.12, 0.12, iron, 0, 0.55, 0.8), box(3.2, 0.12, 0.12, iron, 0, 0.55, -0.8),
  box(0.18, 0.5, 1.9, heat, -1.7, 1.45), box(0.18, 0.5, 1.9, heat, 1.7, 1.45), box(3.3, 0.5, 0.06, heat, 0, 1.45, -0.92), box(3.3, 0.12, 0.06, heat, 0, 1.25, 0.92),
  range(3, (k) => range(11, (i) => rod(V(-1.65, 1.32 + k * 0.14, -0.8 + i * 0.16), V(1.65, 1.32 + k * 0.14, -0.8 + i * 0.16), 0.05, copper, 0.05, 12))), range(48, (i) => box(0.012, 0.42, 1.76, steel, -1.55 + i * 0.066, 1.46)),
  box(3.3, 0.36, 1.86, heat, 0, 1.9), [-0.8, 0.8].map((x) => at(group(cyl(0.72, 0, 0.14, dark), fan(0.7, 0.3), range(3, (i) => at(turn(box(1.4, 0.03, 0.03, iron), 0, i * PI / 3, 0), 0, 0.5))), x, 2.05, 0)),
  nozzle(-1.7, 1.65, 0.5, -1, 0, 0, 0.4), nozzle(1.7, 1.3, 0.5, 1, 0, 0, 0.4));

// ---- filters ---------------------------------------------------------------------------------

const filterPress = group(base(4.2, 1.5), box(0.2, 1.7, 1.5, ves, -1.7, 1.3), box(0.2, 1.7, 1.5, ves, 1.75, 1.3), box(0.16, 1.35, 1.3, ves, 0.92, 1.35),
  [-0.72, 0.72].map((z) => box(3.5, 0.12, 0.1, iron, 0, 1.45, z)), range(18, (i) => group(box(0.07, 1.25, 1.2, white, -1.53 + i * 0.115, 1.35), box(0.035, 1.12, 1.08, i % 3 ? concrete : crude, -1.475 + i * 0.115, 1.35))),
  lay(at(group(cyl(0.2, 0, 0.75, steel), cyl(0.09, -0.75, 0, steel)), -1.35, 1.7)), [-1.7, 1.75].map((x) => [-0.55, 0.55].map((z) => box(0.16, 0.5, 0.16, iron, x, 0.4, z))),
  nozzle(-1.8, 1.35, 0, -1, 0, 0, 0.4, 0.15), nozzle(-1.8, 0.75, 0.5, -1, 0, 0, 0.35, 0.1), box(2.1, 0.06, 1.1, steel, -0.55, 0.3), box(2.1, 0.22, 0.05, steel, -0.55, 0.4, 0.55));

/** The drum turns in a trough of slurry; the cake is scraped off on the far side. */
const drumFilter = group(base(3.6, 2.6), [-1.3, 1.3].map((x) => box(0.16, 1.1, 1.7, iron, x, 0.7)),
  at(lay(group(cyl(1.0, -1.1, 1.1, white), ring(1.01, 0.05, ves, -1.1), ring(1.01, 0.05, ves, 1.1), ring(1.0, 0.02, dark, -0.37), ring(1.0, 0.02, dark, 0.37), cyl(0.14, -1.75, 1.75, steel),
    lathe([[1.0, -1.02], [1.09, -1.02], [1.09, 1.02], [1.0, 1.02]], crude, PI * 0.45, PI * 1.05))), 0, 1.45),
  box(2.5, 0.08, 2.3, ves, 0, 0.42), box(2.5, 0.95, 0.07, ves, 0, 0.87, 1.15), box(2.5, 0.95, 0.07, ves, 0, 0.87, -1.15), box(0.07, 0.95, 2.3, ves, -1.25, 0.87), box(0.07, 0.95, 2.3, ves, 1.25, 0.87),
  box(2.36, 0.05, 0.12, crude, 0, 1.12, 1.07), at(turn(motor(0.24, 0.6), 0, 0, 0), 1.95, 1.45), box(0.5, 1.1, 0.5, iron, 1.95, 0.65), nozzle(-1.75, 1.45, 0, -1, 0, 0, 0.35, 0.14), nozzle(0, 0.6, 1.15, 0, 0, 1, 0.35, 0.13));
const uPipe = (y1, y2, x, r, m, dir = 1) => pipe([[x, y1, 0], [x + dir * (y2 - y1) * 0.62, y1, 0], [x + dir * (y2 - y1) * 0.62, y2, 0], [x, y2, 0]], r, m, (y2 - y1) * 0.5);

// ---- valves ----------------------------------------------------------------------------------

const valveBody = (m, y = 0.9) => group(at(lay(lathe([[0.36, -1], [0.36, -0.75], [0.56, -0.3], [0.62, 0], [0.56, 0.3], [0.36, 0.75], [0.36, 1]], m)), 0, y),
  flange(V(-0.95, y, 0), V(-1, 0, 0), 0.38), flange(V(0.95, y, 0), V(1, 0, 0), 0.38), rod(V(-1.6, y, 0), V(-1, y, 0), 0.33, steel), rod(V(1, y, 0), V(1.6, y, 0), 0.33, steel));
const bonnet = (m, y1, y2) => group(cyl(0.34, y1, y2, m, 0.26), cyl(0.5, y1 + 0.02, y1 + 0.12, m), cyl(0.5, y1 + 0.14, y1 + 0.24, m), range(8, (i) => cyl(0.045, y1 - 0.03, y1 + 0.3, iron, 0.045, 0.43 * Math.cos(i * PI / 4 + 0.2), 0.43 * Math.sin(i * PI / 4 + 0.2))));

// ---- pumps, compressors, turbines ------------------------------------------------------------

/** Spiral casing in the y–z plane with its axis along x and the outlet upwards. */
function volute(R, w, m, y, x = 0, up = 1) {
  const s = new THREE.Shape(range(60, (_, f) => { const a = f * 2 * PI, r = R * (0.82 + 0.3 * f); return new THREE.Vector2(r * Math.cos(a), r * Math.sin(a)); }));
  const o = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: w * 0.6, bevelEnabled: true, bevelThickness: w * 0.2, bevelSize: w * 0.2, bevelSegments: 6, curveSegments: 60 }), m);
  const px = R * 0.86;
  return group(at(turn(o, 0, PI / 2, 0), x - w * 0.3, y, 0), rod(V(x, y, -px), V(x, y + R * 1.35 * up, -px), w * 0.42, m), flange(V(x, y + R * 1.3 * up, -px), V(0, up, 0), w * 0.42));
}
const pedestal = (x, y, r = 0.2, m = iron, len = 0.7) => group(rod(V(x, y, 0), V(x + len, y, 0), r, m), box(len * 0.5, y, r * 1.6, m, x + len / 2, y / 2));
/** Split casing of a compressor: cone along x from r1 to r2. */
const casing = (r1, r2, x1, x2, y, m, open = true) => group(at(lay(lathe([[0.1, x1 - 0.12], [r1 * 0.9, x1 - 0.12], [r1, x1], [r2, x2], [r2 * 0.9, x2 + 0.12], [0.1, x2 + 0.12]], m, open ? 1.1 + SIDE : 0, open ? 2 * PI - 2.2 : 2 * PI)), 0, y),
  box(0.2, y - Math.min(r1, r2) * 0.6, 0.7, m, x1 + 0.2, (y - Math.min(r1, r2) * 0.6) / 2), box(0.2, y - Math.min(r1, r2) * 0.6, 0.7, m, x2 - 0.2, (y - Math.min(r1, r2) * 0.6) / 2));
const blades = (r, x, y, n = 22, m = steel, hub = 0.35, w = 0.13) => group(range(n, (i) => { const b = box(w, r * (1 - hub), 0.03, m, 0, r * (1 + hub) / 2); b.rotation.y = 0.6; return at(turn(group(b), i * 2 * PI / n, 0, 0), x, y); }));
const wheel = (r, x, y, m = steel) => group(at(lay(lathe([[0.12, -0.16], [r * 0.45, -0.12], [r, 0.08], [r, 0.12], [0.12, 0.12]], m)), x, y), range(14, (i) => { const b = box(0.12, r * 0.6, 0.025, m, -0.05, r * 0.68); b.rotation.z = -0.35; return at(turn(group(b), i * 2 * PI / 14, 0, 0), x, y); }));
const screws = (x1, x2, y, r = 0.3, m = brass) => [-1, 1].map((s) => {
  const n = 90, sh = new THREE.Shape(range(48, (_, f) => { const a = f * 2 * PI, q = r * (0.8 + 0.22 * Math.cos(4 * a)); return new THREE.Vector2(q * Math.cos(a), q * Math.sin(a)); }));
  const geo = new THREE.ExtrudeGeometry(sh, { depth: x2 - x1, steps: n, bevelEnabled: false }), p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) { const a = s * p.getZ(i) * 2.2, X = p.getX(i), Y = p.getY(i); p.setXY(i, X * Math.cos(a) - Y * Math.sin(a), X * Math.sin(a) + Y * Math.cos(a)); }
  geo.computeVertexNormals();
  return group(at(turn(new THREE.Mesh(geo, m), 0, PI / 2, 0), x1, y, s * r * 0.92), rod(V(x1 - 0.3, y, s * r * 0.92), V(x2 + 0.2, y, s * r * 0.92), r * 0.3, steel));
});
/** Housing open towards the viewer: bottom, back and ends. */
const trough = (x1, x2, y, r, d, m) => group(box(x2 - x1, 0.1, d * 2, m, (x1 + x2) / 2, y - r - 0.05), box(x2 - x1, r * 2 + 0.2, 0.1, m, (x1 + x2) / 2, y, -d), box(0.1, r * 2 + 0.2, d * 2 + 0.1, m, x1, y), box(0.1, r * 2 + 0.2, d * 2 + 0.1, m, x2, y),
  box(x2 - x1 + 0.1, 0.1, d * 0.95, m, (x1 + x2) / 2, y + r + 0.05, -d * 0.55), box(0.2, y - r, d * 1.6, iron, x1 + 0.25, (y - r) / 2), box(0.2, y - r, d * 1.6, iron, x2 - 0.25, (y - r) / 2));
const cylinderBlock = (m, xs, y = 1) => group(box(1, 1.1, 1.1, m, 0, y - 0.05), box(1.15, 0.12, 1.25, iron, 0, 0.44), at(lay(cyl(0.34, 0, 0.12, iron)), 0.5, y), xs.map((s) => group(
  rod(V(0, y, s * 0.5), V(0, y, s * 0.95), 0.24, iron), rod(V(0, y, s * 0.95), V(0, y, s * 1.85), 0.46, m), range(5, (i) => rod(V(0, y, s * (1.05 + i * 0.17)), V(0, y, s * (1.09 + i * 0.17)), 0.52, m)), rod(V(0, y, s * 1.85), V(0, y, s * 1.95), 0.53, steel),
  nozzle(0, y + 0.42, s * 1.4, 0, 1, 0, 0.4, 0.13), nozzle(0, y - 0.42, s * 1.4, 0, -1, 0, 0.25, 0.11))));
const flywheel = (x, y, R = 0.72) => group(at(lay(group(ring(R, 0.09, iron), cyl(0.16, -0.12, 0.12, iron), range(3, (i) => turn(box(R * 2, 0.07, 0.12, iron), 0, i * PI / 3, 0)))), x, y), rod(V(0.4, y, 0), V(x + 0.3, y, 0), 0.08, steel));
const stageTrain = (n) => { const L = n * 1.15; return group(base(L + 2.1, 1.7, 0.65), range(n, (i) => { const x = -L / 2 + 0.55 + i * 1.15, R = 0.78 - i * 0.13; return group(volute(R, 0.42, rot, 1.15, x), box(0.3, 0.9, 0.7, iron, x, 0.5), i < n - 1 ? coupling(x + 0.57, 1.15, 0.13) : null); }),
  nozzle(-L / 2 + 0.35, 1.15, 0, -1, 0, 0, 0.5, 0.24), coupling(L / 2 + 0.2, 1.15, 0.17), at(motor(0.52, 1.15), L / 2 + 0.55, 1.15), box(1.1, 0.5, 0.9, iron, L / 2 + 1.1, 0.38)); };

// ---- reactors --------------------------------------------------------------------------------

const reactorShell = (win, ...items) => group(vessel(0.95, 1.05, 3.9, rea, { win, seams: win ? [] : [2, 3] }), legs(0.82, 1.2, 4), nozzle(0, 4.32, 0, 0, 1, 0, 0.4, 0.16), nozzle(0, 0.62, 0, 0, -1, 0, 0.35, 0.16), items);
const RW = [1.25, 3.7, 1.95];
const jacket = (R, y1, y2, m) => group(wall(R * 1.14, y1, y2, m, 0), at(lathe([[R, -0.12], [R * 1.14, 0]], m), 0, y1), at(lathe([[R, 0.12], [R * 1.14, 0]], m), 0, y2), ring(R * 1.14, 0.02, m, (y1 + y2) / 2),
  nozzle(R * 1.1, y1 + 0.2, 0, 1, 0, 0, 0.4, 0.09), nozzle(-R * 1.1, y2 - 0.2, 0, -1, 0, 0, 0.4, 0.09));
const stirred = (m, { win = [1.1, 2.65, 1.95], fluid = water, extra } = {}) => group(vessel(0.95, 1, 2.8, m, { win }), legs(0.82, 1.15), liquid(0.95, 1, 2.2, fluid, 0.47), cyl(0.05, 0.95, 3.4, steel), impeller(1.25, 0.6), impeller(1.8, 0.45),
  range(3, (i) => at(turn(box(0.03, 1.6, 0.14, steel, 0.8), 0, i * 2 * PI / 3 + 1.9, 0), 0, 1.8)), topDrive(3.2, 0.27), nozzle(-0.55, 3.1, 0, -0.2, 1, 0, 0.35, 0.11), nozzle(0.55, 3.1, 0, 0.2, 1, 0, 0.35, 0.11), nozzle(0, 0.58, 0, 0, -1, 0, 0.28, 0.12), extra);
const tubular = (win, ...items) => group(drum(0.42, 4, 1.2, rea, { win, heads: [false, false] }), within(1.2, cyl(0.6, -2.1, -2, steel), cyl(0.6, 2, 2.1, steel), cyl(0.6, -2.22, -2.12, steel), cyl(0.6, 2.12, 2.22, steel)),
  rod(V(-2.7, 1.2, 0), V(-2.2, 1.2, 0), 0.2, steel), rod(V(2.2, 1.2, 0), V(2.7, 1.2, 0), 0.2, steel), flange(V(-2.7, 1.2, 0), V(-1, 0, 0), 0.2), flange(V(2.7, 1.2, 0), V(1, 0, 0), 0.2), saddles(0.42, 1.2, [-1.4, 1.4]), items);
const TW = [-1.6, 1.6, 2.1];
const catalyst = paint("#8b5e34"), beads = paint("#e8e2d0");

/** Coil lying on a frame between two headers. */
const lyingCoil = (m) => group(at(lay(helix(0.75, 3, 8, 0.11, m)), -1.5, 1.35), [-1.2, 0, 1.2].map((x) => group(box(0.08, 0.7, 0.1, iron, x, 0.35, 0.6), box(0.08, 0.7, 0.1, iron, x, 0.35, -0.6), box(0.1, 0.08, 1.6, iron, x, 0.52))), base(3.2, 1.8, 0, 0, 0.1),
  pipe([[-1.5, 1.35, 0.75], [-2, 1.35, 0.75], [-2.4, 1.35, 0.75]], 0.11, m), pipe([[1.5, 1.35, 0.75], [2, 1.35, 0.75], [2.4, 1.35, 0.75]], 0.11, m), flange(V(-2.4, 1.35, 0.75), V(-1, 0, 0), 0.11), flange(V(2.4, 1.35, 0.75), V(1, 0, 0), 0.11));

export const MODELS = {
  // feeds and products
  feed_line: () => line(paint("feed")),
  product_line: () => line(paint("product")),
  cone_tank: () => tank(1.7, 2.3, group(at(lathe([[1.76, 0], [0.12, 0.5], [0.1, 0.5]], white), 0, 2.3), nozzle(0, 2.75, 0, 0, 1, 0, 0.2, 0.1), at(group(box(0.6, 0.04, 0.6, iron), railing(-0.3, 0.3, -0.3, 0.3, 0)), 0.36, 2.44, 1.35))),
  floating_roof_tank: () => group(cyl(1.85, 0, 0.1, concrete), wall(1.7, 0.1, 0.35, white, 0, 0, 0.05), wall(1.7, 0.35, 2.1, white, 1.5, 0.55, 0.05), wall(1.7, 2.1, 2.4, white, 0, 0, 0.05), ring(1.74, 0.05, white, 2.36), cyl(1.62, 0.12, 1.57, oil),
    cyl(1.64, 1.58, 1.7, iron), ring(1.62, 0.05, dark, 1.66), cyl(0.5, 1.7, 1.78, steel), range(8, (i) => at(turn(box(1.05, 0.05, 0.05, steel, 1.05), 0, i * PI / 4, 0), 0, 1.72)), stair(1.7, 2.4), rod(V(-1.5, 2.45, -0.5), V(0.4, 1.78, -0.2), 0.04, yellow)),
  sphere: () => group(ball(1.4, white, 0, 2.3), ring(1.4, 0.035, steel, 2.3), range(8, (i) => { const a = i * PI / 4 + 0.15, b = a + PI / 4, p = (q, y) => V(1.42 * Math.sin(q), y, 1.42 * Math.cos(q)); return [rod(p(a, 0), p(a, 2.35), 0.09, iron), rod(p(a, 0.2), p(b, 1.7), 0.025, steel), rod(p(b, 0.2), p(a, 1.7), 0.025, steel), cyl(0.2, 0, 0.08, concrete, 0.2, p(a, 0).x, p(a, 0).z)]; }),
    nozzle(0, 0.95, 0, 0, -1, 0, 0.5, 0.12), at(platform(0.35, 0, 0.3, -PI, PI), 0, 3.66), nozzle(0, 3.65, 0, 0, 1, 0, 0.35, 0.1), new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(range(20, (_, f) => { const t = 0.1 + f * 1.4, a = -1.2 + f * 1; return V(1.5 * Math.cos(t) * Math.sin(a), 2.3 + 1.5 * Math.sin(t), 1.5 * Math.cos(t) * Math.cos(a)); })), 60, 0.035, 6), yellow)),
  bullet_tank: () => group(drum(0.85, 4, 1.55, white, { head: 0.7, seams: [-1.2, 0, 1.2] }), saddles(0.85, 1.55, [-1.4, 1.4]), manway(0, 2.35, 0, 0, 1, 0, 0.28), nozzle(-1.3, 2.35, 0, 0, 1, 0, 0.35, 0.1), nozzle(-0.9, 2.35, 0, 0, 1, 0, 0.35, 0.1), nozzle(1.3, 0.75, 0, 0, -1, 0, 0.3), box(1.6, 0.05, 0.9, iron, 0.9, 2.5), railing(0.1, 1.7, -0.45, 0.45, 2.52)),
  gas_cylinders: () => group(range(5, (i) => { const x = -1.2 + i * 0.6, m = paint(["#2f7dbd", "#e8702a", "#4ea23c", "#d2402f", "#7d94a6"][i]); return group(cyl(0.26, 0.1, 1.95, m, 0.26, x), at(dome(0.26, 0.28, m, 0), x, 1.95), cyl(0.06, 2.15, 2.4, brass, 0.06, x), at(rod(V(-0.1, 0, 0), V(0.1, 0, 0), 0.05, brass), x, 2.36, 0), pipe([[x, 2.36, 0], [x, 2.36, -0.22], [x, 2.7, -0.22]], 0.025, copper)); }),
    rod(V(-1.5, 2.7, -0.22), V(1.7, 2.7, -0.22), 0.05, steel), flange(V(1.7, 2.7, -0.22), V(1, 0, 0), 0.06), box(3.2, 0.1, 0.8, iron, 0, 0.05), box(3.1, 0.09, 0.05, iron, 0, 1.4, 0.3), box(3.1, 0.09, 0.05, iron, 0, 0.6, 0.3), range(2, (i) => box(0.09, 2.8, 0.09, iron, i ? 1.6 : -1.6, 1.4, -0.3)), box(3.2, 0.09, 0.05, iron, 0, 1.4, -0.32)),

  // mixing and splitting
  mixing_tee: () => tee(mix, false),
  splitting_tee: () => tee(mix, true),
  static_mixer: () => { const el = (i) => { const n = 24, g = new THREE.PlaneGeometry(0.76, 0.62, 1, n), p = g.attributes.position; for (let k = 0; k < p.count; k++) { const a = (p.getY(k) / 0.62 + 0.5) * PI * (i % 2 ? -1 : 1), x = p.getX(k); p.setXYZ(k, x * Math.cos(a), p.getY(k), x * Math.sin(a)); } g.computeVertexNormals(); return at(turn(new THREE.Mesh(g, i % 2 ? brass : copper), 0, (i % 2) * PI / 2, 0), 0, -1.24 + i * 0.62); };
    return group(drum(0.44, 3.2, 1.1, mix, { win: [-1.5, 1.5, 2.2], heads: [false, false] }), within(1.1, range(5, el)), flange(V(-1.6, 1.1, 0), V(-1, 0, 0), 0.44), flange(V(1.6, 1.1, 0), V(1, 0, 0), 0.44), nozzle(-1.35, 1.45, 0, 0, 1, 0, 0.35, 0.1), saddles(0.44, 1.1, [-1.1, 1.1])); },
  stirred_mixer: () => stirred(mix),
  mixing_box: () => mixBox(false),
  splitter_box: () => mixBox(true),
  manifold: () => group(at(lay(vessel(0.34, -1.6, 1.6, mix, { head: 0.2 })), 0, 1.9), [-1.15, 0, 1.15].map((x) => group(rod(V(x, 1.7, 0), V(x, 0.5, 0), 0.15, steel), flange(V(x, 0.5, 0), V(0, -1, 0), 0.15), at(ball(0.25, paint("product")), x, 1.1), rod(V(x, 1.1, 0), V(x, 1.1, 0.42), 0.05, steel), at(turn(group(handwheel(0, 0.24)), PI / 2), x, 1.1, 0.42))), nozzle(-0.6, 2.2, 0, 0, 1, 0, 0.4, 0.2), [-1.65, 1.65].map((x) => box(0.12, 1.6, 0.4, iron, x, 0.8)), base(3.7, 1)),
  separator_block: () => group(skid(2.8, 1.7), box(2, 1.6, 1.2, mix, 0, 0.97), box(2.08, 0.08, 1.28, iron, 0, 1.8), range(3, (i) => box(0.56, 1.3, 0.04, steel, -0.64 + i * 0.64, 0.97, 0.61)), nozzle(-0.95, 1, 0, -1, 0, 0, 0.5, 0.17), nozzle(0.95, 1.4, 0, 1, 0, 0, 0.5, 0.15), nozzle(0.95, 0.6, 0, 1, 0, 0, 0.5, 0.15)),
  membrane_skid: () => group(skid(3.8, 1.3), range(4, (i) => box(0.1, 2.4, 0.1, iron, i % 2 ? 1.4 : -1.4, 1.3, i < 2 ? 0.5 : -0.5)), range(3, (k) => range(2, (j) => { const y = 0.75 + k * 0.65, z = j ? -0.27 : 0.27; const cut = !j && k === 1; return group(at(lay(vessel(0.23, -1.5, 1.5, white, { win: cut ? [-1.2, 1.2, 2.2] : undefined, phi: SIDE, heads: [false, false] })), 0, y, z), cut && at(lay(group(bundle(0.2, -1.5, 1.5, 0.062, 0.022, beads))), 0, y, z), [-1.5, 1.5].map((x) => rod(V(x - 0.06, y, z), V(x + 0.06, y, z), 0.28, mix))); })),
    [-1.75, 1.75].map((x) => group(pipe([[x, 0.35, 0.27], [x, 2.5, 0.27]], 0.09), range(3, (k) => rod(V(x, 0.75 + k * 0.65, 0.27), V(x * 0.9, 0.75 + k * 0.65, 0.27), 0.05, steel)), flange(V(x, 2.5, 0.27), V(0, 1, 0), 0.09))), range(3, (k) => box(0.1, 0.08, 1.1, iron, -1.4, 0.49 + k * 0.65)), range(3, (k) => box(0.1, 0.08, 1.1, iron, 1.4, 0.49 + k * 0.65))),
  adsorber_beds: () => { const bed = (x, cut) => at(group(vessel(0.6, 0.95, 3.1, mix, { win: cut ? [1.15, 2.95, 1.95] : undefined }), cut && [grid(0.6, 1.3), fill(0.6, 1.33, 2.7, "balls", 0.05, beads)], legs(0.5, 1, 3)), x);
    return group(bed(-0.95, true), bed(0.95, false), pipe([[-0.95, 3.35, 0], [-0.95, 3.8, 0], [0.95, 3.8, 0], [0.95, 3.35, 0]], 0.09), pipe([[-0.95, 0.7, 0], [-0.95, 0.35, 0], [0.95, 0.35, 0], [0.95, 0.7, 0]], 0.09), nozzle(0, 0.35, 0, 0, 0, 1, 0.8, 0.09), nozzle(0, 3.8, 0, 0, 1, 0, 0.4, 0.09), [-0.5, 0.5].map((x) => group(at(ball(0.16, paint("rotating")), x, 3.8), at(ball(0.16, paint("rotating")), x, 0.35)))); },

  // drums
  drum_upright: () => uprightDrum(ves, {}, manway(0.7 * Math.sin(0.9), 1.6, 0.7 * Math.cos(0.9), Math.sin(0.9), 0, Math.cos(0.9)), rod(V(0.95, 1.2, 0.3), V(0.95, 2.6, 0.3), 0.05, glass), rod(V(0.95, 1.2, 0.3), V(0.95, 1.9, 0.3), 0.035, water), [1.2, 2.6].map((y) => rod(V(0.7, y, 0.3), V(1, y, 0.3), 0.05, steel))),
  drum_demister: () => uprightDrum(ves, { win: [1.15, 3.3, 1.95], seams: [] }, liquid(0.8, 1, 1.75, water, 0.4), grid(0.8, 2.85), at(sheets(0.8, 0, 0.28, 2)[0][0], 0, 2.88), rod(V(-0.75, 2.45, 0), V(-0.35, 2.45, 0), 0.13, steel), box(0.04, 0.5, 0.5, steel, -0.28, 2.45)),
  drum_lying: () => lyingDrum(ves, { win: [-1, 1, 1.7] }, pool(0.8, 3.4, 1.6, -0.05), nozzle(0.6, 0.85, 0, 0, -1, 0, 0.35)),
  cyclone: () => group(wall(0.8, 2.6, 3.7, ves, 1.7), wall(0.8, 3.7, 3.85, ves), at(lathe([[0.2, 0], [0.8, 1.8]], ves), 0, 0.8), ring(0.8, 0.03, ves, 2.6), cyl(0.82, 3.85, 3.92, ves), cyl(0.33, 2.7, 4.5, steel), flange(V(0, 4.5, 0), V(0, 1, 0), 0.33), box(1.4, 0.62, 0.36, ves, -0.9, 3.35, 0.6), box(0.08, 0.78, 0.52, steel, -1.6, 3.35, 0.6), at(helix(0.58, -1.35, 2.4, 0.03, hot, 0.44), 0, 3.6), flange(V(0, 0.8, 0), V(0, -1, 0), 0.2), cyl(0.2, 0.45, 0.8, steel), legs(0.95, 2.7, 4), ring(0.95, 0.05, iron, 2.6)),
  drum_boot: () => lyingDrum(ves, { win: [-1.1, 1.1, 1.8] }, pool(0.8, 3.4, 1.6, 0.15, crude, -0.45), pool(0.8, 3.4, 1.6, -0.45), at(vessel(0.32, 0.5, 0.95, ves, { heads: [true, false] }), 0.3, 0), nozzle(0.3, 0.35, 0, 0, -1, 0, 0.2, 0.09), nozzle(1.6, 1.45, 0, 1, 0, 0, 0.75, 0.12)),
  drum_weir: () => lyingDrum(ves, { win: [-1.25, 1.35, 1.8] }, at(pool(0.8, 2.4, 1.6, 0.2, crude, -0.25), -0.5), at(pool(0.8, 2.4, 1.6, -0.25), -0.5), at(pool(0.8, 0.9, 1.6, -0.2, crude), 1.15), at(pool(0.8, 0.05, 1.6, 0.26, steel), 0.7), nozzle(0.2, 0.85, 0, 0, -1, 0, 0.35), nozzle(1.2, 0.85, 0, 0, -1, 0, 0.35)),
  drum_plates: () => lyingDrum(ves, { win: [-1.2, 1.2, 1.8] }, pool(0.8, 3.4, 1.6, -0.5), range(13, (i) => { const b = box(0.03, 1.05, 1.1, steel, -0.85 + i * 0.14, 1.62); b.rotation.z = -0.45; return b; }), nozzle(0.6, 0.85, 0, 0, -1, 0, 0.35)),
  settler_upright: () => uprightDrum(ves, { win: [1.15, 3.3, 1.95], seams: [] }, liquid(0.8, 1, 1.9, water, 0.4), liquid(0.8, 1.9, 2.75, crude), nozzle(0.75, 2.6, 0, 1, 0, 0), rod(V(-0.75, 2.45, 0), V(-0.2, 2.45, 0), 0.1, steel)),

  // columns
  column_packed: () => column(col, W, packed()),
  column_trays: () => column(col, W, trays()),
  column_structured: () => column(col, W, structured()),
  column_spray: () => column(col, W, liquid(0.7, 0.9, 1.85), [5.3, 4.1].map((y) => group(rod(V(-0.6, y, 0), V(0.6, y, 0), 0.05, steel), [-0.32, 0, 0.32].map((x) => group(cyl(0.05, y - 0.15, y, brass, 0.03, x), cyl(0.24, y - 0.85, y - 0.15, glass, 0.03, x)))))),
  extractor_sieve: () => column(col, W, liquid(0.7, 0.9, 5.2, water), liquid(0.7, 5.2, 5.6, crude), range(9, (i) => tray(0.7, 1.95 + i * 0.4, i % 2 === 1, false)), sparse(0.7, 2, 5.2, 0.035, crude, 0.05)),
  extractor_discs: () => column(col, W, liquid(0.7, 0.9, 5.3, water), cyl(0.05, 1, H + 0.7, steel), range(9, (i) => group(cyl(0.38, 1.95 + i * 0.4, 1.99 + i * 0.4, brass), at(lathe([[0.48, 0], [0.64, 0], [0.64, 0.04], [0.48, 0.04], [0.48, 0]], steel), 0, 2.15 + i * 0.4))), topDrive(H + 0.6, 0.22)),
  still_closed: () => still(undefined),
  still_trays: () => still(W, trays()),
  still_packed: () => still(W, packed()),
  still_structured: () => still(W, structured()),

  // heat equipment
  exchanger_closed: () => shellTube(heat, { win: null }),
  exchanger_fixed: () => shellTube(heat),
  exchanger_u: () => shellTube(heat, { win: [-1.15, 1.45, 2.1], u: true }),
  kettle: () => group(at(lay(vessel(0.95, -0.7, 1.7, heat, { win: [-0.5, 1.4, 1.8], phi: SIDE, heads: [false, true], head: 0.3 })), 0.2, 1.75), at(lay(lathe([[0.5, -1.1], [0.95, -0.5]], heat)), 0, 1.6), at(lay(vessel(0.5, -0.6, 0, heat, { heads: [true, false], head: 0.2 })), -1.15, 1.35), at(lay(cyl(0.62, -0.1, 0.05, steel)), -1.12, 1.35),
    at(lay(group(bundle(0.42, -1.1, 1.0, 0.18, 0.055))), 0, 1.4), at(pool(0.95, 2.1, 0, 0.1, water), 0.45, 1.75), box(0.05, 1.05, 1.6, steel, 1.3, 1.45), [0.1, 1].map((x) => nozzle(x, 2.6, 0, 0, 1, 0, 0.45, 0.16)), nozzle(-1.45, 1.8, 0, 0, 1, 0, 0.35), nozzle(-1.45, 0.9, 0, 0, -1, 0, 0.35), nozzle(1.6, 0.85, 0, 0, -1, 0, 0.35), at(group(saddles(0.95, 1.75, [-0.15, 1.35])), 0.2, 0)),
  plate_exchanger: () => group(base(3, 1.4), box(0.16, 2.6, 1.3, heat, -1, 1.46), box(0.16, 2.5, 1.3, heat, 0.55, 1.45), range(26, (i) => box(0.03, 2.2, 1.12, i % 2 ? steel : copper, -0.86 + i * 0.053, 1.45)), rod(V(-1, 2.82, 0), V(1.35, 2.82, 0), 0.07, steel), rod(V(-1, 0.3, 0), V(1.35, 0.3, 0), 0.05, steel), box(0.12, 2.75, 0.24, iron, 1.35, 1.5),
    [0.62, -0.62].map((z) => [0.6, 1.45, 2.3].map((y) => rod(V(-1.15, y, z), V(0.95, y, z), 0.035, iron, 0.035, 8))), [0.35, -0.35].map((z) => [0.75, 2.2].map((y) => nozzle(-1.05, y, z, -1, 0, 0, 0.45, 0.14)))),
  double_pipe: () => group(base(3.6, 1), [-1, 1].map((x) => box(0.1, 2.6, 0.3, iron, x, 1.4, -0.35)), [0.7, 1.9].map((y) => group(at(lay(wall(0.3, -1.5, 1.5, heat, y > 1 ? 2 : 0, SIDE)), 0, y), rod(V(-2, y, 0), V(1.7, y, 0), 0.15, copper), [-1.5, 1.5].map((x) => rod(V(x - 0.05, y, 0), V(x + 0.05, y, 0), 0.36, steel)))), uPipe(0.7, 1.9, 1.65, 0.15, copper), rod(V(1.15, 0.95, 0), V(1.15, 1.65, 0), 0.12, steel), flange(V(-2, 0.7, 0), V(-1, 0, 0), 0.15), flange(V(-2, 1.9, 0), V(-1, 0, 0), 0.15), nozzle(-1.2, 2.15, 0, 0, 1, 0, 0.4), nozzle(-1.2, 0.5, 0, 0, 0, 1, 0.55)),
  spiral_exchanger: () => { const sp = (o, m) => new THREE.Mesh(new THREE.ExtrudeGeometry(new THREE.Shape([...range(200, (_, f) => { const a = f * 5 * 2 * PI + o, r = 0.25 + f * 0.92; return new THREE.Vector2(r * Math.cos(a), r * Math.sin(a)); }), ...range(200, (_, q) => { const f = 1 - q, a = f * 5 * 2 * PI + o, r = 0.29 + f * 0.92; return new THREE.Vector2(r * Math.cos(a), r * Math.sin(a)); })]), { depth: 1, bevelEnabled: false }), m);
    return group(at(turn(wall(1.3, -0.55, 0.55, heat, 0, 0, 0.06), PI / 2), 0, 1.75), at(group(sp(0, copper), sp(PI, steel)), 0, 1.75, -0.5), at(turn(cyl(1.28, -0.02, 0.02, heat), PI / 2), 0, 1.75, -0.53), rod(V(0, 1.75, 0.3), V(0, 1.75, 0.95), 0.18, steel), flange(V(0, 1.75, 0.95), V(0, 0, 1), 0.18), nozzle(0, 3, 0, 0, 1, 0, 0.45, 0.16), nozzle(1.25, 1.75, 0, 1, 0, 0, 0.45, 0.16), saddles(1.3, 1.75, [0]).map((s) => turn(s, 0, PI / 2)), base(2.2, 1.3, 0, 0, 0.08)); },
  air_cooler: () => airCooler,
  air_cooler_induced: () => airCoolerInduced,
  filter_press: () => filterPress,
  filter_drum: () => drumFilter,
  fired_heater: () => group(range(4, (i) => box(0.12, 0.7, 0.12, iron, i % 2 ? 0.95 : -0.95, 0.35, i < 2 ? 0.7 : -0.7)), box(2.3, 0.12, 1.8, heat, 0, 0.75), box(2.3, 2.2, 0.1, heat, 0, 1.9, -0.85), box(0.1, 2.2, 1.8, heat, -1.1, 1.9), box(0.1, 2.2, 1.8, heat, 1.1, 1.9), box(0.3, 2.2, 0.1, heat, -1, 1.9, 0.85), box(0.3, 2.2, 0.1, heat, 1, 1.9, 0.85), box(1.8, 0.25, 0.1, heat, 0, 2.88, 0.85), box(2.1, 2.1, 0.04, paint("#d9c7a8"), 0, 1.9, -0.78),
    range(8, (i) => rod(V(-0.92, 1.1 + i * 0.23, -0.4), V(0.92, 1.1 + i * 0.23, -0.4), 0.06, copper)), range(7, (i) => at(turn(new THREE.Mesh(new THREE.TorusGeometry(0.115, 0.06, 10, 20, PI), copper), 0, 0, i % 2 ? -PI / 2 : PI / 2), i % 2 ? 0.92 : -0.92, 1.215 + i * 0.23, -0.4)), [-0.5, 0, 0.5].map((x) => group(cyl(0.12, 0.8, 0.92, iron, 0.12, x, 0.1), at(lathe([[0, 0], [0.13, 0.1], [0.15, 0.25], [0.08, 0.6], [0, 0.95]], flame), x, 0.9, 0.1))),
    at(turn(new THREE.Mesh(new THREE.CylinderGeometry(0.55, 1.62, 0.7, 4, 1), heat), 0, PI / 4, 0), 0, 3.35), box(0.8, 0.6, 0.8, heat, 0, 3.9), cyl(0.3, 4.1, 5.9, steel), ring(0.31, 0.03, iron, 5.8), nozzle(1.05, 2.71, -0.4, 1, 0, 0, 0.5, 0.09), nozzle(1.05, 1.1, -0.4, 1, 0, 0, 0.5, 0.09)),
  electric_heater: () => group(drum(0.5, 2.8, 1.3, heat, { win: [-1.1, 1.1, 2.1], heads: [false, true] }), saddles(0.5, 1.3, [-0.85, 0.95]), range(7, (i) => { const a = i * 2 * PI / 6, r = i < 6 ? 0.27 : 0; return rod(V(-1.5, 1.3 + r * Math.sin(a), r * Math.cos(a)), V(1.25, 1.3 + r * Math.sin(a), r * Math.cos(a)), 0.045, hot, 0.045, 14); }), [-0.6, 0.2, 1].map((x) => rod(V(x, 1.3, 0), V(x + 0.03, 1.3, 0), 0.38, steel)), rod(V(-1.5, 1.3, 0), V(-1.4, 1.3, 0), 0.68, steel), rod(V(-1.62, 1.3, 0), V(-1.52, 1.3, 0), 0.68, iron), box(0.6, 0.95, 0.95, motorBlue, -1.95, 1.3), box(0.02, 0.4, 0.4, yellow, -1.95, 1.3, 0.48), pipe([[-1.95, 0.85, 0], [-1.95, 0.05, 0]], 0.06, dark), nozzle(-1.1, 1.75, 0, 0, 1, 0, 0.4), nozzle(1.1, 1.75, 0, 0, 1, 0, 0.4)),

  // valves
  valve_control: () => group(valveBody(rot), bonnet(rot, 1.4, 1.85), box(0.07, 0.75, 0.12, iron, -0.24, 2.15), box(0.07, 0.75, 0.12, iron, 0.24, 2.15), cyl(0.05, 1.8, 2.6, steel), at(lathe([[0.1, 0], [0.45, 0.02], [0.75, 0.2], [0.8, 0.22], [0.8, 0.27], [0.72, 0.32], [0.4, 0.52], [0, 0.56]], rot), 0, 2.5), box(0.3, 0.4, 0.3, motorBlue, 0.52, 2.1), rod(V(0.67, 2.1, 0.1), V(0.67, 2.1, 0.17), 0.1, white), pipe([[0.52, 2.3, 0], [0.52, 2.9, 0], [0.3, 2.95, 0]], 0.02, copper)),
  valve_gate: () => group(valveBody(rot), at(lathe([[0.5, 0], [0.5, 0.5], [0.42, 0.75], [0.3, 0.85]], rot), 0, 0.95), bonnet(rot, 1.75, 2.15), cyl(0.05, 2.1, 3.25, steel), box(0.08, 0.6, 0.14, rot, -0.24, 2.4), box(0.08, 0.6, 0.14, rot, 0.24, 2.4), box(0.6, 0.1, 0.2, rot, 0, 2.72), handwheel(2.86, 0.52)),
  valve_globe: () => group(at(lay(lathe([[0.34, -1], [0.34, -0.7], [0.68, -0.25], [0.74, 0], [0.68, 0.25], [0.34, 0.7], [0.34, 1]], rot)), 0, 0.95), flange(V(-0.95, 0.95, 0), V(-1, 0, 0), 0.38), flange(V(0.95, 0.95, 0), V(1, 0, 0), 0.38), rod(V(-1.6, 0.95, 0), V(-1, 0.95, 0), 0.33, steel), rod(V(1, 0.95, 0), V(1.6, 0.95, 0), 0.33, steel), bonnet(rot, 1.6, 2.05), cyl(0.05, 2, 2.75, steel), handwheel(2.6, 0.48)),
  valve_ball: () => group(at(lay(wall(0.62, -0.62, 0.62, rot, 1.9, SIDE, 0.09)), 0, 0.95), ball(0.5, steel, 0, 0.95), [-1, 1].map((s) => group(at(lay(lathe(s < 0 ? [[0.34, -1], [0.34, -0.8], [0.62, -0.62]] : [[0.62, 0.62], [0.34, 0.8], [0.34, 1]], rot)), 0, 0.95), flange(V(s * 0.95, 0.95, 0), V(s, 0, 0), 0.38), rod(V(s, 0.95, 0), V(s * 1.6, 0.95, 0), 0.33, steel))), cyl(0.18, 1.5, 1.72, rot), cyl(0.08, 1.7, 1.9, steel), box(1.5, 0.07, 0.17, yellow, 0.55, 1.9)),
  valve_butterfly: () => group(at(lay(wall(0.85, -0.17, 0.17, rot, 0, 0, 0.17)), 0, 1.15), at(turn(group(at(turn(new THREE.Mesh(new THREE.SphereGeometry(0.68, 40, 24).scale(1, 0.09, 1), steel), 0, 0, PI / 2), 0, 0, 0)), 0, 0.75, 0), 0, 1.15), cyl(0.06, 0.4, 2.3, steel), cyl(0.17, 1.95, 2.2, rot), box(0.5, 0.3, 0.42, motorBlue, 0.1, 2.35), rod(V(0.1, 2.35, 0.2), V(0.1, 2.35, 0.5), 0.05, steel), at(turn(group(handwheel(0, 0.36)), PI / 2), 0.1, 2.35, 0.52),
    at(lay(group(lathe([[0.62, -1.3], [0.62, -0.42], [0.86, -0.42], [0.86, -0.3], [0.62, -0.3]], steel))), 0, 1.15), range(8, (i) => { const a = i * PI / 4 + 0.39; return rod(V(-0.45, 1.15 + 0.78 * Math.sin(a), 0.78 * Math.cos(a)), V(0.32, 1.15 + 0.78 * Math.sin(a), 0.78 * Math.cos(a)), 0.045, iron, 0.045, 8); }), box(0.3, 0.35, 0.7, iron, -0.8, 0.27), base(1.6, 1, -0.4, 0, 0.1)),
  valve_check: () => group(at(lay(wall(0.6, -0.65, 0.65, rot, 2, SIDE, 0.09)), 0, 0.95), [-1, 1].map((s) => group(at(lay(lathe(s < 0 ? [[0.34, -1], [0.34, -0.8], [0.6, -0.65]] : [[0.6, 0.65], [0.34, 0.8], [0.34, 1]], rot)), 0, 0.95), flange(V(s * 0.95, 0.95, 0), V(s, 0, 0), 0.38), rod(V(s, 0.95, 0), V(s * 1.6, 0.95, 0), 0.33, steel))), at(turn(group(rod(V(-0.05, -0.42, 0), V(0.05, -0.42, 0), 0.4, brass), box(0.07, 0.45, 0.12, steel, 0.08, -0.2)), 0, 0, 0.55), -0.25, 1.4), rod(V(-0.25, 1.4, -0.3), V(-0.25, 1.4, 0.3), 0.05, steel), cyl(0.45, 1.5, 1.62, rot), cyl(0.5, 1.62, 1.72, rot), range(8, (i) => cyl(0.04, 1.6, 1.78, iron, 0.04, 0.42 * Math.cos(i * PI / 4), 0.42 * Math.sin(i * PI / 4)))),

  // pumps
  pump_centrifugal: () => group(base(3.4, 1.4, 0.55), volute(0.68, 0.4, rot, 1.1, -0.55), nozzle(-0.65, 1.1, 0, -1, 0, 0, 0.5, 0.24), pedestal(-0.35, 1.1, 0.24, rot, 0.75), coupling(0.62, 1.1), at(motor(0.44, 1.15), 0.95, 1.1), box(1.1, 0.5, 0.8, iron, 1.5, 0.4)),
  pump_gear: () => { const gear = (y, a) => at(turn(group(rod(V(-0.25, 0, 0), V(0.25, 0, 0), 0.34, brass), range(12, (i) => turn(group(box(0.5, 0.17, 0.11, brass, 0, 0.4)), i * PI / 6 + a, 0, 0)), rod(V(-0.4, 0, 0), V(0.4, 0, 0), 0.09, steel)), 0, PI / 2, 0), 0, y, 0.15);
    return group(base(2.6, 1.8), box(1.35, 1.95, 0.12, rot, 0, 1.45, -0.2), box(0.13, 1.95, 0.75, rot, -0.62, 1.45, 0.1), box(0.13, 1.95, 0.75, rot, 0.62, 1.45, 0.1), box(1.35, 0.13, 0.75, rot, 0, 2.38, 0.1), box(1.35, 0.13, 0.75, rot, 0, 0.52, 0.1), gear(1.84, 0), gear(1.06, PI / 12), box(0.7, 0.4, 0.8, iron, 0, 0.33, 0), nozzle(-0.6, 1.45, 0.15, -1, 0, 0, 0.5, 0.2), nozzle(0.6, 1.45, 0.15, 1, 0, 0, 0.5, 0.2), at(turn(motor(0.4, 0.9), 0, PI / 2, 0), 0, 1.06, -0.55)); },
  pump_piston: () => group(base(3.8, 1.4), box(1.2, 1.1, 1, rot, 0.75, 0.75), cyl(0.12, 1.3, 1.45, dark, 0.12, 0.75), at(turn(flywheel(0, 0, 0.62), 0, -PI / 2, 0), 0.75, 0.95, 0.35), at(lay(wall(0.36, -0.7, 0.55, rot, 2.2, SIDE)), -0.75, 0.95), rod(V(-1, 0.95, 0), V(-0.75, 0.95, 0), 0.32, brass), rod(V(-0.75, 0.95, 0), V(0.3, 0.95, 0), 0.08, steel), rod(V(-1.5, 0.95, 0), V(-1.42, 0.95, 0), 0.46, steel), box(0.5, 0.75, 0.6, rot, -1.7, 0.95), nozzle(-1.7, 1.25, 0, 0, 1, 0, 0.5, 0.15), nozzle(-1.9, 0.8, 0, -1, 0, 0, 0.4, 0.15), box(0.3, 0.5, 0.5, iron, -0.9, 0.35)),
  pump_diaphragm: () => group(range(4, (i) => box(0.1, 0.5, 0.1, iron, i % 2 ? 0.55 : -0.55, 0.25, i < 2 ? 0.3 : -0.3)), [-1, 1].map((s) => group(at(lay(lathe(s < 0 ? [[0, -0.8], [0.4, -0.76], [0.72, -0.5], [0.72, -0.4]] : [[0.72, 0.4], [0.72, 0.5], [0.4, 0.76], [0, 0.8]], rot)), 0, 1.35), rod(V(s * 0.32, 1.35, 0), V(s * 0.4, 1.35, 0), 0.8, steel), range(10, (i) => rod(V(s * 0.28, 1.35 + 0.75 * Math.sin(i * PI / 5), 0.75 * Math.cos(i * PI / 5)), V(s * 0.52, 1.35 + 0.75 * Math.sin(i * PI / 5), 0.75 * Math.cos(i * PI / 5)), 0.04, iron, 0.04, 6)), pipe([[s * 0.62, 1.9, 0], [s * 0.62, 2.4, 0], [0, 2.4, 0]], 0.15, rot), pipe([[s * 0.62, 0.8, 0], [s * 0.62, 0.32, 0], [0, 0.32, 0]], 0.15, rot))), box(0.62, 1.1, 0.8, iron, 0, 1.35), nozzle(0, 2.4, 0, 0, 0, 1, 0.45, 0.15), nozzle(0, 0.32, 0, 0, 0, 1, 0.6, 0.15), rod(V(0, 1.4, 0.4), V(0, 1.4, 0.6), 0.08, brass)),
  pump_screw: () => group(base(4.2, 1.5, 0.5), trough(-1.4, 0.7, 1, 0.42, 0.62, rot), screws(-1.3, 0.6, 1, 0.31), nozzle(-1.4, 1, -0.2, -1, 0, 0, 0.45, 0.2), nozzle(0.35, 1.45, -0.35, 0, 1, 0, 0.45, 0.16), coupling(0.95, 1), at(motor(0.42, 1.05), 1.25, 1), box(1, 0.45, 0.7, iron, 1.75, 0.38)),
  pump_inline: () => group(base(1.5, 1.1), box(0.7, 0.3, 0.6, iron, 0, 0.3), cyl(0.62, 0.45, 1.1, rot, 0.55), ring(0.62, 0.04, rot, 0.8), rod(V(-1.2, 0.78, 0), V(1.2, 0.78, 0), 0.24, rot), flange(V(-1.2, 0.78, 0), V(-1, 0, 0), 0.24), flange(V(1.2, 0.78, 0), V(1, 0, 0), 0.24), cyl(0.66, 1.1, 1.2, steel), cyl(0.36, 1.2, 1.75, rot, 0.44), box(0.36, 0.36, 0.95, dark, 0, 1.46), cyl(0.5, 1.75, 1.83, rot), at(turn(motor(0.44, 1.2), 0, 0, PI / 2), 0, 1.86)),

  // compressors
  compressor_centrifugal: () => group(base(4, 1.8, 0.5), volute(0.95, 0.5, rot, 1.35, -0.6), at(lay(lathe([[0.32, -0.5], [0.32, -0.3], [0.62, 0]], rot)), -0.85, 1.35), nozzle(-1.2, 1.35, 0, -1, 0, 0, 0.3, 0.32), pedestal(-0.3, 1.35, 0.3, iron, 0.9), coupling(0.85, 1.35, 0.18), at(motor(0.55, 1.25), 1.2, 1.35), box(1.2, 0.65, 1, iron, 1.8, 0.45)),
  compressor_axial: () => group(base(4.6, 1.8), casing(1, 0.62, -1.4, 1.3, 1.35, rot), at(lay(cyl(0.34, -1.3, 1.2, iron, 0.42)), 0, 1.35), range(9, (i) => blades(0.9 - i * 0.042, -1.2 + i * 0.29, 1.35, 26)), rod(V(-2, 1.35, 0), V(2.1, 1.35, 0), 0.1, steel), at(lay(lathe([[0.95, -2], [0.98, -1.5]], rot)), 0, 1.35), nozzle(1.05, 1.95, -0.2, 0, 1, 0, 0.45, 0.24)),
  compressor_reciprocating: () => group(base(3.4, 4.1, 0.4), cylinderBlock(rot, [-1, 1]), flywheel(0.95, 1), at(motor(0.4, 0.8), 1.35, 1), box(0.8, 0.5, 0.7, iron, 1.75, 0.32), box(0.5, 0.4, 0.5, iron, 0, 0.3, 1.4), box(0.5, 0.4, 0.5, iron, 0, 0.3, -1.4)),
  compressor_screw: () => group(base(4.4, 1.9, 0.5), trough(-1.5, 0.75, 1.1, 0.52, 0.78, rot), screws(-1.38, 0.62, 1.1, 0.4, steel), nozzle(-1.1, 1.65, -0.4, 0, 1, 0, 0.45, 0.24), nozzle(0.7, 1.1, -0.45, 1, 0, 0, 0.35, 0.15), coupling(1.05, 1.1), at(motor(0.5, 1.1), 1.35, 1.1), box(1, 0.5, 0.9, iron, 1.9, 0.38)),
  compressor_barrel: () => group(base(4.8, 1.9, 0.5), casing(0.92, 0.8, -1.5, 0.9, 1.35, rot), at(lay(cyl(0.16, -1.8, 1.2, steel)), 0, 1.35), range(5, (i) => wheel(0.72 - i * 0.05, -1.15 + i * 0.44, 1.35, i % 2 ? steel : brass)), nozzle(-1.15, 2.15, -0.25, 0, 1, 0, 0.45, 0.24), nozzle(0.6, 2, -0.25, 0, 1, 0, 0.55, 0.17), coupling(1.35, 1.35, 0.17), at(motor(0.52, 1.15), 1.7, 1.35), box(1.1, 0.65, 0.95, iron, 2.25, 0.45)),
  blower: () => group(base(3.4, 1.8, 0.4), volute(1, 0.62, rot, 1.4, -0.4), box(0.62, 0.62, 0.62, rot, -0.4, 2.65, -0.86), box(0.8, 0.07, 0.8, steel, -0.4, 2.98, -0.86), at(lay(lathe([[0.62, -0.28], [0.45, -0.12], [0.45, 0]], steel)), -0.72, 1.4), at(lay(cyl(0.44, -0.02, 0.02, dark)), -0.8, 1.4), range(3, (i) => at(lay(ring(0.14 + i * 0.14, 0.012, steel)), -0.86, 1.4)), at(motor(0.46, 1), 0.35, 1.4), box(0.95, 0.85, 0.8, iron, 0.85, 0.52), box(0.9, 0.35, 1.2, iron, -0.4, 0.3)),
  compressor_two_stage: () => stageTrain(2),
  compressor_three_stage: () => stageTrain(3),

  // expanders
  turbine: () => group(base(4.4, 2, 0), casing(0.55, 1.1, -1.2, 1.1, 1.5, rot), at(lay(cyl(0.3, -1.1, 1, iron)), 0, 1.5), range(8, (i) => blades(0.52 + i * 0.066, -1 + i * 0.27, 1.5, 24)), rod(V(-1.9, 1.5, 0), V(1.9, 1.5, 0), 0.1, steel), nozzle(-0.95, 1.95, -0.2, 0, 1, 0, 0.75, 0.17), nozzle(0.8, 2.35, -0.35, 0, 1, 0, 0.4, 0.36), pedestal(-2, 1.5, 0.22, iron, 0.5), pedestal(1.45, 1.5, 0.22, iron, 0.5)),
  turbine_generator: () => group(base(5.6, 2, 0.4), casing(0.5, 0.95, -2.1, -0.1, 1.4, rot), at(lay(cyl(0.28, -2, -0.2, iron)), 0, 1.4), range(6, (i) => blades(0.48 + i * 0.07, -1.85 + i * 0.3, 1.4, 22)), nozzle(-1.9, 1.85, -0.2, 0, 1, 0, 0.65, 0.16), nozzle(-0.4, 2.1, -0.3, 0, 1, 0, 0.45, 0.3), coupling(0.35, 1.4, 0.2), rod(V(0.7, 1.4, 0), V(2.7, 1.4, 0), 0.78, motorBlue), rod(V(0.62, 1.4, 0), V(0.74, 1.4, 0), 0.84, motorBlue), rod(V(2.66, 1.4, 0), V(2.78, 1.4, 0), 0.84, motorBlue), range(13, (i) => rod(V(0.88 + i * 0.14, 1.4, 0), V(0.9 + i * 0.14, 1.4, 0), 0.82, motorBlue)), box(2, 0.62, 1.2, iron, 1.7, 0.42), box(0.9, 0.35, 0.7, motorBlue, 1.7, 2.3), box(0.02, 0.2, 0.3, yellow, 1.7, 2.3, 0.36)),
  turbine_radial: () => group(base(3.2, 1.9, 0.2), at(lay(wall(1.02, -0.28, 0.28, rot, 0, 0, 0.36)), -0.5, 1.45), at(turn(new THREE.Mesh(new THREE.TorusGeometry(0.98, 0.27, 24, 72), rot), 0, PI / 2), -0.5, 1.45), wheel(0.66, -0.6, 1.45, brass), rod(V(-0.95, 1.45, 0), V(-0.6, 1.45, 0), 0.14, steel, 0.16), rod(V(-0.5, 2.2, -0.98), V(-0.5, 2.75, -0.98), 0.24, rot), rod(V(-0.5, 1.45, -0.98), V(-0.5, 2.3, -0.98), 0.25, rot), flange(V(-0.5, 2.75, -0.98), V(0, 1, 0), 0.24), pedestal(-0.2, 1.45, 0.34, iron, 1.1), rod(V(0.9, 1.45, 0), V(1.7, 1.45, 0), 0.13, steel), rod(V(1.35, 1.45, 0), V(1.5, 1.45, 0), 0.3, iron), box(0.7, 0.4, 1.1, iron, -0.5, 0.3)),

  // pipes
  pipe_flanged: () => group([-1.3, 1.3].map((x) => group(base(0.5, 0.8, x), box(0.14, 0.75, 0.4, iron, x, 0.45))), rod(V(-2.1, 1.1, 0), V(2.1, 1.1, 0), 0.34, mix), [-0.7, 0.7].map((x) => group(flange(V(x, 1.1, 0), V(1, 0, 0), 0.34, steel, 0.12), flange(V(x, 1.1, 0), V(-1, 0, 0), 0.34, steel, 0.12))), flange(V(-2.1, 1.1, 0), V(-1, 0, 0), 0.34), flange(V(2.1, 1.1, 0), V(1, 0, 0), 0.34)),
  pipe_insulated: () => group([-1.3, 1.3].map((x) => group(base(0.5, 0.8, x), box(0.14, 0.6, 0.5, iron, x, 0.4))), rod(V(-2.3, 1.2, 0), V(2.3, 1.2, 0), 0.26, copper), at(lay(wall(0.54, -1.75, 1.75, paint("#efe4c2"), 1.8, SIDE, 0.27)), 0, 1.2), at(lay(wall(0.57, -1.75, 0.2, steel, 0, 0, 0.03)), 0, 1.2), at(lay(wall(0.57, 0.2, 1.75, steel, 2, SIDE, 0.03)), 0, 1.2), [-1.2, -0.6, 0].map((x) => at(lay(ring(0.58, 0.015, iron)), x, 1.2)), flange(V(-2.3, 1.2, 0), V(-1, 0, 0), 0.26), flange(V(2.3, 1.2, 0), V(1, 0, 0), 0.26)),
  pipe_loop: () => group(pipe([[-2.3, 1.1, 0.5], [-0.8, 1.1, 0.5], [-0.8, 1.1, -1.5], [0.8, 1.1, -1.5], [0.8, 1.1, 0.5], [2.3, 1.1, 0.5]], 0.23, mix, 0.55), flange(V(-2.3, 1.1, 0.5), V(-1, 0, 0), 0.23), flange(V(2.3, 1.1, 0.5), V(1, 0, 0), 0.23), [[-1.7, 0.5], [1.7, 0.5], [0, -1.5]].map(([x, z]) => group(base(0.5, 0.6, x, z), box(0.13, 0.75, 0.3, iron, x, 0.45, z), box(0.4, 0.06, 0.5, iron, x, 0.84, z)))),

  // reactors
  reactor_vessel: () => reactorShell(undefined, manway(0.88 * Math.sin(0.75), 2.5, 0.88 * Math.cos(0.75), Math.sin(0.75), 0, Math.cos(0.75), 0.3), nozzle(-0.9, 3.4, 0, -1, 0, 0), nozzle(0.9, 1.4, 0, 1, 0, 0)),
  reactor_jacketed: () => reactorShell(undefined, jacket(0.95, 1.25, 3.3, paint("#3f86b8")), nozzle(-0.4, 4.25, 0.2, -0.2, 1, 0, 0.3, 0.09)),
  reactor_fixed_bed: () => reactorShell(RW, grid(0.95, 1.5), fill(0.95, 1.53, 3.25, "balls", 0.065, catalyst), cyl(0.05, 3.55, 3.6, steel, 0.6)),
  reactor_multi_bed: () => group(vessel(0.85, 1.05, 5.3, rea, { win: [1.25, 5.1, 1.95] }), legs(0.75, 1.2), range(3, (i) => { const y = 1.45 + i * 1.25; return [grid(0.85, y), fill(0.85, y + 0.03, y + 0.8, "balls", 0.06, catalyst), i < 2 && rod(V(-0.8, y + 1.02, 0), V(0.6, y + 1.02, 0), 0.05, steel), i < 2 && nozzle(-0.8, y + 1.02, 0, -1, 0, 0, 0.45, 0.1)]; }), nozzle(0, 5.65, 0, 0, 1, 0, 0.4, 0.15), nozzle(0, 0.68, 0, 0, -1, 0, 0.35, 0.15), platform(0.85, 4.9, 0.4, -2.9, 0), ladder(0.85, 0.1, 5.3, -0.95)),
  reactor_multitubular: () => reactorShell(RW, bundle(0.86, 1.45, 3.5, 0.2, 0.068, copper), cyl(0.88, 1.42, 1.48, steel), cyl(0.88, 3.47, 3.53, steel), nozzle(-0.9, 3.2, 0, -1, 0, 0), nozzle(0.9, 1.75, 0, 1, 0, 0)),
  reactor_fluidised: () => group(vessel(0.75, 1.1, 3.1, rea, { win: [1.3, 2.95, 1.95], heads: [true, false] }), at(lathe([[0.75, 0], [1.1, 0.5]], rea), 0, 3.1), vessel(1.1, 3.6, 4.4, rea, { heads: [false, true] }), ring(1.1, 0.03, rea, 3.6), legs(0.68, 1.2), grid(0.75, 1.4), fill(0.75, 1.45, 2.1, "balls", 0.045, paint("#d9a35c")), sparse(0.75, 2.05, 3, 0.045, paint("#d9a35c"), 0.18), nozzle(0, 4.9, 0, 0, 1, 0, 0.4, 0.16), nozzle(0, 0.78, 0, 0, -1, 0, 0.35, 0.16), nozzle(0.7, 1.75, 0, 1, 0, 0, 0.45, 0.1)),
  bubble_column: () => group(vessel(0.72, 1.05, 4.9, rea, { win: [1.25, 4.7, 1.95] }), legs(0.62, 1.2), liquid(0.72, 1.05, 4.1, water, 0.33), sparse(0.72, 1.45, 4.05, 0.04, white, 0.1), ring(0.45, 0.04, steel, 1.35), rod(V(-0.7, 1.35, 0), V(0.45, 1.35, 0), 0.04, steel), nozzle(-0.68, 1.35, 0, -1, 0, 0, 0.45, 0.09), nozzle(0, 5.2, 0, 0, 1, 0, 0.4), nozzle(0, 0.75, 0, 0, -1, 0, 0.35), nozzle(0.68, 4, 0, 1, 0, 0, 0.45, 0.11)),
  cstr_closed: () => stirred(rea),
  cstr_jacketed: () => group(vessel(0.95, 1, 2.8, rea, { win: [1.2, 2.6, 1.95] }), wall(1.12, 1.05, 2.35, paint("#3f86b8"), 1.95), [1.05, 2.35].map((y) => ring(1.03, 0.1, paint("#3f86b8"), y)), legs(0.82, 1.15), liquid(0.95, 1, 2.2, water, 0.47), cyl(0.05, 0.95, 3.4, steel), impeller(1.45, 0.6), topDrive(3.2, 0.27), nozzle(-0.55, 3.1, 0, -0.2, 1, 0, 0.35, 0.11), nozzle(0.55, 3.1, 0, 0.2, 1, 0, 0.35, 0.11), nozzle(0, 0.58, 0, 0, -1, 0, 0.28, 0.12), nozzle(1.08, 1.2, -0.1, 1, 0, 0, 0.4, 0.09), nozzle(-1.08, 2.15, 0, -1, 0, 0, 0.4, 0.09)),
  cstr_coil: () => stirred(rea, { extra: group(at(helix(0.74, 1.05, 6, 0.055, copper), 0, 1.05), nozzle(-0.9, 2.45, 0, -1, 0, 0, 0.4, 0.08), nozzle(0.9, 1.15, 0, 1, 0, 0, 0.4, 0.08)) }),
  cstr_open: () => group(cyl(1.35, 0, 0.1, concrete), wall(1.25, 0.1, 0.4, rea), wall(1.25, 0.4, 1.8, rea, 1.7), wall(1.25, 1.8, 2, rea), ring(1.27, 0.05, rea, 2), cyl(1.16, 0.12, 1.57, water), box(2.9, 0.12, 0.45, iron, 0, 2.1), cyl(0.05, 0.5, 2.3, steel), impeller(0.7, 0.7), topDrive(2.16, 0.27), nozzle(-1.2, 1.6, 0, -1, 0, 0, 0.45), nozzle(1.2, 0.4, 0, 1, 0, 0, 0.45)),
  tube_empty: () => tubular(TW, within(1.2, cyl(0.38, -2, 2, water))),
  tube_packed: () => tubular(TW, within(1.2, fill(0.42, -1.9, 1.9, "balls", 0.055, catalyst))),
  tube_bundle: () => tubular(TW, within(1.2, bundle(0.37, -2, 2, 0.15, 0.055)), nozzle(-1.5, 1.55, 0, 0, 1, 0, 0.4), nozzle(1.5, 0.85, 0, 0, 0, 1, 0.65)),
  tube_jacketed: () => group(rod(V(-2.6, 1.2, 0), V(2.6, 1.2, 0), 0.26, rea), at(lay(wall(0.48, -1.9, 1.9, paint("#3f86b8"), 2, SIDE)), 0, 1.2), [-1.9, 1.9].map((x) => rod(V(x - 0.05, 1.2, 0), V(x + 0.05, 1.2, 0), 0.5, steel)), flange(V(-2.6, 1.2, 0), V(-1, 0, 0), 0.26), flange(V(2.6, 1.2, 0), V(1, 0, 0), 0.26), nozzle(-1.6, 1.6, 0, 0, 1, 0, 0.4), nozzle(1.6, 1.6, 0, 0, 1, 0, 0.4), saddles(0.48, 1.2, [-1.2, 1.2])),
  tube_coil: () => lyingCoil(rea),
};
