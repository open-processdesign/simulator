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

/** "SO4-2" as "SO₄²⁻". */
export function ionName(name: string): string {
  const [, formula, sign, charge] = /^(.*?)(?:([+-])(\d*))?$/.exec(name)!;
  const raised = [...charge ?? ""].map((d) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[Number(d)]).join("") + (sign ? { "+": "⁺", "-": "⁻" }[sign] : "");
  return formula.replace(/\d/g, (d) => "₀₁₂₃₄₅₆₇₈₉"[Number(d)]) + raised;
}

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
  // Crystals of a component go by its name; other solids have only the name that the user gave them.
  const solidName = (id: string) => components.find((c) => c.id === id)?.name ?? id;
  const solids = [...new Set(all.flatMap((s) => Object.keys(s.solids ?? {})))];
  rows.push(...solids.map((name) => ({ key: "solid_flow", quantity: "mass_flow", component: { id: name, name: solidName(name) },
    // A solved stream without the solid carries none of it.
    value: (id: string) => (streams[id] ? streams[id].solids?.[name]?.mass_flow ?? 0 : undefined) })));
  rows.push(...solids.filter((name) => all.some((s) => s.solids?.[name]?.psd)).flatMap((name) => [0.1, 0.5, 0.9].map((share) => ({
    key: `solid_d${100 * share}`, quantity: "mean_size", component: { id: name, name: solidName(name) },
    value: (id: string) => { const psd = streams[id]?.solids?.[name]?.psd; return psd && passingSize(psd, share); } }))));
  if (all.some((s) => s.ph)) rows.push({ key: "ph", quantity: "ph", value: (id) => streams[id]?.ph?.value }, { key: "ionic_strength", quantity: "molality", value: (id) => streams[id]?.ionic_strength?.value });
  // Ions in the order of their amount. What would show as zero everywhere is left out; the pH tells of H⁺.
  const most = new Map<string, number>();
  for (const s of all) for (const [name, m] of Object.entries(s.species ?? {})) most.set(name, Math.max(most.get(name) ?? 0, m.value));
  rows.push(...[...most].filter(([, m]) => m >= 1e-5).sort((a, b) => b[1] - a[1]).map(([name]) => ({
    key: "species", quantity: "molality", component: { id: name, name: ionName(name) }, value: (id: string) => streams[id]?.species?.[name]?.value })));
  if (!all.some((s) => s.mass_fractions)) return rows;
  return [...rows, ...components.map((c) => ({
    key: "mass_fraction", quantity: null, component: c, value: (id: string) => streams[id]?.mass_fractions?.[c.id] }))];
}
