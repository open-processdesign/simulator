import { componentByCas } from "@/components-db/search";
import type { Component } from "./types";

/**
 * Mass basis for typing a feed. The document and the engine always hold mole fractions and molar
 * flow; like the unit sets, the other basis exists only at the edge of the app.
 */
type Fractions = Record<string, number>;

/** kg/mol, or undefined when only the engine can estimate it. */
export function molarMass(c: Component): number | undefined {
  const entry = c.cas ? componentByCas(c.cas) : undefined;
  return c.petroleum?.molar_mass_kg_mol ?? c.user?.molar_mass_kg_mol ?? (entry && entry.mw / 1000);
}

export const withoutMolarMass = (components: Component[]) => components.filter((c) => !molarMass(c));

const total = (z: Fractions) => Object.values(z).reduce((a, b) => a + b, 0);

/** Shares rescaled by a weight per component. Their sum is kept, so an unfinished entry shows the same sum on both bases. */
function rescale(z: Fractions, components: Component[], weight: (M: number) => number): Fractions {
  const raw = Object.fromEntries(Object.entries(z).map(([id, v]) => {
    const c = components.find((k) => k.id === id);
    return [id, v * weight((c && molarMass(c)) ?? 1)];
  }));
  const sum = total(raw);
  return sum > 0 ? Object.fromEntries(Object.entries(raw).map(([id, v]) => [id, (v * total(z)) / sum])) : z;
}

export const massFractions = (x: Fractions, components: Component[]) => rescale(x, components, (M) => M);
export const moleFractions = (w: Fractions, components: Component[]) => rescale(w, components, (M) => 1 / M);

/** kg/mol of a composition; undefined while it is empty. */
export function meanMolarMass(x: Fractions, components: Component[]): number | undefined {
  const sum = total(x);
  if (!(sum > 0)) return undefined;
  return components.reduce((m, c) => m + (x[c.id] ?? 0) * (molarMass(c) ?? NaN), 0) / sum;
}
