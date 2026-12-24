import { SUBSTANCES } from "../ElectrolyteTool";
import type { Form, ModelDef } from "./types";

const is = (key: string, ...values: string[]) => (form: Form) => values.includes(String(form[key]));
const SALT = is("kind", "nrtl", "pitzer");
/** Salts, acids and bases that count as fully dissociated. */
const STRONG = SUBSTANCES.filter((name) => !/CO3|^(CO2|NH3|HF|H2SO4)$/.test(name));

/** Parameters of electrolyte models from measurements (T349); it opens with sodium chloride of Hamer and Wu. */
export const ELECTROLYTE_FIT: ModelDef = {
  tool: "electrolyte_fit",
  fields: [
    { key: "kind", options: ["nrtl", "pitzer", "amine"], start: "nrtl" },
    { key: "formula", options: STRONG, start: "NaCl", when: SALT },
    { key: "temperature", kind: "temperature", start: 298.15, when: SALT },
    { key: "measurements", when: SALT, least: 2, columns: [{ key: "molality", kind: "loading" }, { key: "osmotic_coefficient", kind: "number", optional: true }, { key: "activity_coefficient", kind: "number", optional: true }],
      rows: [[0.1, 0.933, 0.779], [0.5, 0.921, 0.681], [1, 0.936, 0.657], [2, 0.984, 0.668], [3, 1.045, 0.714], [4, 1.116, 0.783], [5, 1.191, 0.874], [6, 1.27, 0.986]]
        .map(([molality, osmotic_coefficient, activity_coefficient]) => ({ molality, osmotic_coefficient, activity_coefficient })) },
    { key: "carbamate_like", options: ["none", "mea", "dea"], start: "none", when: is("kind", "amine") },
    { key: "pressures", when: is("kind", "amine"), least: 3, columns: [{ key: "temperature", kind: "temperature" }, { key: "strength", kind: "molar_density" }, { key: "loading", kind: "number" }, { key: "co2_pressure", kind: "pressure" }],
      rows: [[298.15, 4280, 0.318, 5300], [313.15, 4280, 0.285, 13300], [343.15, 2000, 0.369, 40900], [373.15, 2000, 0.502, 373000], [393.15, 2000, 0.336, 493000]]
        .map(([temperature, strength, loading, co2_pressure]) => ({ temperature, strength, loading, co2_pressure })) },
  ],
  figures: [["points", "number", 0], ["largest_molality", "loading"], ["error_osmotic", "number", 4], ["error_activity", "number", 4], ["error_ln_k", "number", 3], ["pka_25", "number", 2]],
  charts: [
    { key: "coefficients", x: "molality", xKind: "loading", y: ["osmotic_line", "activity_line"], yKind: "number" },
    { key: "pka_by_temperature", x: "temperature", xKind: "temperature", y: ["pka_line"], yKind: "number" },
  ],
};

/** Evaporating and cooling a salt solution, with crystals and heat (T350, T351). */
export const ELECTROLYTE_FLASH: ModelDef = {
  tool: "electrolyte_flash",
  fields: [
    { heading: "feed" },
    { key: "water_flow", kind: "mass_flow", start: 1 },
    { key: "feed_temperature", kind: "temperature", start: 298.15 },
    { key: "substances", columns: [{ key: "formula", options: SUBSTANCES }, { key: "molality", kind: "loading" }], rows: [{ formula: "NaCl", molality: 4 }], blank: { formula: "KCl", molality: 1 } },
    { heading: "end" },
    { key: "pressure", kind: "pressure", start: 101325 },
    { key: "given", options: ["evaporated", "temperature", "duty"], start: "evaporated" },
    { key: "evaporated", kind: "fraction", start: 0.6, when: is("given", "evaporated") },
    { key: "temperature", kind: "temperature", start: 283.15, when: is("given", "temperature") },
    { key: "duty", kind: "power", start: 1e6, when: is("given", "duty") },
  ],
  figures: [["end_temperature", "temperature", 1], ["heat", "power"], ["vapour_flow", "mass_flow"], ["liquid_flow", "mass_flow"], ["crystal_flow", "mass_flow"], ["evaporated", "fraction", 3], ["boiling_rise", "temperature_difference", 1], ["steam_equivalent", "number", 2],
    ["ph", "number", 2], ["water_activity", "fraction", 3], ["vapour_pressure", "pressure"], ["ionic_strength", "loading"]],
};
