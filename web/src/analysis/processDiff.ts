import type { Flowsheet, Quantity } from "@/opd/types";

/** One side of a difference: a quantity, a fraction, a word, a list of entries, or nothing. */
export type Side = Quantity | number | string | { entries: number } | undefined;
export interface Difference {
  group: "process" | "component" | "unit" | "stream";
  /** Tag of the unit or stream, or id of the component. */
  id: string;
  field: string;
  /** Component of a mole fraction, or the pair of a binary parameter. */
  detail?: string;
  before: Side;
  after: Side;
}

const isQuantity = (v: unknown): v is Quantity => typeof v === "object" && v !== null && typeof (v as Quantity).value === "number" && "unit" in v;

/** JSON with sorted keys and without empty values, so that the order in the file does not matter. */
const text = (v: unknown): string | undefined => JSON.stringify(v, (_k, x: unknown) =>
  x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).filter(([, y]) => y !== undefined && y !== null).sort(([a], [b]) => (a < b ? -1 : 1))) : x);

export function equal(a: unknown, b: unknown): boolean {
  if (isQuantity(a) && isQuantity(b)) return a.unit === b.unit && equal(a.value, b.value);
  // The same input typed in another display unit differs in the last digits only.
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= 1e-9 * Math.max(Math.abs(a), Math.abs(b));
  return text(a ?? undefined) === text(b ?? undefined);
}

const side = (v: unknown): Side => {
  if (v === undefined || v === null) return undefined;
  if (isQuantity(v) || typeof v === "number" || typeof v === "string") return v;
  if (typeof v === "boolean") return String(v);
  return { entries: Array.isArray(v) ? v.length : Object.keys(v).length };
};

/** Every input that differs between two processes; the drawing and the economics are left out (T317). */
export function diffProcesses(a: Flowsheet, b: Flowsheet): Difference[] {
  const out: Difference[] = [];
  const add = (group: Difference["group"], id: string, field: string, x: unknown, y: unknown, detail?: string) => {
    if (!equal(x, y)) out.push({ group, id, field, detail, before: side(x), after: side(y) });
  };
  const fields = (group: Difference["group"], id: string, x: Record<string, unknown> = {}, y: Record<string, unknown> = {}) => {
    for (const key of new Set([...Object.keys(x), ...Object.keys(y)])) add(group, id, key, x[key], y[key]);
  };
  /** Pairs by id; what stands on one side only is one difference, not one for each of its fields. */
  const pairs = <T extends { id: string }>(group: Difference["group"], x: T[], y: T[], name: (v: T) => string, both: (v: T, w: T) => void) => {
    for (const v of x) {
      const w = y.find((o) => o.id === v.id);
      if (w) both(v, w);
      else out.push({ group, id: v.id, field: "", before: name(v), after: undefined });
    }
    for (const w of y) if (!x.some((v) => v.id === w.id)) out.push({ group, id: w.id, field: "", before: undefined, after: name(w) });
  };

  add("process", "", "thermo", a.thermo.package, b.thermo.package);
  add("process", "", "henry", a.thermo.henry_components?.length ? [...a.thermo.henry_components].sort() : undefined, b.thermo.henry_components?.length ? [...b.thermo.henry_components].sort() : undefined);
  add("process", "", "enthalpy_method", a.thermo.enthalpy, b.thermo.enthalpy);
  add("process", "", "k_values", a.thermo.k_values?.length ? JSON.stringify(a.thermo.k_values) : undefined, b.thermo.k_values?.length ? JSON.stringify(b.thermo.k_values) : undefined);
  const parameters = (d: Flowsheet) => new Map((d.thermo.binary_parameters ?? []).map((p) => [JSON.stringify([p.i, p.j, p.name]), p.value]));
  const [pa, pb] = [parameters(a), parameters(b)];
  for (const key of new Set([...pa.keys(), ...pb.keys()])) {
    const [i, j, name] = JSON.parse(key) as string[];
    add("process", name, "pair", pa.get(key), pb.get(key), `${i}–${j}`);
  }
  add("process", "", "study", a.study, b.study);

  pairs("component", a.components, b.components, (c) => c.name, (c, d) => {
    add("component", c.id, "cas", c.cas ?? c.name, d.cas ?? d.name);
    add("component", c.id, "data", c.user || c.petroleum || c.correlations ? { u: c.user, p: c.petroleum, c: c.correlations } : undefined,
      d.user || d.petroleum || d.correlations ? { u: d.user, p: d.petroleum, c: d.correlations } : undefined);
  });
  pairs("unit", a.units, b.units, (u) => u.type, (u, v) => {
    add("unit", u.id, "unit_thermo", u.thermo && JSON.stringify(u.thermo), v.thermo && JSON.stringify(v.thermo));
    add("unit", u.id, "type", u.type, v.type);
    fields("unit", u.id, u.specs, v.specs);
    fields("unit", u.id, u.options, v.options);
  });
  const ends = (s: Flowsheet["streams"][number]) => `${s.from.unit}.${s.from.port} → ${s.to.unit}.${s.to.port}`;
  pairs("stream", a.streams, b.streams, ends, (s, r) => {
    add("stream", s.id, "connection", ends(s), ends(r));
    const { mole_fractions: x = {}, ...state } = s.state ?? {}, { mole_fractions: y = {}, ...other } = r.state ?? {};
    fields("stream", s.id, state, other);
    // A component left out of a feed is the same as a fraction of zero.
    for (const c of new Set([...Object.keys(x), ...Object.keys(y)])) add("stream", s.id, "mole_fraction", x[c] ?? 0, y[c] ?? 0, c);
  });
  return out;
}
