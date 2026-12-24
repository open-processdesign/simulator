import type { ModelDef } from "./types";

const BED = (form: Record<string, unknown>) => form.with_bed === true;
// Methane and nitrogen on dry Filtrasorb 400 at 318.2 K: loading ratio correlation of Gasem and Robinson (2001), table 18, exponent 0.87.
const b = (perPsi: number) => perPsi ** (1 / 0.87) / 6894.757;

/** Loadings of a gas mixture and its breakthrough (T454). */
export const ADSORPTION_MIXTURE: ModelDef = {
  tool: "adsorption_mixture",
  fields: [
    { key: "rule", options: ["iast", "extended"], start: "iast" },
    { key: "temperature", kind: "temperature", start: 318.15 },
    { key: "pressure", kind: "pressure", start: 7e5 },
    { key: "components", named: true, columns: [{ key: "fraction", kind: "fraction" }, { key: "capacity", kind: "loading" }, { key: "affinity", kind: "affinity" }, { key: "sips_exponent", kind: "number", optional: true },
      { key: "second_capacity", kind: "loading", optional: true }, { key: "second_affinity", kind: "affinity", optional: true }, { key: "heat", kind: "molar_energy", optional: true }, { key: "rate", kind: "rate_constant", optional: true }],
      rows: [{ name: "CH4", fraction: 0.4, capacity: 6.0162, affinity: b(0.009674), sips_exponent: 0.87, rate: 0.1 }, { name: "N2", fraction: 0.6, capacity: 5.0946, affinity: b(0.004439), sips_exponent: 0.87, rate: 0.1 }] },
    { key: "reference_temperature", kind: "temperature" },
    { key: "with_bed", check: true, start: true },
    { key: "molar_flow", kind: "molar_flow", start: 10, when: BED },
    { key: "adsorbent_mass", kind: "mass", start: 1000, when: BED },
    { key: "bulk_density", kind: "density", start: 450, when: BED },
    { key: "bed_voidage", kind: "fraction", start: 0.4, when: BED },
    { key: "breakthrough", kind: "fraction", start: 0.05, when: BED },
    { key: "end_time", kind: "time", when: BED },
  ],
  figures: [["total_loading", "loading", 4]],
  charts: [{ key: "outlet", x: "time", xKind: "time", y: [1, 2, 3, 4, 5, 6].map((k) => `outlet_${k}`), yKind: "fraction", from: 0 }],
};
