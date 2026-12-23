import { unitDef } from "@/flowsheet/catalog";
import { pasteUnits } from "./clipboard";
import { makeId } from "@/opd/types";
/** Next free id of the form `${prefix}-${n}` / `${prefix}${n}`. */
export function nextId(prefix, taken, separator = "-") {
    const used = new Set(taken);
    for (let n = 1;; n++)
        if (!used.has(`${prefix}${separator}${n}`))
            return `${prefix}${separator}${n}`;
}
export function withCorrelation(doc, id, property, correlation) {
    return { ...doc, components: doc.components.map((c) => {
            if (c.id !== id)
                return c;
            const { correlations = [], ...rest } = c;
            const next = [...correlations.filter((e) => e.property !== property), ...(correlation ? [correlation] : [])];
            return next.length ? { ...rest, correlations: next } : rest;
        }) };
}
/** Can a stream go from `from` to `to`? (outlet → inlet, both free, different units) */
export function canConnect(doc, from, to) {
    if (from.unit === to.unit)
        return false;
    const src = doc.units.find((u) => u.id === from.unit);
    const dst = doc.units.find((u) => u.id === to.unit);
    if (!src || !dst)
        return false;
    if (!unitDef(src.type)?.outlets.includes(from.port) || !unitDef(dst.type)?.inlets.includes(to.port))
        return false;
    return !doc.streams.some((s) => (s.from.unit === from.unit && s.from.port === from.port) || (s.to.unit === to.unit && s.to.port === to.port));
}
function mapUnit(doc, id, f) {
    return { ...doc, units: doc.units.map((u) => (u.id === id ? f(u) : u)) };
}
function mapStreamState(doc, id, f) {
    return { ...doc, streams: doc.streams.map((s) => (s.id === id ? { ...s, state: f(s.state ?? {}) } : s)) };
}
const samePair = (p, i, j) => (p.i === i && p.j === j) || (p.i === j && p.j === i);
/** Where a unit without a saved position is drawn. */
export const defaultPosition = (index) => ({ x: 80 + 160 * index, y: 120 });
/** Pure reducer over the OPD document; the UI never edits the document any other way. */
export function flowsheetReducer(doc, action) {
    switch (action.type) {
        case "add_component": {
            if (doc.components.some((c) => c.cas === action.cas))
                return doc;
            const id = makeId(action.name, doc.components.map((c) => c.id));
            const component = { id, name: action.name, cas: action.cas, ...(action.formula ? { formula: action.formula } : {}) };
            return { ...doc, components: [...doc.components, component] };
        }
        case "add_cuts": {
            const taken = doc.components.map((c) => c.id);
            const ids = {};
            const cuts = action.components.map((c) => {
                ids[c.id] = taken.includes(c.id) ? nextId("cut", taken) : c.id;
                taken.push(ids[c.id]);
                return { ...c, id: ids[c.id] };
            });
            const next = { ...doc, components: [...doc.components, ...cuts] };
            if (!action.stream)
                return next;
            const mole_fractions = Object.fromEntries(Object.entries(action.fractions).map(([id, x]) => [ids[id], x]));
            return mapStreamState(next, action.stream, (st) => ({ ...st, mole_fractions }));
        }
        case "set_own_component": {
            const { name, formula, user } = action;
            const data = { name, ...(formula ? { formula } : {}), user };
            if (action.id)
                return { ...doc, components: doc.components.map((c) => (c.id === action.id ? { id: c.id, ...data, ...(c.correlations ? { correlations: c.correlations } : {}) } : c)) };
            return { ...doc, components: [...doc.components, { id: makeId(name, doc.components.map((c) => c.id)), ...data }] };
        }
        case "set_correlation":
            return withCorrelation(doc, action.id, action.property, action.correlation);
        case "remove_component": {
            const { id } = action;
            return {
                ...doc,
                components: doc.components.filter((c) => c.id !== id),
                thermo: {
                    ...doc.thermo,
                    binary_parameters: (doc.thermo.binary_parameters ?? []).filter((p) => p.i !== id && p.j !== id),
                    ...(doc.thermo.henry_components ? { henry_components: doc.thermo.henry_components.filter((c) => c !== id) } : {}),
                },
                // Compositions that mention the component lose that entry; the engine then reports
                // fractions that no longer add up to 1 on the affected stream.
                streams: doc.streams.map((s) => {
                    if (!s.state?.mole_fractions || !(id in s.state.mole_fractions))
                        return s;
                    const { [id]: _removed, ...rest } = s.state.mole_fractions;
                    return { ...s, state: { ...s.state, mole_fractions: rest } };
                }),
            };
        }
        case "set_package":
            return { ...doc, thermo: { ...doc.thermo, package: action.package, ...(action.henry ? { henry_components: action.henry } : {}) } };
        case "set_henry":
            return { ...doc, thermo: { ...doc.thermo, henry_components: action.components } };
        case "set_binary": {
            const matches = (p) => p.name.toLowerCase() === action.name &&
                (action.directional ? p.i === action.i && p.j === action.j : samePair(p, action.i, action.j));
            const others = (doc.thermo.binary_parameters ?? []).filter((p) => !matches(p));
            const param = { i: action.i, j: action.j, name: action.name, value: action.value, source: "user" };
            return { ...doc, thermo: { ...doc.thermo, binary_parameters: [...others, param] } };
        }
        case "set_parameters": {
            const replaced = (p) => action.parameters.some((q) => q.name === p.name.toLowerCase() && samePair(p, q.i, q.j));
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
            const others = (doc.thermo.binary_parameters ?? []).filter((p) => !(p.name.toLowerCase() === "kij" && samePair(p, action.i, action.j)));
            const param = { i: action.i, j: action.j, name: "kij", value: action.value, source: "user" };
            return { ...doc, thermo: { ...doc.thermo, binary_parameters: [...others, param] } };
        }
        case "clear_kij":
            return {
                ...doc,
                thermo: {
                    ...doc.thermo,
                    binary_parameters: (doc.thermo.binary_parameters ?? []).filter((p) => !(p.name.toLowerCase() === "kij" && samePair(p, action.i, action.j))),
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
        case "add_unit": {
            const def = unitDef(action.unitType);
            if (!def)
                return doc;
            const id = nextId(def.prefix, doc.units.map((u) => u.id));
            const added = {
                ...doc,
                units: [...doc.units, { id, type: action.unitType }],
                layout: { ...doc.layout, [id]: { x: action.x, y: action.y, ...(action.symbol ? { symbol: action.symbol } : {}) } },
            };
            const line = nextId("S", doc.streams.map((s) => s.id), "");
            const [inlet, outlet] = [def.inlets[0], def.outlets[0]];
            if (action.after && inlet && canConnect(added, action.after, { unit: id, port: inlet })) {
                return { ...added, streams: [...doc.streams, { id: line, from: action.after, to: { unit: id, port: inlet } }] };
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
            return pasteUnits(doc, action.clip, action.offset).doc;
        case "remove_unit": {
            const { [action.id]: _gone, ...layout } = doc.layout ?? {};
            return {
                ...doc,
                units: doc.units.filter((u) => u.id !== action.id),
                streams: doc.streams.filter((s) => s.from.unit !== action.id && s.to.unit !== action.id),
                layout,
            };
        }
        case "move_unit":
            return { ...doc, layout: { ...doc.layout, [action.id]: { ...doc.layout?.[action.id], x: action.x, y: action.y } } };
        case "set_look": {
            const index = doc.units.findIndex((u) => u.id === action.id);
            if (index < 0)
                return doc;
            const next = { ...(doc.layout?.[action.id] ?? defaultPosition(index)) };
            for (const name of ["symbol", "color"]) {
                const value = action[name];
                if (value === null)
                    delete next[name];
                else if (value !== undefined)
                    next[name] = value;
            }
            return { ...doc, layout: { ...doc.layout, [action.id]: next } };
        }
        case "set_label":
            return mapUnit(doc, action.id, (u) => {
                const { label: _old, ...rest } = u;
                return action.label.trim() ? { ...rest, label: action.label.trim() } : rest;
            });
        case "set_name":
            return action.name.trim() ? { ...doc, name: action.name.trim() } : doc;
        case "set_options":
            return mapUnit(doc, action.id, (u) => ({ ...u, options: { ...u.options, ...action.options } }));
        case "set_spec":
            return mapUnit(doc, action.id, (u) => {
                const specs = { ...u.specs };
                for (const name of action.exclusive ?? [])
                    delete specs[name];
                delete specs[action.name];
                if (action.quantity)
                    specs[action.name] = action.quantity;
                return { ...u, specs };
            });
        case "connect": {
            if (!canConnect(doc, action.from, action.to))
                return doc;
            const id = nextId("S", doc.streams.map((s) => s.id), "");
            return { ...doc, streams: [...doc.streams, { id, from: action.from, to: action.to }] };
        }
        case "remove_stream":
            return { ...doc, streams: doc.streams.filter((s) => s.id !== action.id) };
        case "set_stream_state":
            return mapStreamState(doc, action.id, (st) => {
                const next = { ...st };
                for (const name of action.exclusive ?? [])
                    delete next[name];
                delete next[action.field];
                if (action.quantity)
                    next[action.field] = action.quantity;
                return next;
            });
        case "set_composition":
            return mapStreamState(doc, action.id, (st) => {
                const { mole_fractions: _old, ...rest } = st;
                const flow = action.molar_flow ? { molar_flow: action.molar_flow } : {};
                return action.fractions ? { ...rest, ...flow, mole_fractions: action.fractions } : rest;
            });
    }
}
