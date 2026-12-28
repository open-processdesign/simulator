import type { Flowsheet } from "@/opd/types";
import type { Drawn, Placed } from "./model";
import { shapeOf } from "./shapes";

/**
 * Where the equipment stands (T1545, D948). Units follow the flow from left to right: those that are equally far from a feed form one row across it,
 * on both sides of a free strip for the pipes. Long plants turn back in a second strip. Free ways remain between the rows, so that
 * every item can be reached by a pipe. Parts such as a condenser stand beside their unit. The result depends on units, streams and
 * dimensions alone, never on the symbols of the flowsheet or on what was moved by hand. It is no layout: no safety distances, no access.
 */
export const GAP = 1.6, AISLE = 3.2, STRIP = 3;

interface Block { id: string; members: { item: Drawn; shape: Placed["shape"]; z: number }[]; width: number; depth: number }

/** A unit and its parts behind one another; `z` runs away from the strip of the pipes. */
function blocks(items: Drawn[]): Block[] {
  const byUnit = new Map<string, Drawn[]>();
  for (const item of items) byUnit.set(item.unit, [...(byUnit.get(item.unit) ?? []), item]);
  return [...byUnit].map(([id, own]) => {
    let depth = 0;
    const members = own.map((item, k) => {
      const shape = shapeOf(item), z = depth + (k ? GAP * 0.8 : 0) + shape.footprint[1] / 2;
      depth = z + shape.footprint[1] / 2;
      return { item, shape, z };
    });
    return { id, members, width: Math.max(...members.map((m) => m.shape.footprint[0])), depth };
  });
}

/** Steps from the feeds along the longest way; streams that lead back do not count. */
export function ranks(units: string[], streams: Pick<Flowsheet["streams"][number], "from" | "to">[]): Map<string, number> {
  const next = new Map<string, string[]>(units.map((u) => [u, []]));
  const entered = new Set<string>();
  for (const { from, to } of streams) if (next.has(from.unit) && next.has(to.unit) && from.unit !== to.unit) {
    next.get(from.unit)!.push(to.unit);
    entered.add(to.unit);
  }
  const state = new Map<string, 1 | 2>(), order: string[] = [], forward = new Map<string, string[]>(units.map((u) => [u, []]));
  for (const start of [...units.filter((u) => !entered.has(u)), ...units]) {
    if (state.has(start)) continue;
    const stack: [string, number][] = [[start, 0]];
    state.set(start, 1);
    while (stack.length) {
      const top = stack[stack.length - 1], [unit, k] = top, to = next.get(unit)![k];
      if (to === undefined) { state.set(unit, 2); order.unshift(unit); stack.pop(); continue; }
      top[1]++;
      if (state.get(to) === 1) continue; // leads back
      forward.get(unit)!.push(to);
      if (!state.has(to)) { state.set(to, 1); stack.push([to, 0]); }
    }
  }
  const rank = new Map<string, number>(units.map((u) => [u, 0]));
  for (const unit of order) for (const to of forward.get(unit)!) rank.set(to, Math.max(rank.get(to)!, rank.get(unit)! + 1));
  // A feed stands next to where it enters.
  for (const unit of units) if (!entered.has(unit) && forward.get(unit)!.length) rank.set(unit, Math.min(...forward.get(unit)!.map((to) => rank.get(to)!)) - 1);
  return rank;
}

interface Row { sides: [Block[], Block[]]; width: number; depth: [number, number] }

function rows(all: Block[], doc: Pick<Flowsheet, "units" | "streams">): Row[] {
  const rank = ranks(doc.units.map((u) => u.id), doc.streams), lowest = Math.min(0, ...rank.values());
  const groups: Block[][] = [];
  for (const b of all) (groups[(rank.get(b.id) ?? 0) - lowest] ??= []).push(b);
  const place = new Map<string, number>(); // −1 to 1 across the flow, for the order of the next row
  return groups.filter(Boolean).map((group) => {
    const wish = (b: Block) => {
      const before = doc.streams.filter((s) => s.to.unit === b.id && place.has(s.from.unit)).map((s) => place.get(s.from.unit)!);
      return before.length ? before.reduce((a, v) => a + v, 0) / before.length : 0;
    };
    const sorted = group.map((b, k) => ({ b, k, wish: wish(b) })).sort((p, q) => Math.abs(q.wish) - Math.abs(p.wish) || p.k - q.k);
    const row: Row = { sides: [[], []], width: Math.max(...group.map((b) => b.width)), depth: [0, 0] };
    // Large items near the strip would push the others outwards, so each side takes the next block where it stays shorter.
    for (const { b, wish: w } of sorted) {
      const side = row.depth[0] === row.depth[1] ? (w > 0 ? 1 : 0) : row.depth[0] < row.depth[1] ? 0 : 1;
      row.sides[side].push(b);
      row.depth[side] += b.depth + GAP;
      place.set(b.id, (side ? 1 : -1) * row.sides[side].length);
    }
    return row;
  });
}

/** Rows in strips of about the same length, turning at each end. */
function strips(all: Row[]): Row[][] {
  const total = (rs: Row[]) => rs.reduce((sum, r) => sum + r.width + AISLE, 0);
  const deep = (rs: Row[]) => Math.max(...rs.map((r) => r.depth[0])) + Math.max(...rs.map((r) => r.depth[1])) + STRIP;
  for (let n = 1; ; n++) {
    const limit = total(all) / n, out: Row[][] = [[]];
    let used = 0;
    for (const row of all) {
      if (used >= limit * out.length - 1e-9 && out.length < n) out.push([]);
      out[out.length - 1].push(row);
      used += row.width + AISLE;
    }
    if (n >= all.length || Math.max(...out.map(total)) <= 2.4 * out.reduce((sum, s) => sum + deep(s) + AISLE, 0)) return out;
  }
}

export interface Own { x: number; z: number; turn?: number }

export interface Arrangement {
  placed: Placed[];
  /** Middle lines of the strips that are kept for the pipes, z and half their width. */
  strips: { z: number; half: number }[];
}

/** `own`: positions that the user gave, by unit. */
export function arrange(items: Drawn[], doc: Pick<Flowsheet, "units" | "streams">, own: Record<string, Own | undefined> = {}): Arrangement {
  if (!items.length) return { placed: [], strips: [] };
  const lines = strips(rows(blocks(items), doc)), placed: Placed[] = [], middles: Arrangement["strips"] = [];
  let top = 0;
  lines.forEach((line, n) => {
    const above = Math.max(...line.map((r) => r.depth[0])), middle = top + above + STRIP / 2, length = line.reduce((sum, r) => sum + r.width + AISLE, 0);
    middles.push({ z: middle, half: STRIP / 2 });
    let x = 0;
    for (const row of line) {
      const at = n % 2 ? length - AISLE - x - row.width / 2 : x + row.width / 2;
      row.sides.forEach((side, k) => {
        let away = STRIP / 2;
        for (const block of side) {
          const sign = k ? 1 : -1, moved = own[block.id], first = block.members[0].z;
          for (const { item, shape, z } of block.members) {
            if (!moved) { placed.push({ item, shape, at: [at, middle + sign * (away + z)], turn: 0 }); continue; }
            const turn = moved.turn ?? 0, d = sign * (z - first);
            placed.push({ item, shape, at: [moved.x + d * Math.sin(turn), moved.z + d * Math.cos(turn)], turn });
          }
          away += block.depth + GAP;
        }
      });
      x += row.width + AISLE;
    }
    top = middle + STRIP / 2 + Math.max(...line.map((r) => r.depth[1])) + AISLE;
  });
  const order = new Map(items.map((item, k) => [item.id, k]));
  return { placed: placed.sort((a, b) => order.get(a.item.id)! - order.get(b.item.id)!), strips: middles };
}

/** Half extents on the ground after a quarter or any other turn. */
export function halves({ shape: { footprint: [x, z] }, turn }: Pick<Placed, "shape" | "turn">): [number, number] {
  const c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn));
  return [(x * c + z * s) / 2, (x * s + z * c) / 2];
}

/** Pairs that stand in each other; only what the user moved can. */
export function overlaps(placed: Placed[]): [string, string][] {
  const sorted = placed.map((p) => ({ p, h: halves(p) })).sort((a, b) => a.p.at[0] - a.h[0] - (b.p.at[0] - b.h[0]));
  const out: [string, string][] = [];
  sorted.forEach((a, i) => {
    for (let k = i + 1; k < sorted.length; k++) {
      const b = sorted[k];
      if (b.p.at[0] - b.h[0] >= a.p.at[0] + a.h[0] - 1e-6) break;
      if (Math.abs(a.p.at[1] - b.p.at[1]) < a.h[1] + b.h[1] - 1e-6) out.push([a.p.item.id, b.p.item.id]);
    }
  });
  return out;
}

/** Length and depth of the ground that the drawing covers. */
export function ground(placed: Placed[]): [number, number] {
  const spread = (k: 0 | 1) => (placed.length ? Math.max(...placed.map((p) => p.at[k] + halves(p)[k])) - Math.min(...placed.map((p) => p.at[k] - halves(p)[k])) : 0);
  return [spread(0), spread(1)];
}
