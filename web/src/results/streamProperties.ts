import type { Component, Quantity, StreamResult } from "@/opd/types";
import { passingSize } from "@/flowsheet/particleSizes";

/** Derived stream properties in table order (T140), shared by the stream table, CSV and report. */
export const STREAM_PROPERTIES = [
  "mass_flow",
  "volumetric_flow",
  "molar_mass",
  "density",
  "molar_enthalpy",
  "enthalpy_flow",
  "molar_entropy",
  "molar_heat_capacity",
  "viscosity",
] as const;

export interface PropertyRow {
  /** Label key under `properties`. */
  key: string;
  /** Name for the unit set; null for a fraction. */
  quantity: string | null;
  component?: Pick<Component, "id" | "name">;
  value: (id: string) => number | undefined;
}

/** Rows that at least one stream has; files saved before T140 give none. */
export function propertyRows(streams: Record<string, StreamResult>, components: Component[]): PropertyRow[] {
  const all = Object.values(streams);
  const rows: PropertyRow[] = STREAM_PROPERTIES.filter((name) => all.some((s) => s[name])).map((name) => ({
    key: name, quantity: name, value: (id) => (streams[id]?.[name] as Quantity | undefined)?.value }));
  const solids = [...new Set(all.flatMap((s) => Object.keys(s.solids ?? {})))];
  rows.push(...solids.map((name) => ({ key: "solid_flow", quantity: "mass_flow", component: { id: name, name },
    // A solved stream without the solid carries none of it.
    value: (id: string) => (streams[id] ? streams[id].solids?.[name]?.mass_flow ?? 0 : undefined) })));
  rows.push(...solids.filter((name) => all.some((s) => s.solids?.[name]?.psd)).flatMap((name) => [0.1, 0.5, 0.9].map((share) => ({
    key: `solid_d${100 * share}`, quantity: "mean_size", component: { id: name, name },
    value: (id: string) => { const psd = streams[id]?.solids?.[name]?.psd; return psd && passingSize(psd, share); } }))));
  if (!all.some((s) => s.mass_fractions)) return rows;
  return [...rows, ...components.map((c) => ({
    key: "mass_fraction", quantity: null, component: c, value: (id: string) => streams[id]?.mass_fractions?.[c.id] }))];
}
