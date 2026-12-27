import type { Flowsheet, FlowsheetStudy, Quantity, StudyVariable } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

/** A choice in the study forms; `unit` is the engine's SI unit and `value` the present one. */
export interface StudyOption { variable: StudyVariable; group: string; unit: string; value?: number }

export const keyOf = (v: StudyVariable) => `${v.kind}|${v.id}|${v.field}`;

const isQuantity = (v: unknown): v is Quantity => typeof v === "object" && v !== null && "value" in v && "unit" in v;
const quantities = (group: string, kind: StudyVariable["kind"], block: object | undefined): StudyOption[] =>
  Object.entries(block ?? {}).filter(([, q]) => isQuantity(q)).map(([field, q]) => ({ variable: { kind, id: group, field }, group, unit: q.unit, value: q.value }));

/** Quantities the user has entered: unit specifications and feed states. */
export function inputOptions(doc: Flowsheet): StudyOption[] {
  const feeds = new Set(doc.units.filter((u) => u.type === "feed").map((u) => u.id));
  return [...doc.streams.filter((s) => feeds.has(s.from.unit)).flatMap((s) => quantities(s.id, "stream", s.state)),
    ...doc.units.flatMap((u) => quantities(u.id, "unit", u.specs))];
}

const PLANT: [string, string, string][] = [["utilities", "annual_cost", "USD"], ["utilities", "annual_co2", "kg"],
  ["equipment", "purchase_cost", "USD"], ["equipment", "total_module_cost", "USD"], ["equipment", "grassroots_cost", "USD"],
  ["economics", "annualised_cost", "USD"], ["economics", "npv", "USD"],
  ["utilities", "power", "W"], ["footprint", "product_mass", "kg"]];

/** Results of the last run, study formulas and plant totals. */
export function outputOptions(doc: Flowsheet, results: RunResults | null): StudyOption[] {
  if (!results) return [];
  const products = new Set(doc.units.filter(u => u.type === "product").map(u => u.id));
  return [
    ...doc.streams.flatMap((s) => quantities(s.id, "stream", results.streams[s.id])),
    ...doc.units.flatMap((u) => quantities(u.id, "unit", results.units[u.id])),
    ...(doc.study?.formulas ?? []).filter((f) => !f.destination).map((f) => ({ variable: { kind: "formula" as const, id: f.id, field: "value" }, group: "formula", unit: f.unit ?? "1" })),
    ...doc.streams.filter(s => products.has(s.to.unit) && results.streams[s.id]).flatMap(s =>
      ["waste_mass", ...doc.components.map(c => `recovery.${c.id}`)].map(field => ({
        variable: { kind: "stream" as const, id: s.id, field }, group: s.id, unit: field === "waste_mass" ? "kg" : "1",
      }))),
    ...PLANT.map(([id, field, unit]) => ({ variable: { kind: "plant" as const, id, field }, group: id, unit }))];
}

/** Evenly spaced values, both ends included. */
export function spaced(from: number, to: number, points: number): number[] {
  const n = Math.min(Math.max(Math.round(points), 2), 101);
  return Array.from({ length: n }, (_, k) => from + ((to - from) * k) / (n - 1));
}

/** Names in a formula, without its functions. */
export function namesIn(expression: string): string[] {
  return [...new Set([...expression.matchAll(/(?<![\w.])([A-Za-z_]\w*)\b(?!\s*\()/g)].map((m) => m[1]))];
}

/** The study with some parts replaced; empty parts are left out, and an empty study is undefined. */
export function withParts(study: FlowsheetStudy | undefined, parts: Partial<FlowsheetStudy>): FlowsheetStudy | undefined {
  const next = Object.fromEntries(Object.entries({ ...study, ...parts }).filter(([, v]) => v !== undefined && !(Array.isArray(v) && !v.length)));
  return Object.keys(next).length ? next : undefined;
}
