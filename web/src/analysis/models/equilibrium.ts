import type { ModelDef } from "./types";

export const POLYMER_SOLUTION: ModelDef = {
  tool: "polymer_solution",
  fields: [
    { heading: "polymer" },
    { key: "molar_mass", kind: "molar_mass", start: 100 },
    { key: "polymer_density", kind: "density", start: 1050 },
    { heading: "solvent" },
    { key: "solvent_volume", kind: "molar_volume", start: 1.069e-4 },
    { heading: "mixture" },
    { key: "chi", kind: "number", start: 0.6 },
    { key: "temperature", kind: "temperature", start: 298.15 },
    { key: "volume_fraction", kind: "fraction", start: 0.1 },
  ],
  figures: [["chain_length", "number", 0], ["solvent_activity", "fraction", 5], ["osmotic_pressure", "pressure"], ["critical_chi", "fraction", 4], ["critical_fraction", "fraction", 4],
    ["dilute_fraction", "fraction", 6], ["concentrated_fraction", "fraction", 4], ["concentrated_share", "fraction", 4], ["spinodal_low", "fraction", 5], ["spinodal_high", "fraction", 4]],
  charts: [
    { key: "activity", x: "fraction", xKind: "fraction", y: ["solvent_activity", "ideal_activity"], yKind: "fraction", from: 0 },
    { key: "stability", x: "fraction", xKind: "fraction", y: ["spinodal_chi"], yKind: "fraction", from: 0 },
  ],
};

export const METHANE_HYDRATE: ModelDef = {
  tool: "methane_hydrate",
  fields: [
    { key: "temperature", kind: "temperature", start: 278.15 },
    { key: "pressure", kind: "pressure", start: 6e6 },
  ],
  figures: [["hydrate_pressure", "pressure"], ["hydrate_temperature", "temperature"], ["margin", "temperature_difference"]],
  charts: [{ key: "boundary", x: "temperature", xKind: "temperature", y: ["boundary"], yKind: "pressure", from: 0 }],
};
