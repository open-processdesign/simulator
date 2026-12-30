import type { Flowsheet, StudyVariable, ThermoPackage } from "@/opd/types";

export interface RunIdentity {
  id: number;
  document: string;
  revision: number;
  scope: "full" | (import("@/engine/protocol").ScopePlan & {
    runId?: number; sources?: Record<"units" | "streams", Record<string, number>>;
  });
  startedAt: string;
  finishedAt?: string;
  method: ThermoPackage;
  basis: "SI";
  state: "running" | "succeeded" | "failed" | "cancelled";
}

export type RunStatus = "idle" | "running" | "solved" | "partial" | "stale" | "failed" | "cancelled";

const physical = (doc: Flowsheet) => ({
  global: [doc.components, doc.thermo, doc.study, doc.study && doc.economics],
  units: doc.units.map(({ label: _label, ...unit }) => unit),
  streams: doc.streams.map(({ label: _label, ...stream }) => stream),
});
const encode = JSON.stringify;
export const runInput = (doc: Flowsheet): string => encode(physical(doc));
const unitKey = (id: string) => "u:" + id;
const streamKey = (id: string) => "s:" + id;

export type Freshness = { units: ReadonlySet<string>; streams: ReadonlySet<string>; status: "solved" | "partial" | "stale" };
export const fresh: Freshness = { units: new Set(), streams: new Set(), status: "solved" };

function references(value: unknown, found: (id: string) => void) {
  if (typeof value === "string") found(value);
  else if (value && typeof value === "object") Object.values(value).forEach((entry) => references(entry, found));
}

/** Follow both versions of the graph so a removed connection cannot hide a dependent. */
export function freshness(before: Flowsheet, after: Flowsheet): Freshness {
  const a = physical(before);
  const b = physical(after);
  if (encode(a) === encode(b)) return fresh;
  const all = (): Freshness => ({
    units: new Set([...a.units, ...b.units].map(({ id }) => id)),
    streams: new Set([...a.streams, ...b.streams].map(({ id }) => id)),
    status: "stale",
  });
  if (encode(a.global) !== encode(b.global)) return all();

  const links = new Map<string, Set<string>>();
  const link = (from: string, to: string) => {
    if (!links.has(from)) links.set(from, new Set());
    links.get(from)!.add(to);
  };
  const couple = (left: string, right: string) => { link(left, right); link(right, left); };
  for (const doc of [before, after]) {
    const units = new Set(doc.units.map(({ id }) => id));
    const streams = new Set(doc.streams.map(({ id }) => id));
    for (const { id, from, to } of doc.streams) {
      link(unitKey(from.unit), streamKey(id));
      link(streamKey(id), unitKey(to.unit));
    }
    // Unit options can refer to other objects, e.g. a heat or stream reference.
    // Where direction is unspecified, conservatively keep the two sides together.
    for (const unit of doc.units) references(unit.options, (id) => {
      if (streams.has(id)) couple(streamKey(id), unitKey(unit.id));
      if (units.has(id)) couple(unitKey(id), unitKey(unit.id));
    });
  }
  const touched = new Set<string>();
  const oldUnits = new Map(a.units.map((unit) => [unit.id, unit]));
  const newUnits = new Map(b.units.map((unit) => [unit.id, unit]));
  for (const id of new Set([...oldUnits.keys(), ...newUnits.keys()])) {
    if (encode(oldUnits.get(id)) !== encode(newUnits.get(id))) touched.add(unitKey(id));
  }
  const oldStreams = new Map(a.streams.map((stream) => [stream.id, stream]));
  const newStreams = new Map(b.streams.map((stream) => [stream.id, stream]));
  for (const id of new Set([...oldStreams.keys(), ...newStreams.keys()])) {
    const old = oldStreams.get(id);
    const next = newStreams.get(id);
    if (encode(old) === encode(next)) continue;
    touched.add(streamKey(id));
    const topology = encode([old?.from, old?.to]) !== encode([next?.from, next?.to]);
    for (const stream of [old, next]) {
      if (!stream) continue;
      if (topology || oldUnits.get(stream.from.unit)?.type === "feed" || newUnits.get(stream.from.unit)?.type === "feed") {
        touched.add(unitKey(stream.from.unit));
      }
    }
  }
  // Reordering existing objects can affect positional specifications.
  const reordered = (left: ReadonlyMap<string, unknown>, right: ReadonlyMap<string, unknown>) =>
    encode([...left.keys()].filter((id) => right.has(id))) !== encode([...right.keys()].filter((id) => left.has(id)));
  if (!touched.size || reordered(oldUnits, newUnits) || reordered(oldStreams, newStreams)) return all();
  const key = (v: StudyVariable) =>
    v.kind === "unit" && newUnits.has(v.id) ? unitKey(v.id)
      : v.kind === "stream" && newStreams.has(v.id) ? streamKey(v.id) : undefined;
  const study = after.study;
  const pairs = [
    ...(study?.sets ?? []).map(({ source, destination }) => [source, destination]),
    ...(study?.adjust ?? []).map(({ variable, observe }) => [variable, observe]),
    ...(study?.optimize?.variables ?? []).map(({ variable }) => [variable, study!.optimize!.objective]),
  ];
  if (study?.formulas?.length || study?.optimize?.constraints?.length) return all();
  for (const [left, right] of pairs) {
    const source = key(left);
    const target = key(right);
    if (!source || !target) return all();
    couple(source, target);
  }
  // Adding to a Set during iteration visits each reachable vertex once, including recycle loops.
  for (const node of touched) for (const dependent of links.get(node) ?? []) touched.add(dependent);
  const units = new Set<string>();
  const streams = new Set<string>();
  for (const node of touched) (node.startsWith("u:") ? units : streams).add(node.slice(2));
  const partial = a.units.some(({ id }) => !units.has(id)) || a.streams.some(({ id }) => !streams.has(id));
  return { units, streams, status: partial ? "partial" : "stale" };
}
