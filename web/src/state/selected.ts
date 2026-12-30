import type { EngineResult } from "@/engine/bootstrap";
import type { ScopePlan } from "@/engine/protocol";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "./RunProvider";
import { freshness, type Freshness } from "./runIdentity";

export type Base = { doc: Flowsheet; results: RunResults; runId: number; inletDetails?: EngineResult["inlet_details"] };

const same = (a: string[], b?: string[]) => a.length === b?.length && a.every((id, i) => id === b[i]);

/** Compare the published delta and execution order with the confirmed preview. */
export function overlay(previous: RunResults | undefined, delta: RunResults, scope: ScopePlan, answer: EngineResult): RunResults {
  const { units, streams, recycles } = scope;
  const local = (ids: string[], records?: Record<string, unknown>) => Object.keys(records ?? {}).every(id => ids.includes(id));
  if (JSON.stringify(scope) !== JSON.stringify(answer.plan) || !same(units, answer.executed)
    || !local(units, delta.units) || !local([...units, ...recycles], delta.traces) || !local(units, delta.profiles)
    || !local(streams.map(id => "stream/" + id), answer.traces)
    || Object.keys(delta.streams).length !== streams.length || !local(streams, delta.streams)
    || delta.balance || delta.study || !delta.converged
    || previous && (previous.engine !== delta.engine || previous.engine_version !== delta.engine_version)) {
    throw new Error("Unexpected scoped run response");
  }
  const retained = <T>(records: Record<string, T> | undefined, ids: string[]) =>
    Object.fromEntries(Object.entries(records ?? {}).filter(([id]) => !ids.includes(id)));
  return {
    engine: delta.engine, engine_version: delta.engine_version, converged: true, timestamp: delta.timestamp,
    units: { ...retained(previous?.units, units), ...delta.units },
    streams: { ...previous?.streams, ...delta.streams },
    profiles: { ...retained(previous?.profiles, units), ...delta.profiles },
    traces: { ...retained(previous?.traces, [...units, ...recycles]), ...delta.traces },
  };
}

/** Retain the freshness of other branches and invalidate material descendants. */
export function scopedMarks(before: Freshness, scope: ScopePlan, doc: Flowsheet): Freshness {
  const units = new Set(before.units);
  const streams = new Set(before.streams);
  const after = new Set(scope.outlets);
  const links = new Map<string, typeof doc.streams>();
  const targets = new Map(doc.streams.map(s => [s.id, s.to.unit]));
  for (const s of doc.streams) {
    const outgoing = links.get(s.from.unit) ?? [];
    outgoing.push(s);
    links.set(s.from.unit, outgoing);
  }
  for (const sid of after) {
    const target = targets.get(sid);
    if (target === undefined || scope.units.includes(target)) continue;
    units.add(target);
    for (const s of links.get(target) ?? []) {
      streams.add(s.id);
      after.add(s.id);
    }
  }
  for (const uid of scope.units) units.delete(uid);
  for (const sid of scope.streams) streams.delete(sid);
  return { status: "partial", units, streams };
}

export function afterEdit(marks: Freshness, solved: Flowsheet, doc: Flowsheet): Freshness {
  const change = freshness(solved, doc);
  return {
    status: change.status === "stale" ? "stale" : "partial",
    units: new Set([...marks.units, ...change.units]),
    streams: new Set([...marks.streams, ...change.streams]),
  };
}
