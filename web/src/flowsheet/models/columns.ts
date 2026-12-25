import type { Setting, UnitModelDef } from "./types";

const numbers = (...names: string[]): Setting[] => names.map((spec) => ({ spec }));
const when = (value: string, ...names: string[]): Setting[] => names.map((spec) => ({ spec, when: ["pressure_profile", value] }));

const inside = (value: string, ...names: string[]): Setting[] => names.map((spec) => ({ spec, when: ["internals", value] }));

const STATES: Setting = { option: "steady_state", values: ["first", "cold", "hot"] };

const COLUMN: Omit<UnitModelDef, "type" | "category" | "prefix" | "drawings" | "pictures"> = {
  inlets: ["in", "in2", "in3"], outlets: ["top", "bottom"], family: "column",
  groups: [{ key: "number_of_stages", options: ["number_of_stages"] }, { key: "feed_stage", options: ["feed_stage"] }],
  specs: {
    feed_stage_in2: ["1", "number"], feed_stage_in3: ["1", "number"], reflux_mass_rate: ["kg/s", "mass_flow"], boilup_ratio: ["1", "number"], top_rate: ["mol/s", "molar_flow"], bottom_rate: ["mol/s", "molar_flow"], reboiler_duty: ["W", "power"],
    murphree_efficiency: ["1", "fraction"], stage_heat_loss: ["W", "power"], bottom_temperature: ["K", "temperature"], stage_pressure_drop: ["Pa", "pressure_difference"], column_diameter: ["m", "diameter"],
    tray_spacing: ["m", "length"], weir_height: ["m", "length"], tray_hole_diameter: ["m", "diameter"], hole_area_fraction: ["1", "fraction"], downcomer_area_fraction: ["1", "fraction"],
    stage_packing_height: ["m", "length"], packing_area: ["1/m", "specific_area"], packing_c1: ["1", "number"], packing_c2: ["1", "number"], packing_c3: ["1", "number"],
  },
  settings: [
    ...numbers("feed_stage_in2", "feed_stage_in3"),
    { option: "condenser", values: ["none", "partial", "total"] }, { option: "reboiler", values: ["none", "kettle"] },
    ...numbers("reflux_ratio", "reflux_mass_rate", "top_rate", "bottom_rate", "boilup_ratio", "reboiler_duty", "murphree_efficiency", "temperature", "bottom_temperature", "stage_heat_loss", "pressure"),
    { option: "pressure_profile", values: ["given", "trays", "packing"] },
    ...when("given", "stage_pressure_drop"), ...when("trays", "column_diameter"), ...when("packing", "column_diameter"),
    ...when("trays", "tray_spacing", "weir_height", "tray_hole_diameter", "hole_area_fraction", "downcomer_area_fraction"),
    ...when("packing", "stage_packing_height", "packing_area", "voidage", "packing_c1", "packing_c2", "packing_c3"),
  ],
  results: { column_pressure_drop: "pressure_difference", maximum_flooding: "fraction" },
  sources: ["seider", "wankat"],
};

/** Columns of equilibrium stages with any condenser and reboiler (T382, T383, T386, T388, T394), and of transfer rates (T379 to T381, T384, T385). */
export const COLUMN_MODELS: UnitModelDef[] = [
  {
    ...COLUMN, type: "stage_column", category: "separation", prefix: "C", drawings: { trays: "stages" }, pictures: { trays: "column_trays" },
    settings: [...COLUMN.settings, { option: "liquid_phases", values: ["one", "two"] }, STATES],
  },
  {
    ...COLUMN, type: "rate_based_column", category: "separation", prefix: "C", drawings: { trays: "stages" }, pictures: { trays: "column_trays" },
    specs: {
      ...Object.fromEntries(Object.entries(COLUMN.specs).filter(([name]) => name !== "murphree_efficiency")), packing_size: ["m", "diameter"], critical_tension: ["N/m", "surface_tension"], wetted_share: ["1", "fraction"],
      corrugation_height: ["m", "diameter"], corrugation_base: ["m", "diameter"], corrugation_angle: ["rad", "number"],
    },
    settings: [
      ...numbers("column_diameter"), { option: "internals", values: ["trays", "random", "structured"] },
      ...inside("trays", "tray_spacing", "weir_height", "downcomer_area_fraction", "tray_hole_diameter", "hole_area_fraction"),
      ...inside("random", "stage_packing_height", "packing_area", "packing_size", "critical_tension", "voidage", "packing_c1", "packing_c2", "packing_c3"),
      ...inside("structured", "stage_packing_height", "packing_area", "voidage", "corrugation_height", "corrugation_base", "corrugation_angle", "wetted_share", "packing_c1", "packing_c2", "packing_c3"),
      { option: "packing_surface", values: ["gauze", "steel", "plastic"], when: ["internals", "structured"] },
      ...COLUMN.settings.filter((s) => !("when" in s) && !("option" in s && s.option === "pressure_profile") && !("spec" in s && s.spec === "murphree_efficiency")),
      { option: "pressure_profile", values: ["given", "calculated"] }, ...when("given", "stage_pressure_drop"),
    ],
  },
  {
    ...COLUMN, type: "reactive_column", category: "reaction", prefix: "RC", kinetics: true, drawings: { trays: "reactive_stages" }, pictures: { trays: "column_trays" },
    specs: { ...COLUMN.specs, first_reactive_stage: ["1", "number"], last_reactive_stage: ["1", "number"], stage_holdup: ["m3", "volume"] },
    settings: [...numbers("first_reactive_stage", "last_reactive_stage", "stage_holdup", "catalyst_density"), ...COLUMN.settings, STATES],
  },
];
