import type { Form, ModelDef } from "./types";

const is = (key: string, value: string) => (form: Form) => form[key] === value;

/** Hydrogen sulfide and carbon dioxide taken up by MEA, DEA or MDEA (T352). */
export const AMINE_SWEETENING: ModelDef = {
  tool: "amine_sweetening",
  fields: [
    { heading: "gas" },
    { key: "gas_flow", kind: "molar_flow", start: 1000 },
    { key: "pressure", kind: "pressure", start: 2e6 },
    { key: "co2_fraction", kind: "fraction", start: 0.03 },
    { key: "h2s_fraction", kind: "fraction", start: 0.01 },
    { key: "co2_target", kind: "fraction", start: 0.001 },
    { key: "h2s_target", kind: "ppm", start: 4e-6 },
    { heading: "solution" },
    { key: "amine", options: ["mea", "dea", "mdea"], start: "mea" },
    { key: "amine_fraction", kind: "fraction", start: 0.2 },
    { key: "solution_density", kind: "density", start: 1010 },
    { key: "lean_co2", kind: "fraction", start: 0.1 },
    { key: "lean_h2s", kind: "fraction", start: 0.002 },
    { key: "top_temperature", kind: "temperature", start: 313.15 },
    { key: "bottom_temperature", kind: "temperature", start: 333.15 },
    { key: "approach", kind: "fraction", start: 0.8 },
  ],
  figures: [["circulation", "mass_flow"], ["circulation_volume", "volumetric_flow"], ["amine_flow", "molar_flow"], ["amine_strength", "molar_density"], ["rich_co2", "fraction", 3], ["rich_h2s", "fraction", 3], ["removed_co2", "molar_flow"], ["removed_h2s", "molar_flow"],
    ["rich_co2_pressure", "pressure"], ["rich_h2s_pressure", "pressure"], ["least_co2", "ppm"], ["least_h2s", "ppm"], ["treated_flow", "molar_flow"], ["lean_ph", "number", 2], ["rich_ph", "number", 2], ["heat_co2", "molar_energy", 1], ["heat_h2s", "molar_energy", 1]],
  charts: [{ key: "loading_by_pressure", x: "partial_pressure", xKind: "pressure", y: ["co2_loading", "h2s_loading"], yKind: "fraction", from: 0 }],
};

/** Ammonia, carbon dioxide and hydrogen sulfide over water (T353). */
export const SOUR_WATER: ModelDef = {
  tool: "sour_water",
  fields: [
    { key: "given", options: ["temperature", "pressure"], start: "temperature" },
    { key: "temperature", kind: "temperature", start: 353.15, when: is("given", "temperature") },
    { key: "pressure", kind: "pressure", start: 1.5e5, when: is("given", "pressure") },
    { heading: "dissolved" },
    { key: "nh3_fraction", kind: "fraction", start: 0.02 },
    { key: "co2_fraction", kind: "fraction", start: 0.005 },
    { key: "h2s_fraction", kind: "fraction", start: 0.02 },
    { key: "caustic_fraction", kind: "fraction", start: 0 },
  ],
  figures: [["total_pressure", "pressure"], ["boiling_temperature", "temperature", 1], ["ph", "number", 2], ["ionic_strength", "loading"], ["free_ammonia", "fraction", 3], ["free_co2", "fraction", 4], ["free_h2s", "fraction", 4]],
  charts: [
    { key: "pressures", x: "temperature", xKind: "temperature", y: ["nh3_pressure", "co2_pressure", "h2s_pressure", "water_pressure"], yKind: "pressure", from: 0 },
    { key: "ph_by_temperature", x: "temperature", xKind: "temperature", y: ["ph_line"], yKind: "number" },
  ],
};

/** Water taken out of gas by triethylene glycol (T354). */
export const GLYCOL_DRYING: ModelDef = {
  tool: "glycol_drying",
  fields: [
    { heading: "gas" },
    { key: "gas_flow", kind: "molar_flow", start: 1000 },
    { key: "pressure", kind: "pressure", start: 6e6 },
    { key: "temperature", kind: "temperature", start: 308.15 },
    { key: "wet_gas", options: ["saturated", "given"], start: "saturated" },
    { key: "water_fraction", kind: "ppm", start: 1e-3, when: is("wet_gas", "given") },
    { heading: "glycol_side" },
    { key: "task", options: ["rate", "find"], start: "rate" },
    { key: "lean_glycol", kind: "fraction", start: 0.99, when: is("task", "rate") },
    { key: "wanted_dew_point", kind: "temperature", start: 265.15, when: is("task", "find") },
    { key: "glycol_ratio", kind: "number", start: 25 },
    { key: "stages", kind: "number", start: 1.5 },
    { key: "reboiler_pressure", kind: "pressure", start: 101325 },
  ],
  figures: [["dew_point", "temperature", 1], ["frost_point", "temperature", 1], ["dew_depression", "temperature_difference", 1], ["best_dew_point", "temperature", 1], ["lean_glycol", "fraction", 5], ["rich_glycol", "fraction", 4], ["circulation", "mass_flow"], ["removed_water", "mass_flow"],
    ["water_in", "ppm", 0], ["water_out", "ppm", 1], ["water_activity", "fraction", 4], ["reboiler_temperature", "temperature", 0]],
  charts: [
    { key: "dew_by_glycol", x: "glycol", xKind: "fraction", y: ["equilibrium_dew_point"], yKind: "temperature" },
    { key: "boiling_by_glycol", x: "glycol", xKind: "fraction", y: ["boiling"], yKind: "temperature" },
  ],
};

/** Hydrate of a gas mixture with liquid water or ice (T355, T1302). */
export const GAS_HYDRATE: ModelDef = {
  tool: "gas_hydrate", from: { stream: "any" },
  fields: [
    { key: "temperature", kind: "temperature", start: 278.15 },
    { key: "pressure", kind: "pressure" },
    { key: "water_activity", kind: "fraction", start: 1 },
  ],
  figures: [["hydrate_temperature", "temperature", 1], ["margin", "temperature_difference", 1], ["hydrate_pressure", "pressure"], ["structure", "number", 0], ["hydration_number", "number", 2]],
  charts: [{ key: "boundary", x: "line_temperature", xKind: "temperature", y: ["boundary"], yKind: "pressure", from: 0 }],
};

/** Dry ice and other pure solids beside gas and liquid (T356, T357). */
export const SOLID_FLASH: ModelDef = {
  tool: "solid_flash", from: { stream: "any" },
  fields: [
    { key: "solids", options: ["co2", "all"], start: "co2" },
    { key: "pressure", kind: "pressure" },
    { key: "given", options: ["temperature", "duty"], start: "temperature" },
    { key: "temperature", kind: "temperature", start: 190, when: is("given", "temperature") },
    { key: "duty", kind: "power", start: 0, when: is("given", "duty") },
  ],
  figures: [["first_solid", "temperature", 1], ["margin", "temperature_difference", 1], ["end_temperature", "temperature", 1], ["heat", "power"], ["solid_share", "fraction"], ["solid_flow", "molar_flow"], ["gas_flow", "molar_flow"], ["liquid_flow", "molar_flow"], ["second_liquid_flow", "molar_flow"]],
  charts: [{ key: "freezing_line_by_pressure", x: "line_pressure", xKind: "pressure", y: ["freezing_line"], yKind: "temperature" }],
};
