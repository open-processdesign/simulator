export function emptyFlowsheet(name) {
    return {
        format: "opd-flowsheet",
        version: "0.1",
        name,
        components: [],
        thermo: { package: "PR" },
        units: [],
        streams: [],
    };
}
const ID_PATTERN = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;
/** A readable, schema-valid, unique id from a component name ("carbon dioxide" → "carbon_dioxide"). */
export function makeId(name, taken) {
    const used = new Set(taken);
    let base = name
        .replace(/ı/g, "i")
        .replace(/İ/g, "I")
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^A-Za-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "")
        .slice(0, 56);
    if (!/^[A-Za-z]/.test(base))
        base = `c_${base}`;
    if (!ID_PATTERN.test(base))
        base = "component";
    let id = base;
    for (let n = 2; used.has(id); n++)
        id = `${base}_${n}`;
    return id;
}
