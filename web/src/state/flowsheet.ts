import { specUnit, unitDef } from "@/flowsheet/catalog";
import type { SafetyRecord } from "@/safety/record";
import { pruneNotes, type DrawingRecord } from "@/drawing/model";
import { insertBlock } from "@/subflowsheets/blocks";
import { pruneSubs, putInSheet, type Subflowsheet } from "@/subflowsheets/model";
import { prunePid, type PidRecord } from "@/pid/model";
import { pasteUnits, type Clip } from "./clipboard";
import { detachedFeedState, filterFeedComponents, withDetachedFeedState } from "./feedState";
import { hasAutomaticMethod, makeId, withAutomaticMethod, type BinaryParameter, type Component, type CorrelatedProperty, type EconomicsInputs, type Flowsheet, type FlowsheetStudy, type PropertyCorrelation, type Quantity, type SolidFlow, type StreamState, type KValue, type Thermo, type ThermoPackage, type UnitLayout, type UserProperties } from "@/opd/types";
import { retag } from "./tags";
import { applyPackage, enteredPressure, methodSuggestion } from "./propertyMethod";

type StateField = "temperature" | "pressure" | "molar_flow" | "vapor_fraction";
export type Endpoint = { unit: string; port: string };

export type FlowsheetAction =
  | { type: "add_component"; name: string; cas: string; formula?: string }
  /** Petroleum cuts, and their mole fractions as the composition of a stream if one is named. */
  | { type: "add_cuts"; components: Component[]; fractions: Record<string, number>; stream?: string }
  /** A component with entered or estimated constants; an id replaces that component's data. */
  | { type: "set_own_component"; id?: string; name: string; formula?: string; user: UserProperties }
  /** The equation of one property; null returns to the database or estimate. */
  | { type: "set_correlation"; id: string; property: CorrelatedProperty; correlation: PropertyCorrelation | null }
  | { type: "remove_component"; id: string }
  /** `henry` also sets the dissolved gases. */
  | { type: "set_package"; package: ThermoPackage; henry?: string[] }
  | { type: "choose_automatic_package" }
  /** Dissolved gases that follow Henry's law. */
  | { type: "set_henry"; components: string[] }
  /** Gives a unit its own property method, or takes it away. */
  | { type: "set_unit_thermo"; id: string; thermo: Thermo | undefined }
  /** An edit of the property method, applied to the one of a unit. */
  | { type: "in_unit"; id: string; action: FlowsheetAction }
  | { type: "set_enthalpy"; package: ThermoPackage | undefined }
  | { type: "set_k_values"; rows: KValue[] }
  | { type: "set_kij"; i: string; j: string; value: number }
  | { type: "clear_kij"; i: string; j: string }
  /** A user binary parameter. `directional` (e.g. NRTL b_ij) keeps i→j distinct from j→i. */
  | { type: "set_binary"; i: string; j: string; name: string; value: number; directional?: boolean }
  /** Fitted parameters; each replaces the entries of the same name and pair. */
  | { type: "set_parameters"; parameters: BinaryParameter[] }
  /** Remove every user binary parameter of a pair (back to database values). */
  | { type: "clear_pair"; i: string; j: string }
  | { type: "replace"; doc: Flowsheet }
  | { type: "add_unit"; unitType: string; x: number; y: number; symbol?: string;
    /** Connect the new unit to a free outlet, or put it into a stream. */
    after?: Endpoint; into?: string;
    /** The open subflowsheet, which gets the unit. */
    sheet?: string | null }
  | { type: "remove_unit"; id: string }
  /** Copies of units and the streams between them, moved by `offset` on the drawing. */
  | { type: "paste"; clip: Clip; offset: number; sheet?: string | null }
  | { type: "move_unit"; id: string; x: number; y: number }
  /** Drawing only: equipment subtype and colour of a unit; null returns to the default. */
  | { type: "set_place"; /** One unit, or all of them to put everything back. */ id: string | null; place: UnitLayout["plant"] | null }
  | { type: "set_look"; id: string; symbol?: string | null; color?: string | null }
  | { type: "set_label"; id: string; label: string }
  | { type: "set_name"; name: string }
  /** New tags for units, all at once (T273). */
  | { type: "retag"; mapping: Record<string, string> }
  /** The whole study block; undefined removes it. */
  | { type: "set_study"; study: FlowsheetStudy | undefined }
  | { type: "set_economics"; input: Partial<EconomicsInputs> }
  /** Parts of the safety record; undefined removes a part. */
  | { type: "set_safety"; input: Partial<SafetyRecord> }
  /** Instruments and valves of the P&ID drawing. */
  | { type: "set_pid"; pid: PidRecord }
  /** Layers, notes, callouts and dimensions of the drawing. */
  | { type: "set_drawing"; drawing: DrawingRecord }
  /** Subflowsheets of the drawing (T275); `drawing` too when notes move with them. */
  | { type: "set_subflowsheets"; subflowsheets?: Subflowsheet[]; drawing?: DrawingRecord }
  /** A saved block (T276) put in as a new subflowsheet. */
  | { type: "insert_block"; block: Flowsheet; at: { x: number; y: number }; sheet: string | null }
  | { type: "set_options"; id: string; options: Record<string, unknown> }
  | { type: "set_spec"; id: string; name: string; quantity: Quantity | null; exclusive?: string[] }
  | { type: "connect"; from: Endpoint; to: Endpoint }
  | { type: "reconnect"; id: string; end: "from" | "to"; port: Endpoint }
  | { type: "remove_stream"; id: string }
  | { type: "set_solids"; id: string; solids: Record<string, SolidFlow> }
  | { type: "set_stream_state"; id: string; field: StateField; quantity: Quantity | null; exclusive?: StateField[] }
  /** Conditions of several feeds at once, from a table (T1025); one step to undo. */
  | { type: "set_feeds"; states: Record<string, StreamState> }
  | { type: "set_feed_state"; id: string; state: StreamState }
  | { type: "add_feed_component"; id: string; component: { id: string } | { cas: string; name: string; formula?: string } }
  | { type: "set_composition"; id: string; fractions: Record<string, number> | null; molar_flow?: Quantity };

/** Drops what the drawing keeps about units and streams that are gone. */
const pruned = (doc: Flowsheet) => pruneSubs(pruneNotes(prunePid(doc)));

/** Next free id of the form `${prefix}-${n}` / `${prefix}${n}`. */
export function nextId(prefix: string, taken: Iterable<string>, separator = "-"): string {
  const used = new Set(taken);
  for (let n = 1; ; n++) if (!used.has(`${prefix}${separator}${n}`)) return `${prefix}${separator}${n}`;
}

export function withCorrelation(doc: Flowsheet, id: string, property: CorrelatedProperty, correlation: PropertyCorrelation | null): Flowsheet {
  return { ...doc, components: doc.components.map((c) => {
    if (c.id !== id) return c;
    const { correlations = [], ...rest } = c;
    const next = [...correlations.filter((e) => e.property !== property), ...(correlation ? [correlation] : [])];
    return next.length ? { ...rest, correlations: next } : rest;
  }) };
}

/** Can a stream go from `from` to `to`? (outlet → inlet, both free, different units) */
export function canConnect(doc: Flowsheet, from: Endpoint, to: Endpoint, except?: string): boolean {
  if (from.unit === to.unit) return false;
  const src = doc.units.find((u) => u.id === from.unit);
  const dst = doc.units.find((u) => u.id === to.unit);
  if (!src || !dst) return false;
  if (!unitDef(src.type)?.outlets.includes(from.port) || !unitDef(dst.type)?.inlets.includes(to.port)) return false;
  return !doc.streams.some(
    (s) => s.id !== except && ((s.from.unit === from.unit && s.from.port === from.port) || (s.to.unit === to.unit && s.to.port === to.port)),
  );
}

function mapUnit(doc: Flowsheet, id: string, f: (u: Flowsheet["units"][number]) => Flowsheet["units"][number]): Flowsheet {
  return { ...doc, units: doc.units.map((u) => (u.id === id ? f(u) : u)) };
}

function mapStreamState(doc: Flowsheet, id: string, f: (s: StreamState) => StreamState): Flowsheet {
  return { ...doc, streams: doc.streams.map((s) => (s.id === id ? { ...s, state: f(s.state ?? {}) } : s)) };
}

function mapFeedState(doc: Flowsheet, id: string, update: (state: StreamState) => StreamState): Flowsheet {
  const unit = doc.units.find((u) => u.id === id);
  if (unit?.type !== "feed") return doc;
  const stream = doc.streams.find((s) => s.from.unit === id);
  if (stream) return mapStreamState(doc, stream.id, update);
  return mapUnit(doc, id, (u) => withDetachedFeedState(u, update(detachedFeedState(u) ?? {})));
}

/** Move input state between a feed and its line in the same history step. */
function connect(doc: Flowsheet, from: Endpoint, to: Endpoint): Flowsheet {
  if (!canConnect(doc, from, to)) return doc;
  const id = nextId("S", doc.streams.map((s) => s.id), "");
  const unit = doc.units.find((u) => u.id === from.unit)!;
  const state = detachedFeedState(unit);
  const next = state ? mapUnit(doc, unit.id, (u) => withDetachedFeedState(u, undefined)) : doc;
  return { ...next, streams: [...doc.streams, { id, from, to, ...(state ? { state } : {}) }] };
}

function dropStreams(doc: Flowsheet, drop: (stream: Flowsheet["streams"][number]) => boolean): Flowsheet {
  const detached = new Map(doc.streams.filter(drop).map((s) => [s.from.unit, s.state]));
  return {
    ...doc,
    units: doc.units.map((u) => detached.has(u.id) ? withDetachedFeedState(u, detached.get(u.id)) : u),
    streams: doc.streams.filter((s) => !drop(s)),
  };
}

const samePair = (p: BinaryParameter, i: string, j: string) =>
  (p.i === i && p.j === j) || (p.i === j && p.j === i);

/** Where a unit without a saved position is drawn. */
function thermoWithout(thermo: Thermo, id: string): Thermo {
  return {
    ...thermo,
    binary_parameters: (thermo.binary_parameters ?? []).filter((p) => p.i !== id && p.j !== id),
    ...(thermo.henry_components ? { henry_components: thermo.henry_components.filter((c) => c !== id) } : {}),
    ...(thermo.k_values ? { k_values: thermo.k_values.filter((row) => row.component !== id) } : {}),
  };
}

export const defaultPosition = (index: number) => ({ x: 80 + 160 * index, y: 120 });

/** Pure reducer over the OPD document; the UI never edits the document any other way. */
export function flowsheetReducer(doc: Flowsheet, action: FlowsheetAction): Flowsheet {
  if (action.type === "choose_automatic_package") {
    return doc.assignment ? doc : applyAutomaticMethod(withAutomaticMethod(doc, true));
  }
  const edited = editFlowsheet(doc, action);
  if (action.type === "set_package") return withAutomaticMethod(edited, false);
  if (action.type === "replace" || edited === doc || !hasAutomaticMethod(doc)) return edited;
  // Replacing drawing data also preserves editor preferences.
  const next = withAutomaticMethod(edited, true);
  if (next.components !== doc.components ||
      ((next.units !== doc.units || next.streams !== doc.streams) && enteredPressure(next) !== enteredPressure(doc))) {
    return applyAutomaticMethod(next);
  }
  return next;
}

function applyAutomaticMethod(doc: Flowsheet): Flowsheet {
  const suggestion = methodSuggestion(doc);
  return suggestion ? { ...doc, thermo: applyPackage(doc.thermo, suggestion.package, suggestion.henry ?? []) } : doc;
}

function editFlowsheet(doc: Flowsheet, action: Exclude<FlowsheetAction, { type: "choose_automatic_package" }>): Flowsheet {
  switch (action.type) {
    case "add_component": {
      if (doc.components.some((c) => c.cas === action.cas)) return doc;
      const id = makeId(action.name, doc.components.map((c) => c.id));
      const component = { id, name: action.name, cas: action.cas, ...(action.formula ? { formula: action.formula } : {}) };
      return { ...doc, components: [...doc.components, component] };
    }
    case "add_cuts": {
      const taken = doc.components.map((c) => c.id);
      const ids: Record<string, string> = {};
      const cuts = action.components.map((c) => {
        ids[c.id] = taken.includes(c.id) ? nextId("cut", taken) : c.id;
        taken.push(ids[c.id]);
        return { ...c, id: ids[c.id] };
      });
      const next = { ...doc, components: [...doc.components, ...cuts] };
      if (!action.stream) return next;
      const mole_fractions = Object.fromEntries(Object.entries(action.fractions).map(([id, x]) => [ids[id], x]));
      return mapStreamState(next, action.stream, (st) => ({ ...st, mole_fractions }));
    }
    case "set_own_component": {
      const { name, formula, user } = action;
      const data = { name, ...(formula ? { formula } : {}), user };
      if (action.id) return { ...doc, components: doc.components.map((c) => (c.id === action.id ? { id: c.id, ...data, ...(c.correlations ? { correlations: c.correlations } : {}) } : c)) };
      return { ...doc, components: [...doc.components, { id: makeId(name, doc.components.map((c) => c.id)), ...data }] };
    }
    case "set_correlation":
      return withCorrelation(doc, action.id, action.property, action.correlation);
    case "remove_component": {
      const { id } = action;
      return {
        ...doc,
        components: doc.components.filter((c) => c.id !== id),
        thermo: thermoWithout(doc.thermo, id),
        units: doc.units.map((u) => {
          const state = detachedFeedState(u);
          const filtered = filterFeedComponents(state, (key) => key !== id);
          const next = state === filtered ? u : withDetachedFeedState(u, filtered);
          return u.thermo ? { ...next, thermo: thermoWithout(u.thermo, id) } : next;
        }),
        // Compositions that mention the component lose that entry; the engine then reports
        // fractions that no longer add up to 1 on the affected stream.
        streams: doc.streams.map((s) => {
          if (!s.state?.mole_fractions || !(id in s.state.mole_fractions)) return s;
          const { [id]: _removed, ...rest } = s.state.mole_fractions;
          return { ...s, state: { ...s.state, mole_fractions: rest } };
        }),
      };
    }
    case "set_unit_thermo":
      return mapUnit(doc, action.id, ({ thermo: _, ...unit }) => (action.thermo ? { ...unit, thermo: action.thermo } : unit));
    case "in_unit":
      return mapUnit(doc, action.id, (unit) => {
        if (!unit.thermo || action.action.type === "choose_automatic_package") return unit;
        return { ...unit, thermo: editFlowsheet({ ...doc, thermo: unit.thermo }, action.action).thermo };
      });
    case "set_enthalpy": {
      const { enthalpy: _, ...thermo } = doc.thermo;
      return { ...doc, thermo: action.package ? { ...thermo, enthalpy: action.package } : thermo };
    }
    case "set_k_values":
      return { ...doc, thermo: { ...doc.thermo, k_values: action.rows } };
    case "set_package":
      return { ...doc, thermo: applyPackage(doc.thermo, action.package, action.henry) };
    case "set_henry":
      return { ...doc, thermo: { ...doc.thermo, henry_components: action.components } };
    case "set_binary": {
      const matches = (p: BinaryParameter) =>
        p.name.toLowerCase() === action.name &&
        (action.directional ? p.i === action.i && p.j === action.j : samePair(p, action.i, action.j));
      const others = (doc.thermo.binary_parameters ?? []).filter((p) => !matches(p));
      const param: BinaryParameter = { i: action.i, j: action.j, name: action.name, value: action.value, source: "user" };
      return { ...doc, thermo: { ...doc.thermo, binary_parameters: [...others, param] } };
    }
    case "set_parameters": {
      const replaced = (p: BinaryParameter) => action.parameters.some((q) => q.name === p.name.toLowerCase() && samePair(p, q.i, q.j));
      const others = (doc.thermo.binary_parameters ?? []).filter((p) => !replaced(p));
      return { ...doc, thermo: { ...doc.thermo, binary_parameters: [...others, ...action.parameters] } };
    }
    case "clear_pair":
      return {
        ...doc,
        thermo: {
          ...doc.thermo,
          binary_parameters: (doc.thermo.binary_parameters ?? []).filter((p) => !samePair(p, action.i, action.j)),
        },
      };
    case "set_kij": {
      const others = (doc.thermo.binary_parameters ?? []).filter(
        (p) => !(p.name.toLowerCase() === "kij" && samePair(p, action.i, action.j)),
      );
      const param: BinaryParameter = { i: action.i, j: action.j, name: "kij", value: action.value, source: "user" };
      return { ...doc, thermo: { ...doc.thermo, binary_parameters: [...others, param] } };
    }
    case "clear_kij":
      return {
        ...doc,
        thermo: {
          ...doc.thermo,
          binary_parameters: (doc.thermo.binary_parameters ?? []).filter(
            (p) => !(p.name.toLowerCase() === "kij" && samePair(p, action.i, action.j)),
          ),
        },
      };
    case "replace":
      return action.doc;
    case "set_study": {
      const { study: _old, ...rest } = doc;
      return action.study ? { ...rest, study: action.study } : rest;
    }
    case "set_economics":
      return { ...doc, economics: { ...doc.economics, ...action.input } };
    case "set_safety":
      return { ...doc, safety: { ...doc.safety, ...action.input } };
    case "set_pid":
      return { ...doc, pid: action.pid };
    case "set_drawing":
      return { ...doc, drawing: action.drawing };
    case "set_subflowsheets": {
      const { subflowsheets: _old, ...rest } = doc;
      return { ...rest, ...(action.subflowsheets?.length ? { subflowsheets: action.subflowsheets } : {}), ...(action.drawing ? { drawing: action.drawing } : {}) };
    }
    case "insert_block":
      return insertBlock(doc, action.block, action.at, action.sheet)?.doc ?? doc;
    case "add_unit": {
      const def = unitDef(action.unitType);
      if (!def) return doc;
      const id = nextId(def.prefix, doc.units.map((u) => u.id));
      const added: Flowsheet = {
        ...putInSheet(doc, action.sheet, [id]),
        units: [...doc.units, { id, type: action.unitType,
          ...(def.start ? { specs: Object.fromEntries(Object.entries(def.start).map(([name, value]) => [name, { value, unit: specUnit(name) }])) } : {}) }],
        layout: { ...doc.layout, [id]: { x: action.x, y: action.y, ...(action.symbol ? { symbol: action.symbol } : {}) } },
      };
      const line = nextId("S", doc.streams.map((s) => s.id), "");
      const [inlet, outlet] = [def.inlets[0], def.outlets[0]];
      if (action.after && inlet && canConnect(added, action.after, { unit: id, port: inlet })) {
        return connect(added, action.after, { unit: id, port: inlet });
      }
      const cut = doc.streams.find((s) => s.id === action.into);
      if (cut && inlet && outlet) {
        // The old stream keeps its number and its feed conditions and now ends at the new unit.
        return { ...added, streams: [
          ...doc.streams.map((s) => (s === cut ? { ...s, to: { unit: id, port: inlet } } : s)),
          { id: line, from: { unit: id, port: outlet }, to: cut.to },
        ] };
      }
      return added;
    }
    case "paste":
      return pasteUnits(doc, action.clip, action.offset, action.sheet).doc;
    case "remove_unit": {
      const { [action.id]: _gone, ...layout } = doc.layout ?? {};
      return pruned(dropStreams({
        ...doc,
        units: doc.units.filter((u) => u.id !== action.id),
        layout,
      }, (s) => s.from.unit === action.id || s.to.unit === action.id));
    }
    case "move_unit":
      return { ...doc, layout: { ...doc.layout, [action.id]: { ...doc.layout?.[action.id], x: action.x, y: action.y } } };
    case "set_place": {
      if (action.id === null) return { ...doc, layout: Object.fromEntries(Object.entries(doc.layout ?? {}).map(([id, { plant: _gone, ...rest }]) => [id, rest])) };
      const index = doc.units.findIndex((u) => u.id === action.id);
      if (index < 0) return doc;
      const { plant: _old, ...rest }: UnitLayout = doc.layout?.[action.id] ?? defaultPosition(index);
      return { ...doc, layout: { ...doc.layout, [action.id]: action.place ? { ...rest, plant: action.place } : rest } };
    }
    case "set_look": {
      const index = doc.units.findIndex((u) => u.id === action.id);
      if (index < 0) return doc;
      const next: UnitLayout = { ...(doc.layout?.[action.id] ?? defaultPosition(index)) };
      for (const name of ["symbol", "color"] as const) {
        const value = action[name];
        if (value === null) delete next[name];
        else if (value !== undefined) next[name] = value;
      }
      return { ...doc, layout: { ...doc.layout, [action.id]: next } };
    }
    case "set_label":
      return mapUnit(doc, action.id, (u) => {
        const { label: _old, ...rest } = u;
        return action.label.trim() ? { ...rest, label: action.label.trim() } : rest;
      });
    case "retag":
      return retag(doc, action.mapping);
    case "set_name": {
      const name = action.name.trim();
      return name && name !== doc.name ? { ...doc, name } : doc;
    }
    case "set_options":
      return mapUnit(doc, action.id, (u) => ({ ...u, options: { ...u.options, ...action.options } }));
    case "set_spec":
      return mapUnit(doc, action.id, (u) => {
        const specs = { ...u.specs };
        for (const name of action.exclusive ?? []) delete specs[name];
        delete specs[action.name];
        if (action.quantity) specs[action.name] = action.quantity;
        return { ...u, specs };
      });
    case "reconnect": {
      const stream = doc.streams.find(s => s.id === action.id);
      if (!stream) return doc;
      const previous = stream[action.end];
      if (previous.unit === action.port.unit && previous.port === action.port.port) return doc;
      let next = { ...stream, [action.end]: action.port };
      if (!canConnect(doc, next.from, next.to, stream.id)) return doc;
      let units = doc.units;
      if (next.from.unit !== stream.from.unit) {
        const source = units.find(u => u.id === next.from.unit)!;
        const oldSource = units.find(u => u.id === stream.from.unit);
        if (source.type === "feed" || oldSource?.type === "feed") {
          const { state: _old, ...line } = next;
          const state = detachedFeedState(source);
          next = state ? { ...line, state } : line;
          units = units.map(u => u === oldSource ? withDetachedFeedState(u, stream.state)
            : u === source ? withDetachedFeedState(u, undefined) : u);
        }
      }
      return { ...doc, units, streams: doc.streams.map(s => s === stream ? next : s) };
    }
    case "connect":
      return connect(doc, action.from, action.to);
    case "remove_stream":
      return pruned(dropStreams(doc, (s) => s.id === action.id));
    case "set_feed_state":
      return mapFeedState(doc, action.id, () => action.state);
    case "add_feed_component": {
      if (!doc.units.some((u) => u.id === action.id && u.type === "feed")) return doc;
      const entry = action.component;
      const next = "cas" in entry ? editFlowsheet(doc, { type: "add_component", ...entry }) : doc;
      const component = next.components.find((c) => "cas" in entry ? c.cas === entry.cas : c.id === entry.id);
      if (!component) return doc;
      return mapFeedState(next, action.id, (st) => ({
        ...st, mole_fractions: { [component.id]: 0, ...st.mole_fractions },
      }));
    }
    case "set_stream_state":
      return mapStreamState(doc, action.id, (st) => {
        const next = { ...st };
        for (const name of action.exclusive ?? []) delete next[name];
        delete next[action.field];
        if (action.quantity) next[action.field] = action.quantity;
        return next;
      });
    case "set_solids":
      return mapStreamState(doc, action.id, ({ solids: _old, ...rest }) =>
        Object.keys(action.solids).length ? { ...rest, solids: action.solids } : rest);
    case "set_feeds":
      return { ...doc, streams: doc.streams.map((s) => (action.states[s.id] ? { ...s, state: action.states[s.id] } : s)) };
    case "set_composition":
      return mapStreamState(doc, action.id, (st) => {
        const { mole_fractions: _old, ...rest } = st;
        const flow = action.molar_flow ? { molar_flow: action.molar_flow } : {};
        return action.fractions ? { ...rest, ...flow, mole_fractions: action.fractions } : rest;
      });
  }
}
