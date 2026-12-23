import { COMPONENTS } from "@/components-db/search";
/** Above this pressure (Pa) the ideal-gas vapour of activity models is flagged (Carlson: 10 bar). */
export const ACTIVITY_P_LIMIT = 10e5;
const LIGHT_GASES = new Set(["H2", "N2", "O2", "CO", "CO2", "Ar", "He", "Ne", "H2S", "CH4", "C2H6", "C2H4"]);
const METALS = new Set(["Li", "Na", "K", "Rb", "Cs", "Mg", "Ca", "Sr", "Ba", "Al", "Fe", "Cu", "Zn", "Ni", "Co", "Mn", "Cr", "Ag", "Pb"]);
/** Element counts of a formula such as "C2H6O" (no brackets in the component index). */
export function elements(formula) {
    const out = {};
    for (const [, el, n] of formula.matchAll(/([A-Z][a-z]?)(\d*)/g))
        out[el] = (out[el] ?? 0) + (n ? Number(n) : 1);
    return out;
}
function formulaOf(c) {
    return c.formula ?? COMPONENTS.find((e) => e.cas === c.cas)?.formula;
}
export function classify(c) {
    if (c.petroleum)
        return "hydrocarbon";
    const f = formulaOf(c);
    if (!f)
        return undefined;
    if (/[+-]/.test(f))
        return "electrolyte";
    if (f === "H2O")
        return "water";
    if (LIGHT_GASES.has(f))
        return "light_gas";
    const el = Object.keys(elements(f));
    if (el.some((e) => METALS.has(e)))
        return "electrolyte";
    if (el.every((e) => e === "C" || e === "H"))
        return "hydrocarbon";
    return "polar";
}
/** Highest pressure the user entered: feed states and unit pressure specs (Pa). */
export function maxPressure(doc) {
    const ps = [
        ...doc.streams.map((s) => s.state?.pressure?.value),
        ...doc.units.map((u) => u.specs?.pressure?.value),
    ].filter((p) => typeof p === "number" && p > 0);
    return ps.length ? Math.max(...ps) : undefined;
}
export function suggestPackage(components, pressure) {
    if (components.length === 0)
        return null;
    const families = {};
    const warnings = [];
    for (const c of components) {
        const f = classify(c);
        if (!f) {
            if (!warnings.includes("unknown"))
                warnings.push("unknown");
            continue;
        }
        (families[f] ??= []).push(c.name);
    }
    if (families.electrolyte)
        warnings.push("electrolyte");
    const polar = !!families.polar;
    const water = !!families.water;
    const gases = !!families.light_gas;
    const hydrocarbons = !!families.hydrocarbon;
    if (water && hydrocarbons)
        warnings.push("water_hydrocarbon");
    if (components.some((c) => c.petroleum)) {
        return { package: "PR", reason: "petroleum", warnings, families };
    }
    if (water && gases && !hydrocarbons && (pressure ?? 0) <= ACTIVITY_P_LIMIT) {
        return { package: "NRTL", reason: "henry_gases", warnings, families, henry: components.filter((c) => classify(c) === "light_gas").map((c) => c.id) };
    }
    if ((polar || water) && gases) {
        warnings.push("polar_eos");
        return { package: "PR", reason: "polar_gases", warnings, families };
    }
    if (polar || (water && !hydrocarbons)) {
        if (pressure !== undefined && pressure > ACTIVITY_P_LIMIT)
            warnings.push("high_pressure_activity");
        return { package: "NRTL", reason: "polar_liquid", warnings, families };
    }
    return { package: "PR", reason: "nonpolar", warnings, families };
}
