/**
 * Equipment list (T281) and line list (T282) of the last run. Operating values come from the
 * solved streams around each unit or on each line; design values add the margins the user sets
 * (pressure as a share of the operating gauge pressure, temperature as a difference), D156.
 */
import type { Flowsheet, Quantity } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

export const ATMOSPHERE = 101325;

export interface Margins {
  /** Design gauge pressure = (1 + pressure) × highest operating gauge pressure, at least `minimum_pressure` above it. */
  pressure: number;
  minimum_pressure: number;
  /** Design temperature = highest operating temperature + temperature. */
  temperature: number;
}

export const DEFAULT_MARGINS: Margins = { pressure: 0.1, minimum_pressure: 1e5, temperature: 25 };

export interface EquipmentRow {
  tag: string; type: string; service?: string;
  temperature_min?: number; temperature_max?: number; pressure_max?: number;
  design_temperature?: number; design_pressure?: number;
  /** Each duty by its result name: a column has a condenser and a reboiler, which must not be added up. */
  duties: { name: string; value: number }[]; power?: number;
}

export interface LineRow {
  line: string; from: string; to: string; phase: "liquid" | "vapour" | "two_phase" | "unknown";
  temperature?: number; pressure?: number; mass_flow?: number; volumetric_flow?: number; density?: number;
  design_temperature?: number; design_pressure?: number;
}

/** Design gauge pressure and temperature from the highest operating values (absolute pressure in, gauge out). */
export function design(pressure: number | undefined, temperature: number | undefined, m: Margins) {
  const gauge = pressure === undefined ? undefined : Math.max(pressure - ATMOSPHERE, 0);
  return {
    design_pressure: gauge === undefined ? undefined : Math.max(gauge * (1 + m.pressure), gauge + m.minimum_pressure),
    design_temperature: temperature === undefined ? undefined : temperature + m.temperature,
  };
}

const value = (q?: Quantity) => q?.value;
const defined = (xs: (number | undefined)[]) => xs.filter((x): x is number => x !== undefined && Number.isFinite(x));

export function equipmentList(doc: Flowsheet, results: RunResults, m: Margins): EquipmentRow[] {
  return doc.units.filter((u) => u.type !== "feed" && u.type !== "product").map((u) => {
    const states = doc.streams.filter((s) => s.to.unit === u.id || s.from.unit === u.id).map((s) => results.streams[s.id]).filter(Boolean);
    const temperatures = defined(states.map((s) => value(s.temperature)));
    const pressures = defined(states.map((s) => value(s.pressure)));
    const own = results.units[u.id] ?? {};
    const duties = Object.entries(own).filter(([k]) => k === "duty" || k.endsWith("_duty")).map(([name, q]) => ({ name, value: Math.abs(q.value) }));
    const row: EquipmentRow = { tag: u.id, type: u.type, service: u.label,
      temperature_min: temperatures.length ? Math.min(...temperatures) : undefined,
      temperature_max: temperatures.length ? Math.max(...temperatures) : undefined,
      pressure_max: pressures.length ? Math.max(...pressures) : undefined,
      duties,
      power: own.power ? Math.abs(own.power.value) : undefined };
    return { ...row, ...design(row.pressure_max, row.temperature_max, m) };
  });
}

export function lineList(doc: Flowsheet, results: RunResults, m: Margins): LineRow[] {
  return doc.streams.filter((s) => results.streams[s.id]).map((s) => {
    const r = results.streams[s.id];
    const vf = value(r.vapor_fraction);
    const phase = vf === undefined ? "unknown" : vf <= 1e-9 ? "liquid" : vf >= 1 - 1e-9 ? "vapour" : "two_phase";
    const row: LineRow = { line: s.label ? `${s.id} · ${s.label}` : s.id, from: s.from.unit, to: s.to.unit, phase,
      temperature: value(r.temperature), pressure: value(r.pressure), mass_flow: value(r.mass_flow),
      volumetric_flow: value(r.volumetric_flow), density: value(r.density) };
    return { ...row, ...design(row.pressure, row.temperature, m) };
  });
}
