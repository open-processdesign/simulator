/**
 * Rule-based property-method suggestion (T101). A simplified version of the decision
 * tree in E. C. Carlson, "Don't gamble with physical properties for simulations",
 * Chem. Eng. Prog. 92(10), 35–46 (1996), limited to the methods this app offers:
 * nonpolar → cubic equation of state; polar liquids → activity model (NRTL);
 * water with light gases → NRTL with Henry's law for the gases (the engine has constants for these
 * gases in water only); other polar liquids with light gases → equation of state.
 * water with sodium or potassium chloride → Pitzer's model.
 * It only suggests: the user's choice is never changed here.
 */
import type { Component, Flowsheet, ThermoPackage } from "@/opd/types";
import { COMPONENTS } from "@/components-db/search";

export type Family = "water" | "light_gas" | "hydrocarbon" | "polar" | "electrolyte";

/** Above this pressure (Pa) the ideal-gas vapour of activity models is flagged (Carlson: 10 bar). */
export const ACTIVITY_P_LIMIT = 10e5;

const LIGHT_GASES = new Set(["H2", "N2", "O2", "CO", "CO2", "Ar", "He", "Ne", "H2S", "CH4", "C2H6", "C2H4"]);
const METALS = new Set(["Li", "Na", "K", "Rb", "Cs", "Mg", "Ca", "Sr", "Ba", "Al", "Fe", "Cu", "Zn", "Ni", "Co", "Mn", "Cr", "Ag", "Pb"]);

/** Components of the method for salt solutions: water, sodium chloride, potassium chloride. */
const SALT_SOLUTION = new Set(["7732-18-5", "7647-14-5", "7447-40-7"]);

/** Element counts of a formula such as "C2H6O" (no brackets in the component index). */
export function elements(formula: string): Record<string, number> {
  const out: Record<string, number> = {};
  for (const [, el, n] of formula.matchAll(/([A-Z][a-z]?)(\d*)/g)) out[el] = (out[el] ?? 0) + (n ? Number(n) : 1);
  return out;
}

function formulaOf(c: Component): string | undefined {
  return c.formula ?? COMPONENTS.find((e) => e.cas === c.cas)?.formula;
}

export function classify(c: Component): Family | undefined {
  if (c.petroleum) return "hydrocarbon";
  const f = formulaOf(c);
  if (!f) return undefined;
  if (/[+-]/.test(f)) return "electrolyte";
  if (f === "H2O") return "water";
  if (LIGHT_GASES.has(f)) return "light_gas";
  const el = Object.keys(elements(f));
  if (el.some((e) => METALS.has(e))) return "electrolyte";
  if (el.every((e) => e === "C" || e === "H")) return "hydrocarbon";
  return "polar";
}

/** Highest pressure the user entered: feed states and unit pressure specs (Pa). */
export function maxPressure(doc: Flowsheet): number | undefined {
  const ps = [
    ...doc.streams.map((s) => s.state?.pressure?.value),
    ...doc.units.map((u) => u.specs?.pressure?.value),
  ].filter((p): p is number => typeof p === "number" && p > 0);
  return ps.length ? Math.max(...ps) : undefined;
}

export type Reason = "nonpolar" | "polar_liquid" | "polar_gases" | "henry_gases" | "petroleum" | "salts";
export type Warning = "electrolyte" | "high_pressure_activity" | "polar_eos" | "water_hydrocarbon" | "unknown";

export interface Suggestion {
  package: ThermoPackage;
  /** Component ids that should follow Henry's law with this method. */
  henry?: string[];
  reason: Reason;
  warnings: Warning[];
  /** Components per family, for the reason text. */
  families: Partial<Record<Family, string[]>>;
}

export function suggestPackage(components: Component[], pressure?: number): Suggestion | null {
  if (components.length === 0) return null;
  const families: Suggestion["families"] = {};
  const warnings: Warning[] = [];
  for (const c of components) {
    const f = classify(c);
    if (!f) {
      if (!warnings.includes("unknown")) warnings.push("unknown");
      continue;
    }
    (families[f] ??= []).push(c.name);
  }
  if (families.electrolyte && families.water && components.every((c) => SALT_SOLUTION.has(c.cas ?? "")) && (families.water.length === 1)) {
    return { package: "PITZER", reason: "salts", warnings, families };
  }
  if (families.electrolyte) warnings.push("electrolyte");
  const polar = !!families.polar;
  const water = !!families.water;
  const gases = !!families.light_gas;
  const hydrocarbons = !!families.hydrocarbon;
  if (water && hydrocarbons) warnings.push("water_hydrocarbon");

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
    if (pressure !== undefined && pressure > ACTIVITY_P_LIMIT) warnings.push("high_pressure_activity");
    return { package: "NRTL", reason: "polar_liquid", warnings, families };
  }
  return { package: "PR", reason: "nonpolar", warnings, families };
}
