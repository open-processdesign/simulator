/** Lessons from the repository's `lessons/` folder, bundled at build time. */
export const LESSONS = Object.values(import.meta.glob("../../../lessons/*.lesson.json", { eager: true, import: "default" }))
    .sort((a, b) => a.order - b.order);
/** A copy of the flowsheet with one input changed. */
export function applyChange(doc, change) {
    const copy = structuredClone(doc);
    const block = (change.kind === "unit" ? copy.units.find((u) => u.id === change.id).specs : copy.streams.find((s) => s.id === change.id).state);
    block[change.name] = { value: change.value, unit: change.unit };
    return copy;
}
/** The result a step looks at. */
export function read(results, watch) {
    if (watch.kind === "unit")
        return results.units[watch.id][watch.name].value;
    const stream = results.streams[watch.id];
    return watch.component ? stream.mole_fractions[watch.component] : stream[watch.name].value;
}
