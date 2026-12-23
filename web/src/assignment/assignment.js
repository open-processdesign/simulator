const BINS = 4;
const STATE_FIELDS = ["temperature", "pressure", "molar_flow", "vapor_fraction"];
/** Near-zero scale per SI unit: below it the tolerance acts as an absolute one. */
export function scaleFor(unit) {
    if (unit === "1")
        return 1e-3;
    if (unit === "mol/s")
        return 1e-6;
    return 1;
}
async function digest(text) {
    const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
    return [...bytes.slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
function bin(value, scale, tolerance) {
    return Math.round(Math.asinh(value / scale) / (tolerance / BINS));
}
function randomSalt() {
    const bytes = crypto.getRandomValues(new Uint8Array(8));
    return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}
/** A result value of the last run, with its SI unit, or null if it was not computed. */
export function resultValue(results, ref) {
    if (ref.kind === "unit")
        return results.units[ref.id]?.[ref.name] ?? null;
    const s = results.streams[ref.id];
    if (!s)
        return null;
    if (ref.name === "mole_fraction") {
        const x = s.mole_fractions?.[ref.component ?? ""];
        return x === undefined ? null : { value: x, unit: "1" };
    }
    return s[ref.name] ?? null;
}
export async function makeTarget(ref, value, unit, tolerance, salt = randomSalt()) {
    const scale = scaleFor(unit);
    return { ...ref, tolerance, scale, salt, hash: await digest(`${salt}:${bin(value, scale, tolerance)}`) };
}
/** Is `value` within the target's tolerance? Never needs the target value itself. */
export async function checkTarget(target, value) {
    const k = bin(value, target.scale, target.tolerance);
    for (let d = -BINS; d <= BINS; d++) {
        if ((await digest(`${target.salt}:${k + d}`)) === target.hash)
            return true;
    }
    return false;
}
/** Every input of the document an instructor can hand to the student. */
export function listInputs(doc) {
    const out = [];
    for (const u of doc.units)
        for (const name of Object.keys(u.specs ?? {}))
            out.push({ kind: "unit", id: u.id, name });
    const feeds = new Set(doc.units.filter((u) => u.type === "feed").map((u) => u.id));
    for (const s of doc.streams) {
        if (!feeds.has(s.from.unit) || !s.state)
            continue;
        for (const f of STATE_FIELDS)
            if (s.state[f])
                out.push({ kind: "stream", id: s.id, name: f });
        if (s.state.mole_fractions)
            out.push({ kind: "stream", id: s.id, name: "mole_fractions" });
    }
    return out;
}
/** Every result of a run that can be checked. */
export function listTargets(results, doc) {
    const out = [];
    for (const [id, values] of Object.entries(results.units))
        for (const name of Object.keys(values))
            out.push({ kind: "unit", id, name });
    for (const s of doc.streams) {
        const r = results.streams[s.id];
        if (!r)
            continue;
        for (const f of STATE_FIELDS)
            if (r[f])
                out.push({ kind: "stream", id: s.id, name: f });
        for (const c of Object.keys(r.mole_fractions ?? {}))
            out.push({ kind: "stream", id: s.id, name: "mole_fraction", component: c });
    }
    return out;
}
const sameInput = (a, b) => a.kind === b.kind && a.id === b.id && a.name === b.name;
/** The student's document: no results, the chosen inputs removed, the assignment block added. */
export async function buildAssignment(doc, results, opts) {
    const { results: _r, ...rest } = doc;
    const open = (kind, id, name) => opts.inputs.some((i) => sameInput(i, { kind, id, name }));
    const units = rest.units.map((u) => {
        if (!u.specs)
            return u;
        const specs = Object.fromEntries(Object.entries(u.specs).filter(([name]) => !open("unit", u.id, name)));
        return { ...u, specs };
    });
    const streams = rest.streams.map((s) => {
        if (!s.state)
            return s;
        const state = { ...s.state };
        for (const f of STATE_FIELDS)
            if (open("stream", s.id, f))
                delete state[f];
        if (open("stream", s.id, "mole_fractions"))
            delete state.mole_fractions;
        return { ...s, state };
    });
    const targets = [];
    for (const ref of opts.targets) {
        const found = resultValue(results, ref);
        if (found)
            targets.push(await makeTarget(ref, found.value, found.unit, opts.tolerance));
    }
    return {
        ...rest, units, streams,
        assignment: {
            title: opts.title,
            ...(opts.instructions.trim() ? { instructions: opts.instructions.trim() } : {}),
            inputs: opts.inputs,
            targets,
        },
    };
}
/** May the student make this change? Inputs listed in the assignment are open; the rest is locked. */
export function isOpen(doc, kind, id, name) {
    if (!doc.assignment)
        return true;
    return doc.assignment.inputs.some((i) => sameInput(i, { kind, id, name }));
}
export function allowedInAssignment(doc, action) {
    if (!doc.assignment)
        return true;
    switch (action.type) {
        case "replace":
        case "move_unit":
        case "set_look":
        case "set_label":
        case "set_name":
            return true;
        case "set_spec":
            return isOpen(doc, "unit", action.id, action.name);
        case "set_stream_state":
            return isOpen(doc, "stream", action.id, action.field);
        case "set_composition":
            return isOpen(doc, "stream", action.id, "mole_fractions");
        default:
            return false;
    }
}
