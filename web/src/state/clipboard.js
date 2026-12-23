import { unitDef } from "@/flowsheet/catalog";
import { defaultPosition, nextId } from "./flowsheet";
export function copyUnits(doc, ids) {
    const chosen = new Set(ids);
    const units = doc.units.filter((u) => chosen.has(u.id));
    if (!units.length)
        return null;
    return structuredClone({
        units,
        streams: doc.streams.filter((s) => chosen.has(s.from.unit) && chosen.has(s.to.unit)),
        layout: Object.fromEntries(units.map((u) => [u.id, doc.layout?.[u.id] ?? defaultPosition(doc.units.indexOf(u))])),
    });
}
/** The document with the copies added under new ids, moved by `offset`; `ids` are the new units. */
export function pasteUnits(doc, clip, offset) {
    const { units, streams, layout } = structuredClone(clip);
    const names = new Map();
    const taken = doc.units.map((u) => u.id);
    for (const u of units) {
        const id = nextId(unitDef(u.type)?.prefix ?? "U", taken);
        taken.push(id);
        names.set(u.id, id);
    }
    const lines = doc.streams.map((s) => s.id);
    const known = new Set(doc.components.map((c) => c.id));
    const copies = streams.map((s) => {
        const id = nextId("S", lines, "");
        lines.push(id);
        // The copy may come from another process: keep only components this one has.
        const fractions = s.state?.mole_fractions;
        const state = fractions && { ...s.state, mole_fractions: Object.fromEntries(Object.entries(fractions).filter(([c]) => known.has(c))) };
        return { ...s, id, from: { ...s.from, unit: names.get(s.from.unit) }, to: { ...s.to, unit: names.get(s.to.unit) }, ...(state ? { state } : {}) };
    });
    return {
        ids: [...names.values()],
        doc: {
            ...doc,
            units: [...doc.units, ...units.map((u) => ({ ...u, id: names.get(u.id) }))],
            streams: [...doc.streams, ...copies],
            layout: { ...doc.layout, ...Object.fromEntries(units.map((u) => {
                    const at = layout[u.id];
                    return [names.get(u.id), { ...at, x: at.x + offset, y: at.y + offset }];
                })) },
        },
    };
}
