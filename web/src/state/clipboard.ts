import type { Component, Flowsheet, Stream, StreamState, Unit, UnitLayout } from "@/opd/types";
import { unitDef } from "@/flowsheet/catalog";
import { pathTo, putInSheet, subsOf, unitsInside, type Subflowsheet } from "@/subflowsheets/model";
import { defaultPosition, nextId } from "./flowsheet";
import { detachedFeedState, withDetachedFeedState } from "./feedState";

/** Copied units with their inputs, and the streams that connect them to each other (T142A). */
export interface Clip {
  units: Unit[];
  streams: Stream[];
  layout: Record<string, UnitLayout>;
  components?: Component[];
  /** Whole subflowsheets among them (T275). */
  subflowsheets?: Subflowsheet[];
}

export function copyUnits(doc: Flowsheet, ids: Iterable<string>, blocks: string[] = []): Clip | null {
  const chosen = new Set([...ids, ...blocks.flatMap((id) => [...unitsInside(doc, id)])]);
  const subs = subsOf(doc).filter((s) => pathTo(doc, s.id).some((p) => blocks.includes(p.id)))
    .map(({ parent, ...s }) => (blocks.includes(s.id) || !parent ? s : { ...s, parent }));
  const units = doc.units.filter((u) => chosen.has(u.id));
  if (!units.length) return null;
  const streams = doc.streams.filter((s) => chosen.has(s.from.unit) && chosen.has(s.to.unit));
  return structuredClone({
    units: units.map((u) => withDetachedFeedState(u, detachedFeedState(u) ??
      doc.streams.find((s) => s.from.unit === u.id && !chosen.has(s.to.unit))?.state)),
    streams,
    components: doc.components,
    layout: Object.fromEntries(units.map((u) => [u.id, doc.layout?.[u.id] ?? defaultPosition(doc.units.indexOf(u))])),
    ...(subs.length ? { subflowsheets: subs } : {}),
  });
}

/** A component id can mean a different substance in another process. */
function pastedState(state: StreamState | undefined, componentIds: Map<string, string>): StreamState | undefined {
  if (!state?.mole_fractions) return state;
  const mole_fractions: Record<string, number> = {};
  for (const [id, fraction] of Object.entries(state.mole_fractions)) {
    const match = componentIds.get(id);
    if (match !== undefined) mole_fractions[match] = fraction;
  }
  return { ...state, mole_fractions };
}

/** The document with the copies added under new ids to `sheet`, moved by `offset`; `ids` are the new units and `subs` the new blocks there. */
export function pasteUnits(doc: Flowsheet, clip: Clip, offset: number, sheet?: string | null): { doc: Flowsheet; ids: string[]; subs: string[] } {
  const { units, streams, layout, subflowsheets = [] } = structuredClone(clip);
  const names = new Map<string, string>();
  const taken = doc.units.map((u) => u.id);
  for (const u of units) {
    const id = nextId(unitDef(u.type)?.prefix ?? "U", taken);
    taken.push(id);
    names.set(u.id, id);
  }
  const lines = doc.streams.map((s) => s.id);
  const componentIds = new Map<string, string>();
  for (const source of clip.components ?? doc.components) {
    const match = doc.components.find((c) => source.cas ? c.cas === source.cas
      : c.id === source.id && c.name === source.name && !c.cas
        && JSON.stringify(c.user) === JSON.stringify(source.user)
        && JSON.stringify(c.petroleum) === JSON.stringify(source.petroleum));
    if (match) componentIds.set(source.id, match.id);
  }
  const copies = streams.map((s) => {
    const id = nextId("S", lines, "");
    lines.push(id);
    // The copy may come from another process: keep only components this one has.
    const state = pastedState(s.state, componentIds);
    return { ...s, id, from: { ...s.from, unit: names.get(s.from.unit)! }, to: { ...s.to, unit: names.get(s.to.unit)! }, ...(state ? { state } : {}) };
  });
  const blocks = new Map<string, string>();
  const takenSubs = subsOf(doc).map((s) => s.id);
  for (const s of subflowsheets) { const id = nextId("SUB", takenSubs); takenSubs.push(id); blocks.set(s.id, id); }
  const tops = subflowsheets.filter((s) => !s.parent).map((s) => blocks.get(s.id)!);
  const held = new Set(subflowsheets.flatMap((s) => s.units));
  const ids = units.filter((u) => !held.has(u.id)).map((u) => names.get(u.id)!);
  const base = putInSheet(doc, sheet, ids);
  const added = subflowsheets.map((s): Subflowsheet => {
    const parent = s.parent ? blocks.get(s.parent) : sheet ?? undefined;
    return { ...s, id: blocks.get(s.id)!, units: s.units.map((u) => names.get(u)!), ...(parent ? { parent } : {}),
      at: s.parent ? s.at : { x: s.at.x + offset, y: s.at.y + offset }, ...(s.ports ? { ports: s.ports.map((p) => ({ ...p, unit: names.get(p.unit)! })) } : {}) };
  });
  return {
    ids, subs: tops,
    doc: {
      ...base,
      ...(added.length ? { subflowsheets: [...subsOf(base), ...added] } : {}),
      units: [...doc.units, ...units.map((u) => ({
        ...withDetachedFeedState(u, pastedState(detachedFeedState(u), componentIds)),
        id: names.get(u.id)!,
      }))],
      streams: [...doc.streams, ...copies],
      layout: { ...doc.layout, ...Object.fromEntries(units.map((u) => {
        const at = layout[u.id];
        const { plant: _own, ...drawn } = at; // a copy finds its own place in the plant
        return [names.get(u.id)!, { ...drawn, x: at.x + offset, y: at.y + offset }];
      })) },
    },
  };
}
