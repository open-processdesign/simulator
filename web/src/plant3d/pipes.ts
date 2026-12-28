import type { PlantLine } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { halves, type Arrangement } from "./arrange";
import { size, type Placed, type Solid, type Vec3 } from "./model";

/**
 * Pipes between the nozzles (T1546, D949). A pipe leaves its nozzle, goes straight to a neighbour if the way is free, and otherwise up to the
 * level of the pipes, along the free ways around everything that is higher, and down again. Every pipe there has a height of its own where it
 * meets another. The routes show what is connected; they are no piping design, and their lengths are not used anywhere.
 */
export const LEVEL = 4.6, RISE = 0.32, CLEAR = 0.3;
const LEVELS = 24;

export interface Pipe {
  id: string;
  /** Missing for the lines between a unit and its own parts. */
  stream?: string;
  radius: number;
  points: Vec3[];
}

interface Nozzle { at: Vec3; out: Vec3; item: Placed }
interface Box { low: Vec3; high: Vec3; id: string }

const TOP = new Set(["vapor", "gas", "top", "vapour"]);
const LOW = new Set(["liquid", "bottom", "bottoms", "heavy_liquid", "dust", "slurry", "underflow", "solid", "cake", "oversize", "undersize", "concentrate"]);
const UPRIGHT = new Set(["vertical_vessel", "column", "reactor", "tubular_reactor", "bed", "stirred_tank", "evaporator", "crystallizer", "cyclone"]);
const OVERHEAD = new Set(["compressor", "turbine"]);

const boxOf = (p: Placed): Box => {
  const [x, z] = halves(p);
  return { id: p.item.id, low: [p.at[0] - x, 0, p.at[1] - z], high: [p.at[0] + x, p.shape.height, p.at[1] + z] };
};

/** Whether a straight piece along an axis, as thick as `r`, touches the box. */
export const touches = (a: Vec3, b: Vec3, r: number, box: Pick<Box, "low" | "high">) =>
  [0, 1, 2].every((k) => Math.min(a[k], b[k]) - r < box.high[k] && Math.max(a[k], b[k]) + r > box.low[k]);

/** From the item's own directions to those of the ground. */
function outward({ at, turn, shape }: Placed, [x, y, z]: Vec3): Vec3 {
  const c = Math.cos(turn), s = Math.sin(turn), across = z + (shape.lane ?? 0);
  return [at[0] + x * c + across * s, y, at[1] - x * s + across * c];
}

/** Hands out the places of the nozzles; two never share one. */
class Nozzles {
  private used = new Map<string, number>();
  constructor(private boxes: Box[]) {}

  /** Whether another item stands right in front of a nozzle. */
  private blocked({ at, out, item }: Nozzle) {
    const end = at.map((v, k) => v + out[k]) as Vec3;
    return this.boxes.some((b) => b.id !== item.item.id && touches(at, end, 0.1, b));
  }

  take(item: Placed, port: string, inlet: boolean, partner: Placed): Nozzle {
    const { shape, item: { shape: kind }, turn } = item, wide = shape.footprint[0] / 2;
    const dx = partner.at[0] - item.at[0], dz = partner.at[1] - item.at[1], along = dx * Math.cos(turn) - dz * Math.sin(turn);
    let side = Math.abs(along) > 0.5 ? Math.sign(along) : inlet ? -1 : 1;
    const count = (what: string) => { const key = `${item.item.id}|${what}`, n = this.used.get(key) ?? 0; this.used.set(key, n + 1); return n; };
    const nozzle = (at: Vec3, out: Vec3): Nozzle => {
      const from = outward(item, at), to = outward(item, [at[0] + out[0], at[1] + out[1], at[2] + out[2]]);
      return { item, at: from, out: [0, 1, 2].map((k) => Math.round(to[k] - from[k])) as Vec3 };
    };
    const radius = (size(item.item, "diameter") ?? 0) / 2;

    if (kind === "tee") {
      const y = shape.height * 0.8, arm = (size(item.item, "length") ?? 0.9) / 2, faces: [string, Vec3, Vec3][] = [
        [side > 0 ? "+x" : "-x", [side * arm, y, 0], [side, 0, 0]], ["+z", [0, y, arm], [0, 0, 1]], ["-z", [0, y, -arm], [0, 0, -1]], [side > 0 ? "-x" : "+x", [-side * arm, y, 0], [-side, 0, 0]]];
      const open = faces.filter(([name]) => !this.used.has(`${item.item.id}|${name}`));
      const face = open.find(([, at, out]) => !this.blocked(nozzle(at, out))) ?? open[0] ?? faces[0], n = count(face[0]);
      return nozzle([face[1][0], y + n * 0.12, face[1][2]], face[2]);
    }
    if (kind === "terminal") return nozzle([0, shape.height, 0], [0, 1, 0]);
    if (OVERHEAD.has(kind)) {
      const n = count("top");
      return nozzle([(inlet ? -0.36 : -0.16) * wide * 2, shape.height, n > 1 ? (n - 1) * 0.2 : 0], [0, 1, 0]);
    }
    if (kind === "pump") return inlet ? nozzle([-wide, shape.height * 0.55, 0], [-1, 0, 0]) : nozzle([-0.3 * wide * 2, shape.height, 0], [0, 1, 0]);
    if (UPRIGHT.has(kind)) {
      if (TOP.has(port)) return nozzle([0, shape.height, count("top") * radius * 0.5], [0, 1, 0]);
      const high = size(item.item, "height") ?? shape.height * 0.7, base = shape.height - radius * 0.5 - high;
      const share = LOW.has(port) ? 0.06 : port === "reflux" || port === "liquid_in" ? 0.92 : port === "boilup" ? 0.16 : port === "gas_in" ? 0.12 : inlet ? 0.55 : 0.45;
      const n = count(side > 0 ? "+x" : "-x"), z = n % 2 ? Math.ceil(n / 2) * radius * 0.45 : -Math.ceil(n / 2) * radius * 0.45;
      const depth = Math.max(-radius * 0.9, Math.min(radius * 0.9, z));
      return nozzle([side * Math.sqrt(Math.max(radius * radius - depth * depth, 0)), base + high * share + Math.floor(n / 5) * 0.3, depth], [side, 0, 0]);
    }
    // Everything else: the ends, at half height.
    if (kind === "valve" || kind === "pipe") side = this.used.has(`${item.item.id}|${side}`) ? -side : side;
    const n = count(String(side)), reach = n % 2 ? Math.ceil(n / 2) : -Math.ceil(n / 2), z = Math.max(-0.42, Math.min(0.42, reach * 0.22)) * (size(item.item, "diameter") ?? size(item.item, "width") ?? 0.6);
    const y = radius ? shape.height - radius * (kind === "valve" || kind === "pipe" ? 0 : 1.1) : shape.height * 0.45;
    const middle = kind === "valve" ? Math.max(0.9, radius * 1.5) : kind === "pipe" ? Math.max(0.9, radius * 1.5) : y;
    return nozzle([side * wide, middle, z], [side, 0, 0]);
  }
}

/** The point where a pipe stands free of its own item, and the way there. */
function standoff({ at, out, item }: Nozzle, partner: Placed, radius: number, extra: number): Vec3[] {
  const [hx, hz] = halves(item), far = CLEAR + radius + 0.15 + extra;
  if (out[1]) { // up first, then beyond the edge towards the other end
    const y = at[1] + 0.35 + radius + extra, side = Math.sign(partner.at[0] - item.at[0]) || 1;
    return [at, [at[0], y, at[2]], [item.at[0] + side * (hx + far), y, at[2]]];
  }
  if (out[0]) return [at, [item.at[0] + out[0] * (hx + far), at[1], at[2]]];
  return [at, [at[0], at[1], item.at[1] + out[2] * (hz + far)]];
}

/** Way over the ground between two points, around what is higher than the pipes. */
class Ground {
  private step: number;
  private n: [number, number];
  private origin: [number, number];
  private cost: Float32Array;
  private taken: Uint32Array;

  constructor(boxes: Box[], strips: Arrangement["strips"]) {
    const edge = 6, low = [0, 2].map((k) => Math.min(...boxes.map((b) => b.low[k])) - edge), high = [0, 2].map((k) => Math.max(...boxes.map((b) => b.high[k])) + edge);
    const [w, d] = [high[0] - low[0], high[1] - low[1]];
    this.step = Math.max(0.4, Math.sqrt((w * d) / 60000));
    this.origin = [low[0], low[1]];
    this.n = [Math.ceil(w / this.step) + 1, Math.ceil(d / this.step) + 1];
    this.cost = new Float32Array(this.n[0] * this.n[1]).fill(1);
    this.taken = new Uint32Array(this.cost.length);
    for (const { z, half } of strips) this.fill(-Infinity, Infinity, z - half * 0.8, z + half * 0.8, 0.8);
    const grow = CLEAR + this.step / 2;
    for (const { low: a, high: b } of boxes) if (b[1] > LEVEL - CLEAR) this.fill(a[0] - grow, b[0] + grow, a[2] - grow, b[2] + grow, Infinity);
  }

  private fill(x0: number, x1: number, z0: number, z1: number, value: number) {
    const from = (v: number, k: 0 | 1) => Math.max(0, Math.ceil((v - this.origin[k]) / this.step)), to = (v: number, k: 0 | 1) => Math.min(this.n[k] - 1, Math.floor((v - this.origin[k]) / this.step));
    for (let j = from(z0, 1); j <= to(z1, 1); j++) for (let i = from(x0, 0); i <= to(x1, 0); i++) this.cost[j * this.n[0] + i] = value;
  }

  private cell([x, , z]: Vec3) {
    const i = Math.min(this.n[0] - 1, Math.max(0, Math.round((x - this.origin[0]) / this.step))), j = Math.min(this.n[1] - 1, Math.max(0, Math.round((z - this.origin[1]) / this.step)));
    return j * this.n[0] + i;
  }

  /** Corners between two points on the ground, and the height that is still free along them. Null where there is no way. */
  route(a: Vec3, b: Vec3): { corners: [number, number][]; level: number } | null {
    const [nx, nz] = this.n, start = this.cell(a), goal = this.cell(b), gi = goal % nx, gj = Math.floor(goal / nx);
    const best = new Map<number, number>([[start, 0]]), came = new Map<number, number>(), closed = new Set<number>();
    const heap: [number, number][] = [];
    const push = (f: number, c: number) => {
      let k = heap.push([f, c]) - 1;
      while (k > 0) { const up = (k - 1) >> 1; if (heap[up][0] <= heap[k][0]) break; [heap[up], heap[k]] = [heap[k], heap[up]]; k = up; }
    };
    const pop = () => {
      const first = heap[0], last = heap.pop()!;
      if (heap.length) {
        heap[0] = last;
        for (let k = 0; ;) {
          const l = 2 * k + 1, r = l + 1;
          let m = k;
          if (l < heap.length && heap[l][0] < heap[m][0]) m = l;
          if (r < heap.length && heap[r][0] < heap[m][0]) m = r;
          if (m === k) break;
          [heap[m], heap[k]] = [heap[k], heap[m]];
          k = m;
        }
      }
      return first[1];
    };
    push(0, start);
    while (heap.length) {
      const c = pop();
      if (c === goal) break;
      if (closed.has(c)) continue;
      closed.add(c);
      const i = c % nx, j = Math.floor(c / nx), before = came.get(c), way = before === undefined ? 0 : c - before;
      for (const d of [1, -1, nx, -nx]) {
        if ((d === 1 && i === nx - 1) || (d === -1 && i === 0) || (d === nx && j === nz - 1) || (d === -nx && j === 0)) continue;
        const next = c + d, cost = next === goal ? 1 : this.cost[next];
        if (cost === Infinity || closed.has(next)) continue;
        const g = best.get(c)! + cost + (way && d !== way ? 3 : 0);
        if (g >= (best.get(next) ?? Infinity)) continue;
        best.set(next, g);
        came.set(next, c);
        push(g + 0.8 * (Math.abs((next % nx) - gi) + Math.abs(Math.floor(next / nx) - gj)), next);
      }
    }
    if (start !== goal && !came.has(goal)) return null;
    const cells = [goal];
    while (cells[0] !== start) cells.unshift(came.get(cells[0])!);
    const mask = cells.reduce((m, c) => m | this.taken[c], 0);
    let level = 0;
    while (level < LEVELS - 1 && mask & (1 << level)) level++;
    for (const c of cells) this.taken[c] |= 1 << level;

    const at = (c: number): [number, number] => [this.origin[0] + (c % nx) * this.step, this.origin[1] + Math.floor(c / nx) * this.step];
    const corners = cells.filter((c, k) => k === 0 || k === cells.length - 1 || cells[k + 1] - c !== c - cells[k - 1]).map(at);
    // The grid is coarser than the nozzles: the first and the last piece move onto them, less than half a step.
    const align = (list: [number, number][], [x, , z]: Vec3) => {
      if (list.length < 2) { list.splice(0, list.length, [x, z]); return; }
      const alongX = Math.abs(list[1][0] - list[0][0]) > Math.abs(list[1][1] - list[0][1]);
      list[0] = [x, z];
      list[1] = alongX ? [list[1][0], z] : [x, list[1][1]];
    };
    if (corners.length === 1) corners.push([...corners[0]]);
    if (corners.length === 2) { // one straight piece between two points that need not lie on one line
      const [p, q]: [number, number][] = [[a[0], a[2]], [b[0], b[2]]], alongX = Math.abs(p[0] - q[0]) > Math.abs(p[1] - q[1]);
      return { level, corners: alongX ? [p, [(p[0] + q[0]) / 2, p[1]], [(p[0] + q[0]) / 2, q[1]], q] : [p, [p[0], (p[1] + q[1]) / 2], [q[0], (p[1] + q[1]) / 2], q] };
    }
    align(corners, a);
    corners.reverse();
    align(corners, b);
    corners.reverse();
    return { corners, level };
  }
}

/** Without repeated points and without corners on a straight line. */
export function tidy(points: Vec3[]): Vec3[] {
  const out: Vec3[] = [];
  for (const p of points) {
    const last = out[out.length - 1];
    if (last && last.every((v, k) => Math.abs(v - p[k]) < 1e-6)) continue;
    const before = out[out.length - 2];
    if (before && [0, 1, 2].filter((k) => Math.abs(before[k] - last[k]) > 1e-6 || Math.abs(last[k] - p[k]) > 1e-6).length === 1) out.pop();
    out.push(p);
  }
  return out;
}

/** What is connected: the streams, and the lines between a column and its condenser and reboiler. */
function connections(doc: Pick<Flowsheet, "streams">, placed: Placed[], lines: PlantLine[]) {
  const by = new Map(placed.map((p) => [p.item.id, p])), bore = new Map(lines.map((l) => [l.stream, l.diameter.value]));
  const list: { id: string; stream?: string; bore: number; a: Placed; aPort: string; b: Placed; bPort: string }[] = [];
  for (const p of placed) if (p.item.role) {
    const main = by.get(p.item.unit)!, ways = { condenser: [["top", "in"], ["out", "reflux"]], reboiler: [["bottoms", "in"], ["out", "boilup"]], intercooler: [["out", "in"], ["out", "in"]] }[p.item.role];
    list.push({ id: `${p.item.id}/1`, bore: 0.15, a: main, aPort: ways[0][0], b: p, bPort: ways[0][1] }, { id: `${p.item.id}/2`, bore: 0.15, a: p, aPort: ways[1][0], b: main, bPort: ways[1][1] });
  }
  for (const s of doc.streams) {
    const overhead = s.from.port === "distillate" || s.from.port === "top" ? by.get(`${s.from.unit}/condenser`) : undefined;
    const a = overhead ?? by.get(s.from.unit), b = by.get(s.to.unit);
    if (a && b) list.push({ id: s.id, stream: s.id, bore: bore.get(s.id) ?? 0.15, a, aPort: overhead ? "out" : s.from.port, b, bPort: s.to.port });
  }
  return list;
}

export function route({ placed, strips }: Arrangement, doc: Pick<Flowsheet, "streams">, lines: PlantLine[]): Pipe[] {
  if (!placed.length) return [];
  const boxes = placed.map(boxOf), ground = new Ground(boxes, strips), nozzles = new Nozzles(boxes), direct: { points: Vec3[]; radius: number }[] = [];
  const free = (points: Vec3[], radius: number) => points.every((p, k) => {
    if (!k) return true;
    const q = points[k - 1], r = radius + 0.05;
    return !boxes.some((box) => touches(q, p, r, box)) && !direct.some((d) => d.points.some((e, n) => n > 0
      && touches(q, p, r, { low: [0, 1, 2].map((m) => Math.min(d.points[n - 1][m], e[m]) - d.radius) as Vec3, high: [0, 1, 2].map((m) => Math.max(d.points[n - 1][m], e[m]) + d.radius) as Vec3 })));
  });
  return connections(doc, placed, lines).map(({ id, stream, bore, a, aPort, b, bPort }, k) => {
    // A pipe that is wider than its item would hide it, as with a tube of the laboratory.
    const radius = Math.min(bore, 0.6 * Math.min(size(a.item, "diameter") ?? 1, size(b.item, "diameter") ?? 1)) / 2, extra = (k % 4) * 0.16;
    const from = standoff(nozzles.take(a, aPort, false, b), b, radius, extra), to = standoff(nozzles.take(b, bPort, true, a), a, radius, extra).reverse();
    const p = from[from.length - 1], q = to[0];
    const near = Math.abs(p[0] - q[0]) + Math.abs(p[2] - q[2]) < 9;
    const candidates: Vec3[][] = near ? [[p, [p[0], p[1], q[2]], [p[0], q[1], q[2]], q], [p, [p[0], q[1], p[2]], [p[0], q[1], q[2]], q], [p, [q[0], p[1], p[2]], [q[0], p[1], q[2]], q]] : [];
    let middle = candidates.find((way) => free(way, radius));
    if (middle) direct.push({ points: middle, radius });
    else {
      const way = ground.route(p, q);
      const y = LEVEL + (way?.level ?? 0) * RISE;
      middle = way ? [p, ...way.corners.map(([x, z]): Vec3 => [x, y, z]), q] : [p, [p[0], y, p[2]], [q[0], y, p[2]], [q[0], y, q[2]], q];
    }
    return { id, stream, radius, points: tidy([...from.slice(0, -1), ...middle, ...to.slice(1)]) };
  });
}

const AXES = ["x", "y", "z"] as const;
/** Straight pieces with a round corner between them. */
export function pipeSolids({ points, radius }: Pick<Pipe, "points" | "radius">): Solid[] {
  return points.flatMap((p, k): Solid[] => {
    if (!k) return [];
    const q = points[k - 1], axis = [0, 1, 2].reduce((m, n) => (Math.abs(p[n] - q[n]) > Math.abs(p[m] - q[m]) ? n : m), 0), length = Math.abs(p[axis] - q[axis]);
    const piece: Solid = { kind: "cylinder", at: [0, 1, 2].map((n) => (p[n] + q[n]) / 2) as Vec3, size: [radius, radius, length], axis: AXES[axis], tone: "body" };
    return k < points.length - 1 ? [piece, { kind: "dome", at: p, size: [radius, radius], tone: "body" }, { kind: "dome", at: p, size: [radius, radius], flip: true, tone: "body" }] : [piece];
  });
}
