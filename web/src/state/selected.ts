import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "./RunProvider";
import { freshness, type Freshness } from "./runIdentity";

export type Boundary = { unit: string; inlet: string; outlet: string };
export type Base = { doc: Flowsheet; results: RunResults; runId: number };

export function preview(doc: Flowsheet, unit: string, base?: Base): Boundary | string {
  const heater = doc.units.find(u => u.id === unit);
  if (!heater) return "command_status.gone";
  if (heater.type !== "heater" || heater.thermo || doc.study || doc.thermo.package === "PITZER") return "scope.heater";
  const inputs = doc.streams.filter(s => s.to.unit === unit);
  const outputs = doc.streams.filter(s => s.from.unit === unit);
  if (inputs.length !== 1 || outputs.length !== 1) return "scope.connections";
  const downstream = new Set([outputs[0].to.unit]);
  for (const id of downstream) {
    if (id === unit) return "scope.loop";
    for (const s of doc.streams) if (s.from.unit === id) downstream.add(s.to.unit);
  }
  const inlet = inputs[0].id;
  const state = base?.results.streams[inlet];
  if (!base || !state || freshness(base.doc, doc).streams.has(inlet)) return "scope.stale";
  if (!state.molar_enthalpy || !state.molar_flow?.value || state.solids) return "scope.fluid";
  return { unit, inlet, outlet: outputs[0].id };
}

/** The overlay never becomes the source of another boundary or of a plant balance. */
export function overlay(base: Base, delta: RunResults, scope: Boundary, executed?: string[]): RunResults {
  const { unit, outlet } = scope;
  if (executed?.length !== 1 || executed[0] !== unit || !delta.units[unit] || !delta.streams[outlet]
    || !delta.traces?.[unit] || Object.keys(delta.units).length !== 1 || Object.keys(delta.streams).length !== 1
    || delta.balance || !delta.converged) throw new Error("Unexpected selected run response");
  return {
    engine: delta.engine, engine_version: delta.engine_version, converged: true, timestamp: delta.timestamp,
    units: { ...base.results.units, ...delta.units }, streams: { ...base.results.streams, ...delta.streams },
    traces: delta.traces,
  };
}

export function scopedMarks(base: Base, scope: Boundary, solved: Flowsheet, doc: Flowsheet): Freshness {
  const original = freshness(base.doc, doc);
  const change = freshness(solved, doc);
  const units = new Set(original.units);
  const streams = new Set(original.streams);
  if (change.units.has(scope.unit)) units.add(scope.unit);
  else units.delete(scope.unit);
  if (change.streams.has(scope.outlet)) streams.add(scope.outlet);
  else streams.delete(scope.outlet);
  return { status: change.status === "stale" ? "stale" : "partial", units, streams };
}
