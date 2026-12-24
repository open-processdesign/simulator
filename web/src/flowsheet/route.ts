import { Position, getSmoothStepPath } from "@xyflow/react";
import type { Unit } from "@/opd/types";
import { corners, type Point } from "@/pid/model";
import { SYMBOL_SIZE, symbolDef, symbolHeight, symbolKey } from "./icons";

/** `text` marks the space of a number or name: kept free where possible, while equipment is always kept free. */
export interface Box { left: number; top: number; right: number; bottom: number; text?: boolean }
export interface End extends Point { position: Position }
export interface Route { points: Point[]; label: Point }

/** Clear space beside equipment, and the straight piece at a port. */
const GAP = 14;
/** One corner is worth this much extra pipe. */
const CORNER = 40;
/** Boxes farther than this from both ends are ignored. */
const REACH = 400;
const OUT: Record<Position, Point> = {
  [Position.Left]: { x: -1, y: 0 }, [Position.Right]: { x: 1, y: 0 }, [Position.Top]: { x: 0, y: -1 }, [Position.Bottom]: { x: 0, y: 1 },
};

/** The space of a unit that no pipe should cross: its symbol, its number and its name. */
export function boxesOf(unit: Pick<Unit, "id" | "type" | "label">, key: string | undefined, at: Point): Box[] {
  const symbol = key ? symbolDef(key) : undefined;
  const height = symbolHeight(key ?? unit.type), left = at.x + 16, right = left + SYMBOL_SIZE;
  const tag = Math.max(unit.id.length * 7 + 24, Math.min(96, (unit.label?.length ?? 0) * 6));
  const name = unit.label ? 14 * Math.ceil((unit.label.length * 6) / 96) : 0;
  // Same rule as in UnitNode: the number stands beside a symbol that has a pipe at its bottom.
  if (Object.values(symbol?.ports ?? {}).some(([side]) => side === "bottom"))
    return [{ left, right, top: at.y, bottom: at.y + height }, { left: right, right: at.x + 76 + tag, top: at.y + height - 16, bottom: at.y + height + 2 + name, text: true }];
  return [{ left, right, top: at.y, bottom: at.y + height }, { left: at.x + 48 - tag / 2, right: at.x + 48 + tag / 2, top: at.y + height, bottom: at.y + height + 20 + name, text: true }];
}

export const boxesOfUnits = (units: Unit[], place: (id: string) => Point, symbol: (id: string) => string | undefined) =>
  units.flatMap((u) => boxesOf(u, symbolKey(u, undefined, symbol(u.id)), place(u.id)));

/** Whether a straight piece runs through the inside of a box; touching its edge is allowed. */
function crosses(a: Point, b: Point, { left, top, right, bottom }: Box): boolean {
  return Math.max(a.x, b.x) > left + 1 && Math.min(a.x, b.x) < right - 1 && Math.max(a.y, b.y) > top + 1 && Math.min(a.y, b.y) < bottom - 1;
}
export const blocked = (points: Point[], boxes: Box[]) => points.slice(1).some((b, k) => boxes.some((box) => crosses(points[k], b, box)));

const unique = (values: number[]) => [...new Set(values.map((v) => Math.round(v * 10) / 10))].sort((a, b) => a - b);

/** Shortest way with few corners from `a` to `b` along the free lines beside the boxes (Dijkstra); null when there is none. */
function search(a: Point, b: Point, from: Point, boxes: Box[]): Point[] | null {
  const xs = unique([a.x, b.x, (a.x + b.x) / 2, ...boxes.flatMap((o) => [o.left - GAP, o.right + GAP])]);
  const ys = unique([a.y, b.y, (a.y + b.y) / 2, ...boxes.flatMap((o) => [o.top - GAP, o.bottom + GAP])]);
  const near = (values: number[], v: number) => values.indexOf(Math.round(v * 10) / 10);
  const wide = xs.length, size = wide * ys.length;
  // Which pieces between neighbouring crossings run through a box; marked once, asked for many times.
  const shut = [new Uint8Array(size), new Uint8Array(size)]; // from a crossing to the next one along x, along y
  for (const o of boxes) {
    const inside = (values: number[], low: number, high: number) => values.flatMap((v, k) => (v > low + 1 && v < high - 1 ? [k] : []));
    const over = (values: number[], low: number, high: number) => values.flatMap((v, k) => (values[k + 1] > low + 1 && v < high - 1 ? [k] : []));
    for (const j of inside(ys, o.top, o.bottom)) for (const i of over(xs, o.left, o.right)) shut[0][j * wide + i] = 1;
    for (const j of over(ys, o.top, o.bottom)) for (const i of inside(xs, o.left, o.right)) shut[1][j * wide + i] = 1;
  }
  const cost = new Float64Array(size * 2).fill(Infinity), before = new Int32Array(size * 2).fill(-1);
  // A state is a crossing of two lines and the direction of arrival: 0 along x, 1 along y.
  const start = (near(ys, a.y) * wide + near(xs, a.x)) * 2 + (from.x ? 0 : 1), goal = near(ys, b.y) * wide + near(xs, b.x);
  const heap: [number, number][] = [[0, start]];
  cost[start] = 0;
  const push = (item: [number, number]) => {
    let k = heap.push(item) - 1;
    for (let up = (k - 1) >> 1; k > 0 && heap[up][0] > item[0]; up = (k - 1) >> 1) { heap[k] = heap[up]; k = up; }
    heap[k] = item;
  };
  const pop = () => {
    const top = heap[0], last = heap.pop()!;
    if (heap.length) {
      let k = 0;
      for (let next = 1; next < heap.length; next = 2 * k + 1) {
        if (next + 1 < heap.length && heap[next + 1][0] < heap[next][0]) next += 1;
        if (heap[next][0] >= last[0]) break;
        heap[k] = heap[next];
        k = next;
      }
      heap[k] = last;
    }
    return top;
  };
  while (heap.length) {
    const [spent, state] = pop();
    if (spent > cost[state]) continue;
    const at = state >> 1, i = at % wide, j = (at - i) / wide;
    if (at === goal) {
      const points: Point[] = [];
      for (let s = state; s >= 0; s = before[s]) points.push({ x: xs[(s >> 1) % wide], y: ys[Math.floor((s >> 1) / wide)] });
      return points.reverse();
    }
    for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const ni = i + di, nj = j + dj;
      if (ni < 0 || nj < 0 || ni >= wide || nj >= ys.length) continue;
      const way = di ? 0 : 1, next = (nj * wide + ni) * 2 + way;
      const total = spent + Math.abs(xs[ni] - xs[i]) + Math.abs(ys[nj] - ys[j]) + (way === (state & 1) ? 0 : CORNER);
      if (total >= cost[next] || shut[way][Math.min(j, nj) * wide + Math.min(i, ni)]) continue;
      cost[next] = total;
      before[next] = state;
      push([total, next]);
    }
  }
  return null;
}

/** Leaves out points in the middle of a straight piece. */
const straighten = (points: Point[]) => points.filter((p, k) => {
  const a = points[k - 1], b = points[k + 1];
  return !a || !b || !((a.x === p.x && p.x === b.x) || (a.y === p.y && p.y === b.y));
});

/** The middle of the longest piece, where the stream number has the most room. */
function middle(points: Point[]): Point {
  const lengths = points.slice(1).map((b, k) => Math.abs(b.x - points[k].x) + Math.abs(b.y - points[k].y));
  const k = lengths.indexOf(Math.max(...lengths));
  return { x: (points[k].x + points[k + 1].x) / 2, y: (points[k].y + points[k + 1].y) / 2 };
}

/** The boxes that can matter for a pipe. Moving any other unit leaves the pipe as it is (T1024). */
export const boxesNear = (a: Point, b: Point, boxes: Box[]) => boxes.filter((o) => o.right > Math.min(a.x, b.x) - REACH && o.left < Math.max(a.x, b.x) + REACH
  && o.bottom > Math.min(a.y, b.y) - REACH && o.top < Math.max(a.y, b.y) + REACH);

/** A pipe between two ports: the usual elbow, or a way around the equipment when the elbow would run through it (T274). */
export function routePipe(a: End, b: End, boxes: Box[]): Route {
  const [path, x, y] = getSmoothStepPath({ sourceX: a.x, sourceY: a.y, sourcePosition: a.position, targetX: b.x, targetY: b.y, targetPosition: b.position, borderRadius: 0 });
  const usual = { points: corners(path), label: { x, y } };
  if (!blocked(usual.points, boxes)) return usual;
  const near = boxesNear(a, b, boxes);
  const out = (e: End) => ({ x: e.x + OUT[e.position].x * GAP, y: e.y + OUT[e.position].y * GAP });
  for (const keep of [near, near.filter((o) => !o.text)]) {
    if (!blocked(usual.points, keep)) return usual;
    const way = search(out(a), out(b), OUT[a.position], keep);
    if (!way) continue;
    const points = straighten([{ x: a.x, y: a.y }, ...way, { x: b.x, y: b.y }]);
    if (!blocked(points, keep)) return { points, label: middle(points) };
  }
  return usual;
}

/** SVG path through the points with rounded corners. */
export function pathOf(points: Point[], radius = 0): string {
  return points.map((p, k) => {
    const a = points[k - 1], b = points[k + 1];
    if (!a) return `M${p.x} ${p.y}`;
    if (!b || !radius) return `L${p.x} ${p.y}`;
    const toward = (q: Point) => {
      const length = Math.hypot(q.x - p.x, q.y - p.y) || 1, r = Math.min(radius, length / 2);
      return `${p.x + ((q.x - p.x) * r) / length} ${p.y + ((q.y - p.y) * r) / length}`;
    };
    return `L${toward(a)}Q${p.x} ${p.y} ${toward(b)}`;
  }).join("");
}
