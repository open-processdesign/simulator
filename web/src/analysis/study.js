export const keyOf = (v) => `${v.kind}|${v.id}|${v.field}`;
const isQuantity = (v) => typeof v === "object" && v !== null && "value" in v && "unit" in v;
const quantities = (group, kind, block) => Object.entries(block ?? {}).filter(([, q]) => isQuantity(q)).map(([field, q]) => ({ variable: { kind, id: group, field }, group, unit: q.unit, value: q.value }));
/** Quantities the user has entered: unit specifications and feed states. */
export function inputOptions(doc) {
    const feeds = new Set(doc.units.filter((u) => u.type === "feed").map((u) => u.id));
    return [...doc.streams.filter((s) => feeds.has(s.from.unit)).flatMap((s) => quantities(s.id, "stream", s.state)),
        ...doc.units.flatMap((u) => quantities(u.id, "unit", u.specs))];
}
const PLANT = [["utilities", "annual_cost", "USD"], ["utilities", "annual_co2", "kg"],
    ["equipment", "purchase_cost", "USD"], ["equipment", "total_module_cost", "USD"], ["equipment", "grassroots_cost", "USD"]];
/** Results of the last run, study formulas and plant totals. */
export function outputOptions(doc, results) {
    if (!results)
        return [];
    return [
        ...doc.streams.flatMap((s) => quantities(s.id, "stream", results.streams[s.id])),
        ...doc.units.flatMap((u) => quantities(u.id, "unit", results.units[u.id])),
        ...(doc.study?.formulas ?? []).filter((f) => !f.destination).map((f) => ({ variable: { kind: "formula", id: f.id, field: "value" }, group: "formula", unit: f.unit ?? "1" })),
        ...PLANT.map(([id, field, unit]) => ({ variable: { kind: "plant", id, field }, group: id, unit }))
    ];
}
/** Evenly spaced values, both ends included. */
export function spaced(from, to, points) {
    const n = Math.min(Math.max(Math.round(points), 2), 101);
    return Array.from({ length: n }, (_, k) => from + ((to - from) * k) / (n - 1));
}
/** Names in a formula, without its functions. */
export function namesIn(expression) {
    return [...new Set([...expression.matchAll(/(?<![\w.])([A-Za-z_]\w*)\b(?!\s*\()/g)].map((m) => m[1]))];
}
/** The study with some parts replaced; empty parts are left out, and an empty study is undefined. */
export function withParts(study, parts) {
    const next = Object.fromEntries(Object.entries({ ...study, ...parts }).filter(([, v]) => v !== undefined && !(Array.isArray(v) && !v.length)));
    return Object.keys(next).length ? next : undefined;
}
