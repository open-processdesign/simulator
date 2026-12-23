import { componentByCas } from "@/components-db/search";
/** kg/mol, or undefined when only the engine can estimate it. */
export function molarMass(c) {
    const entry = c.cas ? componentByCas(c.cas) : undefined;
    return c.petroleum?.molar_mass_kg_mol ?? c.user?.molar_mass_kg_mol ?? (entry && entry.mw / 1000);
}
export const withoutMolarMass = (components) => components.filter((c) => !molarMass(c));
const total = (z) => Object.values(z).reduce((a, b) => a + b, 0);
/** Shares rescaled by a weight per component. Their sum is kept, so an unfinished entry shows the same sum on both bases. */
function rescale(z, components, weight) {
    const raw = Object.fromEntries(Object.entries(z).map(([id, v]) => {
        const c = components.find((k) => k.id === id);
        return [id, v * weight((c && molarMass(c)) ?? 1)];
    }));
    const sum = total(raw);
    return sum > 0 ? Object.fromEntries(Object.entries(raw).map(([id, v]) => [id, (v * total(z)) / sum])) : z;
}
export const massFractions = (x, components) => rescale(x, components, (M) => M);
export const moleFractions = (w, components) => rescale(w, components, (M) => 1 / M);
/** kg/mol of a composition; undefined while it is empty. */
export function meanMolarMass(x, components) {
    const sum = total(x);
    if (!(sum > 0))
        return undefined;
    return components.reduce((m, c) => m + (x[c.id] ?? 0) * (molarMass(c) ?? NaN), 0) / sum;
}
