import { unitDef } from "@/flowsheet/catalog";
import type { Flowsheet } from "@/opd/types";

/** Ids of the format (schema `$defs/id`). */
export const TAG = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;

export type TagProblem = "invalid" | "taken" | "locked";

/** Why `next` cannot become the tag of unit `id`, or null when it can. */
export function tagProblem(doc: Flowsheet, id: string, next: string): TagProblem | null {
  if (doc.assignment) return "locked";
  if (!TAG.test(next)) return "invalid";
  if (next !== id && doc.units.some((u) => u.id === next)) return "taken";
  return null;
}

/** Problems of a whole new set of tags: each new tag valid and every tag unique after the change. */
export function mappingProblem(doc: Flowsheet, mapping: Record<string, string>): TagProblem | null {
  if (doc.assignment) return "locked";
  if (Object.values(mapping).some((v) => !TAG.test(v))) return "invalid";
  const after = doc.units.map((u) => mapping[u.id] ?? u.id);
  return new Set(after).size === after.length ? null : "taken";
}

/** Replace `{kind: "unit", id}` references anywhere inside the study, safety and assignment blocks. */
function renameRefs<T>(value: T, mapping: Record<string, string>): T {
  if (Array.isArray(value)) return value.map((v) => renameRefs(v, mapping)) as T;
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>).map(([k, v]) => [k, renameRefs(v, mapping)]);
    const out = Object.fromEntries(entries) as Record<string, unknown>;
    if (out.kind === "unit" && typeof out.id === "string" && out.id in mapping) out.id = mapping[out.id];
    return out as T;
  }
  return value;
}

/**
 * Give units new tags all at once, so that two units may swap tags (T273). Streams, drawing
 * positions, costed units, study references and safety records follow. Stored results are dropped: they name the old tags.
 */
export function retag(doc: Flowsheet, mapping: Record<string, string>): Flowsheet {
  const map = Object.fromEntries(Object.entries(mapping).filter(([from, to]) => from !== to && doc.units.some((u) => u.id === from)));
  if (!Object.keys(map).length || mappingProblem(doc, map)) return doc;
  const tag = (id: string) => map[id] ?? id;
  const { results: _stale, ...rest } = doc as Flowsheet & { results?: unknown };
  const next: Flowsheet = {
    ...rest,
    units: doc.units.map((u) => (u.id in map ? { ...u, id: map[u.id] } : u)),
    streams: doc.streams.map((s) => ({ ...s, from: { ...s.from, unit: tag(s.from.unit) }, to: { ...s.to, unit: tag(s.to.unit) } })),
  };
  if (doc.layout) next.layout = Object.fromEntries(Object.entries(doc.layout).map(([id, place]) => [tag(id), place]));
  if (doc.economics?.costed_unit_ids) next.economics = { ...doc.economics, costed_unit_ids: doc.economics.costed_unit_ids.map(tag) };
  if (doc.study) next.study = renameRefs(doc.study, map);
  if (doc.safety) next.safety = renameRefs(doc.safety, map);
  if (doc.pid) next.pid = renameRefs(doc.pid, map);
  if (doc.drawing) next.drawing = renameRefs(doc.drawing, map);
  if (doc.subflowsheets) next.subflowsheets = doc.subflowsheets.map((s) => ({ ...s, units: s.units.map(tag), ...(s.ports ? { ports: s.ports.map((p) => ({ ...p, unit: tag(p.unit) })) } : {}) }));
  if (doc.assignment) next.assignment = renameRefs(doc.assignment, map);
  return next;
}

export type TagScheme = {
  /** Prefix per unit type; the catalogue's (F, R, …) where none is given. */
  prefixes: Record<string, string>;
  separator: string;
  /** First number of each prefix, e.g. 101 for an area-100 plant. */
  start: number;
  /** Numbers are padded with zeros to this many digits (0 for none). */
  digits: number;
  /** Left to right then top to bottom on the drawing, or the order of the file. */
  order: "drawing" | "file";
  /** Unit types kept as they are, for example feeds and products. */
  keep: string[];
};

export const DEFAULT_SCHEME: TagScheme = { prefixes: {}, separator: "-", start: 1, digits: 0, order: "drawing", keep: [] };

export function prefixOf(type: string, scheme: TagScheme): string {
  return scheme.prefixes[type] ?? unitDef(type)?.prefix ?? "U";
}

/**
 * New tags for every unit by the scheme, numbered per prefix without gaps (T273). Units whose
 * type is kept stay as they are and their tags are never given to another unit.
 */
export function renumber(doc: Flowsheet, scheme: TagScheme): Record<string, string> {
  const position = (id: string, k: number) => doc.layout?.[id] ?? { x: k * 1e-6, y: 0 };
  const units = doc.units.map((u, k) => ({ u, k, p: position(u.id, k) }));
  if (scheme.order === "drawing") {
    // Rows of 80 px: units roughly level are read left to right.
    units.sort((a, b) => Math.round(a.p.y / 80) - Math.round(b.p.y / 80) || a.p.x - b.p.x || a.k - b.k);
  }
  const kept = new Set(doc.units.filter((u) => scheme.keep.includes(u.type)).map((u) => u.id));
  const counters: Record<string, number> = {};
  const mapping: Record<string, string> = {};
  for (const { u } of units) {
    if (kept.has(u.id)) continue;
    const prefix = prefixOf(u.type, scheme);
    let n = counters[prefix] ?? scheme.start, tag: string;
    do {
      tag = `${prefix}${scheme.separator}${String(n).padStart(scheme.digits, "0")}`;
      n++;
    } while (kept.has(tag));
    counters[prefix] = n;
    mapping[u.id] = tag;
  }
  return mapping;
}
