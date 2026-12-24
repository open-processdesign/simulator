import type { Form, ModelDef } from "./types";

const is = (key: string, value: string) => (form: Form) => form[key] === value;
const BATCH = is("mode", "batch");

/** Cycle, area and cake for the filter unit of the flowsheet (T449). */
export const FILTER_CYCLE: ModelDef = {
  tool: "filter_cycle", from: { units: ["filter"] },
  fields: [
    { key: "mode", options: ["batch", "drum"], start: "batch" },
    { key: "pressure_drop", kind: "pressure_difference", start: 2e5 },
    { key: "cake_resistance", kind: "cake_resistance", start: 5e10 },
    { key: "compressibility", kind: "number", start: 0 },
    { key: "medium_resistance", kind: "medium_resistance", start: 1e11 },
    { key: "cake_porosity", kind: "fraction", start: 0.4 },
    { key: "basis", options: ["time", "area"], start: "time", when: BATCH },
    { key: "filtration_time", kind: "time", start: 1800, when: (f) => BATCH(f) && f.basis !== "area" },
    { key: "filter_area", kind: "area", start: 10, when: (f) => BATCH(f) && f.basis === "area" },
    { key: "filters", kind: "number", start: 1, whole: true, when: BATCH },
    { key: "wash_ratio", kind: "number", start: 0.1, when: BATCH },
    { key: "wash_rate_share", kind: "fraction", start: 1, when: BATCH },
    { key: "turnaround_time", kind: "time", start: 1200, when: BATCH },
    { key: "drum_turn_time", kind: "time", start: 250, when: is("mode", "drum") },
    { key: "submerged_share", kind: "fraction", start: 0.33, when: is("mode", "drum") },
  ],
  figures: [["filter_area", "area"], ["filtration_time", "time", 0], ["washing_time", "time", 0], ["cycle_time", "time", 0], ["filtrate_per_cycle", "volume"], ["cake_per_cycle", "mass", 1], ["best_time", "time", 0], ["least_area", "area"],
    ["cake_thickness", "diameter"], ["cake_load", "number", 2], ["filtrate_flux", "settling_velocity"], ["specific_cake_resistance", "cake_resistance"], ["medium_share", "fraction"]],
  charts: [{ key: "filtrate", x: "time", xKind: "time", y: ["filtrate"], yKind: "volume", from: 0 }, { key: "filter_area", x: "drum_turn_time", xKind: "time", y: ["filter_area"], yKind: "area", from: 0 }],
  request: ({ basis: _, ...request }) => request,
};
