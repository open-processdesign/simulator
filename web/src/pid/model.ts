import type { Flowsheet, StreamResult } from "@/opd/types";

/**
 * P&ID drawing mode (T271, T272, D202): instruments and valves drawn on the flowsheet. They belong
 * to a unit or a stream of the same document, and the solver never reads them.
 */
export type PidTarget = { kind: "unit" | "stream"; id: string };
export type Point = { x: number; y: number };

export const VARIABLES = ["T", "P", "F", "L", "A", "PD"] as const;
export type Variable = (typeof VARIABLES)[number];
/** Succeeding letters of ISA-5.1; SV is a relief valve and exists for pressure only. */
export const FUNCTIONS = ["I", "T", "IC", "AH", "AL", "SV"] as const;
export type InstrumentFunction = (typeof FUNCTIONS)[number];
export const PLACES = ["field", "panel", "behind"] as const;
export type Place = (typeof PLACES)[number];
export const VALVE_TYPES = ["control", "gate", "globe", "ball", "check"] as const;
export type ValveType = (typeof VALVE_TYPES)[number];
export const FAILS = ["open", "closed", "last"] as const;
export type Fail = (typeof FAILS)[number];

export interface Instrument {
  /** The tag, e.g. TIC-101; unique among instruments and valves. */
  id: string;
  variable: Variable;
  function: InstrumentFunction;
  number: number;
  measures: PidTarget;
  /** Centre of the symbol, measured from the unit, or from the middle between a stream's two units. */
  at: Point;
  place: Place;
  /** Shown on the control system's display: a square around the circle. */
  shared?: boolean;
  /** Tag of the control valve this controller moves. */
  valve?: string;
}

export interface PidValve {
  id: string;
  type: ValveType;
  stream: string;
  /** Share of the pipe's length from its start, 0 to 1. */
  at: number;
  /** Position without air or power; control valves only. */
  fail?: Fail;
}

export interface PidRecord { instruments: Instrument[]; valves: PidValve[] }

export const EMPTY_PID: PidRecord = { instruments: [], valves: [] };
export const pidOf = (doc: Flowsheet): PidRecord => doc.pid ?? EMPTY_PID;

export const allowedFunctions = (variable: Variable) => FUNCTIONS.filter((f) => f !== "SV" || variable === "P");
export const tagOf = (i: Pick<Instrument, "variable" | "function" | "number">) => `${i.variable}${i.function}-${i.number}`;
export const isRelief = (i: Pick<Instrument, "function">) => i.function === "SV";

const taken = (pid: PidRecord) => new Set([...pid.instruments, ...pid.valves].map((e) => e.id));

/** First number from 101 for which none of the tags is in use. */
function freeNumber(pid: PidRecord, prefix: string): number {
  const used = taken(pid);
  for (let n = 101; ; n++) if (!used.has(`${prefix}-${n}`)) return n;
}

/** Where a new or moved instrument is measured from. */
export function anchor(target: PidTarget, doc: Flowsheet, place: (unit: string) => Point): Point {
  if (target.kind === "unit") return place(target.id);
  const stream = doc.streams.find((s) => s.id === target.id);
  if (!stream) return { x: 0, y: 0 };
  const [a, b] = [place(stream.from.unit), place(stream.to.unit)];
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
}

/** Places around a unit or a pipe that are tried in turn for a new instrument. */
const SPOTS: Point[] = [[-2, -44], [130, -40], [-34, -40], [130, 110], [-34, 110], [48, -50], [48, 130], [190, -40], [-94, -40], [190, 110], [-94, 110], [130, -100], [-34, -100], [130, 170], [-34, 170]]
  .map(([x, y]) => ({ x, y }));

/** The first of these places that is clear of the units, the pipes and the other instruments. */
export function freeSpot(doc: Flowsheet, target: PidTarget, place: (unit: string) => Point, pipes: Point[][] = [], above = false): Point {
  const from = anchor(target, doc, place);
  const others = pidOf(doc).instruments.map((i) => { const a = anchor(i.measures, doc, place); return { x: a.x + i.at.x, y: a.y + i.at.y }; });
  const clear = ({ x, y }: Point) => others.every((o) => Math.hypot(o.x - x, o.y - y) > 50)
    && pipes.every((p) => { const q = nearest(p, { x, y }); return Math.hypot(q.x - x, q.y - y) > 34; })
    // A unit's symbol is 64 wide in a node of 96, with its name below.
    && doc.units.every((u) => { const at = place(u.id); return x < at.x - 8 || x > at.x + 104 || y < at.y - 24 || y > at.y + 108; });
  // The inlet of a relief valve is at its foot, so it is placed above what it protects.
  const spots = above ? [...SPOTS.filter((s) => s.y < 0), ...SPOTS.filter((s) => s.y > 0)] : SPOTS;
  return spots.find((s) => clear({ x: from.x + s.x, y: from.y + s.y })) ?? SPOTS[0];
}

export function addInstrument(pid: PidRecord, measures: PidTarget, variable: Variable, fn: InstrumentFunction, at: Point = SPOTS[0]): { pid: PidRecord; id: string } {
  const number = freeNumber(pid, variable + fn);
  const added: Instrument = {
    id: tagOf({ variable, function: fn, number }), variable, function: fn, number, measures,
    at, place: fn === "IC" ? "panel" : "field", ...(fn === "IC" ? { shared: true } : {}),
  };
  return { pid: { ...pid, instruments: [...pid.instruments, added] }, id: added.id };
}

/** Changes one instrument. A change that would give two items the same tag is refused with null. */
export function editInstrument(pid: PidRecord, id: string, change: Partial<Omit<Instrument, "id">>): { pid: PidRecord; id: string } | null {
  const old = pid.instruments.find((i) => i.id === id);
  if (!old) return null;
  const next = { ...old, ...change };
  if (!allowedFunctions(next.variable).includes(next.function)) next.function = "I";
  if (next.function !== "IC" || !next.valve) delete next.valve;
  if (!Number.isInteger(next.number) || next.number < 1 || next.number > 99999) return null;
  next.id = tagOf(next);
  if (next.id !== id && taken(pid).has(next.id)) return null;
  return { pid: { ...pid, instruments: pid.instruments.map((i) => (i === old ? next : i)) }, id: next.id };
}

const VALVE_PREFIX: Record<ValveType, string> = { control: "CV", gate: "HV", globe: "HV", ball: "HV", check: "NRV" };

/** A new valve in a pipe; with a controller it takes the number of that loop and is moved by it. */
export function addValve(pid: PidRecord, stream: string, type: ValveType, controller?: string): { pid: PidRecord; id: string } {
  const loop = pid.instruments.find((i) => i.id === controller);
  const prefix = loop ? `${loop.variable}V` : VALVE_PREFIX[type];
  const number = loop && !taken(pid).has(`${prefix}-${loop.number}`) ? loop.number : freeNumber(pid, prefix);
  const id = `${prefix}-${number}`;
  // The number of the stream is drawn in the middle, so valves start beside it.
  const spots = [0.25, 0.75, 0.12, 0.88, 0.38, 0.62];
  const at = spots.find((s) => !pid.valves.some((v) => v.stream === stream && Math.abs(v.at - s) < 0.05)) ?? 0.25;
  const valve: PidValve = { id, type, stream, at, ...(type === "control" ? { fail: "closed" as const } : {}) };
  return {
    pid: { instruments: pid.instruments.map((i) => (i === loop ? { ...i, valve: id } : i)), valves: [...pid.valves, valve] }, id,
  };
}

/** Changes one valve; one that is no longer a control valve is let go by its controller. */
export function editValve(pid: PidRecord, id: string, change: Partial<Omit<PidValve, "id">>): PidRecord {
  const valves = pid.valves.map((v) => {
    if (v.id !== id) return v;
    const next = { ...v, ...change };
    if (next.type !== "control") delete next.fail;
    return next;
  });
  return released({ ...pid, valves });
}

/** Controllers without a control valve of that tag lose the link. */
function released(pid: PidRecord): PidRecord {
  const control = new Set(pid.valves.filter((v) => v.type === "control").map((v) => v.id));
  return { ...pid, instruments: pid.instruments.map((i) => {
    if (!i.valve || control.has(i.valve)) return i;
    const { valve: _gone, ...rest } = i;
    return rest;
  }) };
}

export const removeItem = (pid: PidRecord, id: string): PidRecord =>
  released({ instruments: pid.instruments.filter((i) => i.id !== id), valves: pid.valves.filter((v) => v.id !== id) });

/** The document without instruments and valves whose unit or stream is gone. */
export function prunePid(doc: Flowsheet): Flowsheet {
  if (!doc.pid) return doc;
  const units = new Set(doc.units.map((u) => u.id));
  const streams = new Set(doc.streams.map((s) => s.id));
  return { ...doc, pid: released({
    instruments: doc.pid.instruments.filter((i) => (i.measures.kind === "unit" ? units : streams).has(i.measures.id)),
    valves: doc.pid.valves.filter((v) => streams.has(v.stream)),
  }) };
}

/** The solved quantity an instrument on a stream reads; nothing for the other letters or a unit. */
export function reading(i: Instrument, streams: Record<string, StreamResult> | undefined): { name: "temperature" | "pressure" | "molar_flow"; value: number } | null {
  const name = ({ T: "temperature", P: "pressure", F: "molar_flow" } as const)[i.variable as "T" | "P" | "F"];
  const q = i.measures.kind === "stream" && name && !isRelief(i) ? streams?.[i.measures.id]?.[name] : undefined;
  return q ? { name, value: q.value } : null;
}

// ---- geometry of pipes ----

/** Corner points of an SVG path made of straight pieces (M and L, and Q with no radius). */
export function corners(path: string): Point[] {
  const n = (path.match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/gi) ?? []).map(Number);
  const points: Point[] = [];
  for (let k = 0; k + 1 < n.length; k += 2) {
    const last = points[points.length - 1];
    if (!last || last.x !== n[k] || last.y !== n[k + 1]) points.push({ x: n[k], y: n[k + 1] });
  }
  return points;
}

const CLEAR = 16; // half a valve and a little pipe

/** The point at a share of the pipe's length and the direction there; kept off the corners where the piece is long enough. */
export function along(points: Point[], share: number): Point & { angle: number } {
  const pieces = points.slice(1).map((b, k) => ({ a: points[k], b, length: Math.hypot(b.x - points[k].x, b.y - points[k].y) }));
  let left = Math.min(1, Math.max(0, share)) * pieces.reduce((sum, p) => sum + p.length, 0);
  for (const [k, { a, b, length }] of pieces.entries()) {
    if (left > length && k < pieces.length - 1) { left -= length; continue; }
    const d = length >= 2 * CLEAR ? Math.min(length - CLEAR, Math.max(CLEAR, left)) : length / 2;
    const f = length ? d / length : 0;
    return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, angle: (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI };
  }
  return { ...(points[0] ?? { x: 0, y: 0 }), angle: 0 };
}

/** Where valves are drawn: each keeps clear of `taken` (the pipe's number) and of the valves before it. */
export function valveSpots(points: Point[], valves: PidValve[], taken: Point[]): Map<string, Point & { angle: number }> {
  const used = [...taken];
  return new Map(valves.map((v) => {
    const tries = [0, ...Array.from({ length: 40 }, (_, k) => (k + 1) * 0.02).flatMap((d) => (v.at < 0.5 ? [-d, d] : [d, -d]))]
      .filter((d) => v.at + d >= 0 && v.at + d <= 1).map((d) => along(points, v.at + d));
    const spot = tries.find((s) => used.every((u) => Math.hypot(u.x - s.x, u.y - s.y) >= 28)) ?? tries[0];
    used.push(spot);
    return [v.id, spot];
  }));
}

/** Line from an instrument to its pipe: straight where the pipe passes above, below or beside it, else with one corner. */
export function tapPath(points: Point[], from: Point, radius: number): string {
  const straight = points.slice(1).flatMap((b, k) => {
    const a = points[k];
    const within = (v: number, p: number, q: number) => v >= Math.min(p, q) && v <= Math.max(p, q);
    if (a.y === b.y && within(from.x, a.x, b.x)) return [{ x: from.x, y: a.y }];
    if (a.x === b.x && within(from.y, a.y, b.y)) return [{ x: a.x, y: from.y }];
    return [];
  }).sort((p, q) => Math.hypot(p.x - from.x, p.y - from.y) - Math.hypot(q.x - from.x, q.y - from.y));
  return elbow(from, straight[0] ?? nearest(points, from), radius);
}

/** Up or down from the edge of a symbol at `from`, then across to `to`; a single straight line where one is enough. */
export function elbow(from: Point, to: Point, radius: number): string {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  if (Math.abs(dy) <= radius) return Math.abs(dx) <= radius ? "" : `M${from.x + Math.sign(dx) * radius} ${to.y} H${to.x}`;
  if (Math.abs(dx) <= radius / 2) return `M${to.x} ${from.y + Math.sign(dy) * radius} V${to.y}`;
  return `M${from.x} ${from.y + Math.sign(dy) * radius} V${to.y} H${to.x}`;
}

/** The point of the pipe nearest to `p`. */
export function nearest(points: Point[], p: Point): Point {
  let best = points[0] ?? p;
  let distance = Infinity;
  points.slice(1).forEach((b, k) => {
    const a = points[k];
    const [dx, dy] = [b.x - a.x, b.y - a.y];
    const f = Math.min(1, Math.max(0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
    const q = { x: a.x + f * dx, y: a.y + f * dy };
    const d = Math.hypot(q.x - p.x, q.y - p.y);
    if (d < distance) [best, distance] = [q, d];
  });
  return best;
}
