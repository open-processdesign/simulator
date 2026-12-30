import type { EngineResult } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "./RunProvider";
import { fresh, freshness, type Freshness } from "./runIdentity";

export type Boundary = { unit: string; inlets: string[]; outlets: string[] };
export type Base = { doc: Flowsheet; results: RunResults; runId: number; inletDetails?: EngineResult["inlet_details"] };

export function boundaryFor(doc: Flowsheet, unit: string): Boundary | undefined {
  const selected = doc.units.find(u => u.id === unit);
  if (!selected || selected.type === "feed" || selected.type === "product") return;
  return {
    unit,
    inlets: doc.streams.filter(s => s.to.unit === unit).map(s => s.id),
    outlets: doc.streams.filter(s => s.from.unit === unit).map(s => s.id),
  };
}

/** A selected response must match the boundary before it can be displayed. */
export function overlay(base: Base | undefined, delta: RunResults, scope: Boundary, executed?: string[]): RunResults {
  const { unit, outlets } = scope;
  const local = (records?: Record<string, unknown>) => Object.keys(records ?? {}).every(id => id === unit);
  if (executed?.length !== 1 || executed[0] !== unit || !local(delta.units) || !local(delta.traces)
    || !local(delta.profiles) || Object.keys(delta.streams).length !== outlets.length
    || outlets.some(id => !Object.hasOwn(delta.streams, id)) || delta.balance || delta.study || !delta.converged
    || base && (base.results.engine !== delta.engine || base.results.engine_version !== delta.engine_version)) {
    throw new Error("Unexpected selected run response");
  }
  const units = { ...base?.results.units };
  const profiles = { ...base?.results.profiles };
  delete units[unit];
  delete profiles[unit];
  return {
    engine: delta.engine, engine_version: delta.engine_version, converged: true, timestamp: delta.timestamp,
    units: { ...units, ...delta.units }, streams: { ...base?.results.streams, ...delta.streams },
    profiles: { ...profiles, ...delta.profiles }, traces: delta.traces,
  };
}

export function scopedMarks(base: Base | undefined, scope: Boundary, solved: Flowsheet, doc: Flowsheet): Freshness {
  const original = base ? freshness(base.doc, doc) : fresh;
  const change = freshness(solved, doc);
  const units = new Set(original.units);
  const streams = new Set(original.streams);
  if (change.units.has(scope.unit)) units.add(scope.unit);
  else units.delete(scope.unit);
  for (const outlet of scope.outlets) {
    if (change.streams.has(outlet)) streams.add(outlet);
    else streams.delete(outlet);
  }
  return { status: change.status === "stale" ? "stale" : "partial", units, streams };
}
