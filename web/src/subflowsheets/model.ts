import { unitDef } from "@/flowsheet/catalog";
import type { Flowsheet, Stream, Unit } from "@/opd/types";
import type { PidTarget, Point } from "@/pid/model";

/**
 * Subflowsheets (T275, D249): units drawn as one block that opens on its own sheet. The document stays
 * flat, so the solver, the tables and the reports see every unit; only the drawing changes.
 */
export interface BoundaryPort { unit: string; port: string; name?: string }
export interface Subflowsheet {
  id: string;
  name: string;
  /** Units directly inside; those of a nested subflowsheet are listed there. */
  units: string[];
  parent?: string;
  /** Place of the block on the sheet that holds it. */
  at: Point;
  /** Ports that stay open to the outside also without a stream. */
  ports?: BoundaryPort[];
}
type Doc = Pick<Flowsheet, "units" | "streams" | "subflowsheets" | "layout">;
type End = { unit: string; port: string };

export const subsOf = (doc: Pick<Flowsheet, "subflowsheets">): Subflowsheet[] => doc.subflowsheets ?? [];
export const subOf = (doc: Pick<Flowsheet, "subflowsheets">, id: string | null) => subsOf(doc).find((s) => s.id === id);
/** The subflowsheet a unit is directly in; null on the main sheet. */
export const sheetOf = (doc: Pick<Flowsheet, "subflowsheets">, unit: string): string | null => subsOf(doc).find((s) => s.units.includes(unit))?.id ?? null;

/** From the outermost subflowsheet to `sheet` itself; empty for the main sheet. A loop in a damaged file ends the walk. */
export function pathTo(doc: Pick<Flowsheet, "subflowsheets">, sheet: string | null): Subflowsheet[] {
  const path: Subflowsheet[] = [];
  for (let s = subOf(doc, sheet); s && !path.includes(s); s = subOf(doc, s.parent ?? null)) path.unshift(s);
  return path;
}

/** Every unit inside, also in nested subflowsheets. */
export const unitsInside = (doc: Doc, id: string): Set<string> =>
  new Set(subsOf(doc).filter((s) => pathTo(doc, s.id).some((p) => p.id === id)).flatMap((s) => s.units));

export type OpenPort = BoundaryPort & { side: "in" | "out"; stream?: string };
const same = (a: End, b: End) => a.unit === b.unit && a.port === b.port;

/** The boundary: ports of the streams that cross it, and those kept open; from top to bottom as their units are drawn, so pipes cross less. */
export function portsOf(doc: Doc, id: string): OpenPort[] {
  const inside = unitsInside(doc, id);
  const kept = subOf(doc, id)?.ports ?? [];
  const crossing = doc.streams.flatMap((s): OpenPort[] => {
    const [from, to] = [inside.has(s.from.unit), inside.has(s.to.unit)];
    return from === to ? [] : [{ ...(from ? s.from : s.to), side: from ? "out" : "in", stream: s.id }];
  });
  const named = crossing.map((p) => { const name = kept.find((k) => same(k, p))?.name; return name ? { ...p, name } : p; });
  const open = kept.flatMap((k): OpenPort[] => {
    const def = unitDef(doc.units.find((u) => u.id === k.unit)?.type ?? "");
    const side = def?.outlets.includes(k.port) ? "out" : def?.inlets.includes(k.port) ? "in" : null;
    // A port that a stream inside uses is not open.
    const used = doc.streams.some((s) => same(s.from, k) || same(s.to, k));
    return side && inside.has(k.unit) && !used ? [{ ...k, side }] : [];
  });
  const order = new Map(doc.units.map((u, i) => [u.id, i]));
  return [...named, ...open].sort((a, b) => (doc.layout?.[a.unit]?.y ?? 0) - (doc.layout?.[b.unit]?.y ?? 0) || order.get(a.unit)! - order.get(b.unit)!);
}

/** Ports inside that no stream uses and that are not open yet. */
export function freePorts(doc: Doc, id: string): End[] {
  const inside = unitsInside(doc, id), open = portsOf(doc, id);
  return doc.units.filter((u) => inside.has(u.id)).flatMap((u) => [...(unitDef(u.type)?.inlets ?? []), ...(unitDef(u.type)?.outlets ?? [])].map((port) => ({ unit: u.id, port })))
    .filter((p) => !open.some((o) => same(o, p)) && !doc.streams.some((s) => same(s.from, p) || same(s.to, p)));
}

// ---- what a sheet shows ----

export type SheetEnd = { kind: "unit" | "sub" | "outside"; id: string; port: string };
export interface Sheet {
  units: Unit[];
  subs: Subflowsheet[];
  /** Streams drawn here; an end is a unit, a block, or a unit outside of this sheet. */
  streams: { stream: Stream; from: SheetEnd; to: SheetEnd }[];
}

export function sheetView(doc: Doc, sheet: string | null): Sheet {
  const holder = new Map<string, string | null>(doc.units.map((u) => [u.id, sheetOf(doc, u.id)]));
  const end = ({ unit, port }: End): SheetEnd => {
    const own = holder.get(unit) ?? null;
    if (own === sheet) return { kind: "unit", id: unit, port };
    const path = pathTo(doc, own);
    const child = path[sheet === null ? 0 : path.findIndex((p) => p.id === sheet) + 1];
    return child && (sheet === null || path.some((p) => p.id === sheet)) ? { kind: "sub", id: child.id, port: `${unit}:${port}` } : { kind: "outside", id: unit, port };
  };
  return {
    units: doc.units.filter((u) => holder.get(u.id) === sheet),
    subs: subsOf(doc).filter((s) => (s.parent ?? null) === sheet),
    streams: doc.streams.map((stream) => ({ stream, from: end(stream.from), to: end(stream.to) }))
      .filter(({ from, to }) => !(from.kind === "outside" && to.kind === "outside") && !(from.kind === "sub" && to.kind === "sub" && from.id === to.id)),
  };
}

/** The sheet on which a unit or a stream is seen: that of the unit, or the innermost one that holds both ends. */
export function sheetFor(doc: Doc, target: PidTarget): string | null {
  if (target.kind === "unit") return sheetOf(doc, target.id);
  const stream = doc.streams.find((s) => s.id === target.id);
  if (!stream) return null;
  const [a, b] = [stream.from.unit, stream.to.unit].map((u) => pathTo(doc, sheetOf(doc, u)));
  return a.filter((s, k) => b[k]?.id === s.id).pop()?.id ?? null;
}

// ---- changes ----

/** `ids` are units, and `subs` blocks, of the sheet `parent`; they move into a new subflowsheet there. */
export function makeSub(doc: Flowsheet, parent: string | null, ids: string[], subs: string[], name: string, place: (unit: string) => Point): { doc: Flowsheet; id: string } | null {
  if (!ids.length && !subs.length) return null;
  const all = subsOf(doc);
  let n = 1;
  while (all.some((s) => s.id === `SUB-${n}`)) n += 1;
  const id = `SUB-${n}`;
  const places = [...ids.map(place), ...all.filter((s) => subs.includes(s.id)).map((s) => s.at)];
  const mean = (f: (p: Point) => number) => Math.round(places.reduce((sum, p) => sum + f(p), 0) / places.length);
  const next: Flowsheet = { ...doc, subflowsheets: [
    ...all.map((s) => (s.id === parent ? { ...s, units: s.units.filter((u) => !ids.includes(u)) } : subs.includes(s.id) ? { ...s, parent: id } : s)),
    { id, name: name.replace("{{n}}", String(n)), units: ids, ...(parent ? { parent } : {}), at: { x: mean((p) => p.x), y: mean((p) => p.y) } },
  ] };
  // The boundary of today is kept, so a port stays when its stream is deleted.
  const ports = portsOf(next, id).map(({ unit, port }) => ({ unit, port }));
  return { id, doc: editSub(next, id, { ports }) };
}

export const editSub = (doc: Flowsheet, id: string, change: Partial<Omit<Subflowsheet, "id">>): Flowsheet =>
  ({ ...doc, subflowsheets: subsOf(doc).map((s) => (s.id === id ? { ...s, ...change } : s)) });

/** The block is taken away; what is inside goes back to the sheet that held it. */
export function dissolveSub(doc: Flowsheet, id: string): Flowsheet {
  const gone = subOf(doc, id);
  if (!gone) return doc;
  const { subflowsheets: _old, ...rest } = doc;
  const left = subsOf(doc).filter((s) => s !== gone).map((s) => {
    const units = s.id === gone.parent ? [...s.units, ...gone.units] : s.units;
    if (s.parent !== id) return { ...s, units };
    const { parent: _moved, ...child } = s;
    return { ...child, ...(gone.parent ? { parent: gone.parent } : {}) };
  });
  const drawing = doc.drawing && { ...doc.drawing, notes: doc.drawing.notes.map((note) => {
    if (note.sheet !== id) return note;
    const { sheet: _moved, ...own } = note;
    return gone.parent ? { ...own, sheet: gone.parent } : own;
  }) };
  return { ...rest, ...(left.length ? { subflowsheets: left } : {}), ...(drawing ? { drawing } : {}) };
}

export function putInSheet(doc: Flowsheet, sheet: string | null | undefined, units: string[]): Flowsheet {
  const sub = sheet ? subOf(doc, sheet) : undefined;
  return sub ? editSub(doc, sub.id, { units: [...sub.units, ...units] }) : doc;
}

/** Forgets units that are gone, and a subflowsheet once nothing is left in it. */
export function pruneSubs(doc: Flowsheet): Flowsheet {
  if (!doc.subflowsheets) return doc;
  const exists = new Set(doc.units.map((u) => u.id));
  let next: Flowsheet = { ...doc, subflowsheets: subsOf(doc).map((s) => ({ ...s, units: s.units.filter((u) => exists.has(u)),
    ...(s.ports ? { ports: s.ports.filter((p) => exists.has(p.unit)) } : {}) })) };
  for (let empty; (empty = subsOf(next).find((s) => !s.units.length && !subsOf(next).some((c) => c.parent === s.id)));) next = dissolveSub(next, empty.id);
  return next;
}

// ---- size of the block ----

export const SUB_WIDTH = 136;
const ROW = 26;
const count = (ports: OpenPort[], side: "in" | "out") => ports.filter((p) => p.side === side).length;
export const subHeight = (ports: OpenPort[]) => Math.max(64, (Math.max(count(ports, "in"), count(ports, "out")) + 1) * ROW);
/** Height of the n-th port of its side. */
export const portTop = (ports: OpenPort[], side: "in" | "out", n: number) => ((n + 1) * subHeight(ports)) / (count(ports, side) + 1);
