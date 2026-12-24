import type { Field, Form, ModelDef } from "./types";

const is = (key: string, ...values: string[]) => (form: Form) => values.includes(String(form[key]));
const COLUMN: Field[] = [
  { heading: "column" },
  { key: "charge", kind: "amount", components: true, start: 5000 },
  { key: "pressure", kind: "pressure", start: 101325 },
  { key: "stages", kind: "number", start: 8, whole: true },
  { key: "drum_holdup", kind: "amount", start: 50 },
  { key: "stage_liquid", options: ["constant", "weir", "packing"], start: "constant" },
  { key: "stage_holdup", kind: "amount", start: 20, when: is("stage_liquid", "constant") },
  { key: "tray_area", kind: "area", start: 0.2, when: is("stage_liquid", "weir") },
  { key: "weir_length", kind: "length", start: 0.4, when: is("stage_liquid", "weir") },
  { key: "weir_height", kind: "length", start: 0.05, when: is("stage_liquid", "weir") },
  { key: "column_area", kind: "area", start: 0.2, when: is("stage_liquid", "packing") },
  { key: "packed_height", kind: "length", start: 0.5, when: is("stage_liquid", "packing") },
  { key: "packing_area", kind: "specific_area", start: 250, when: is("stage_liquid", "packing") },
];
const FRACTION = is("until", "drum_fraction", "receiver_fraction", "still_fraction");
const END: [string, string, (row: Form) => boolean][] = [["end_time", "time", is("until", "time")], ["end_amount", "amount", is("until", "receiver_amount", "still_amount")], ["end_fraction", "fraction", FRACTION], ["end_temperature", "temperature", is("until", "still_temperature")]];

/** Rigorous batch rectifier with steps and cuts (T396-T402). */
export const BATCH_RECTIFIER: ModelDef = {
  tool: "batch_rectifier", document: true, components: 2,
  fields: [
    ...COLUMN,
    { key: "steps", stacked: true, named: true, columns: [
      { key: "reflux", options: ["total", "ratio", "purity"] },
      { key: "ratio", kind: "number", when: is("reflux", "ratio") },
      { key: "end_ratio", kind: "number", optional: true, when: is("reflux", "ratio") },
      { key: "ramp_time", kind: "time", when: (r) => r.reflux === "ratio" && r.end_ratio != null },
      { key: "purity", kind: "fraction", when: is("reflux", "purity") },
      { key: "lowest_ratio", kind: "number", when: is("reflux", "purity") },
      { key: "duty", kind: "power" },
      { key: "receiver", kind: "number", when: is("reflux", "ratio", "purity") },
      { key: "until", options: ["time", "receiver_amount", "still_amount", "drum_fraction", "receiver_fraction", "still_fraction", "still_temperature"] },
      { key: "component", component: true, when: (r) => r.reflux === "purity" || FRACTION(r) },
      ...END.map(([key, kind, when]) => ({ key, kind, when })),
    ], rows: [
      { name: "Start", reflux: "total", ratio: 2, end_ratio: null, ramp_time: 3600, purity: 0.95, lowest_ratio: 0.5, duty: 100000, receiver: 1, until: "time", end_time: 1800, end_amount: 1000, end_fraction: 0.95, end_temperature: 380 },
      { name: "Product", reflux: "ratio", ratio: 3, end_ratio: null, ramp_time: 3600, purity: 0.95, lowest_ratio: 0.5, duty: 100000, receiver: 1, until: "receiver_amount", end_time: 3600, end_amount: 2500, end_fraction: 0.95, end_temperature: 380 },
    ] },
  ],
  figures: [["batch_time", "time", 0], ["product_amount", "amount", 1], ["product_mass", "mass", 1], ["product_purity", "fraction"], ["product_recovery", "fraction"], ["still_left", "amount", 1], ["column_left", "amount", 1], ["heat_in", "energy", 0], ["heat_out", "energy", 0],
    ["material_error", "fraction", 6], ["energy_error", "fraction", 6]],
  charts: [
    { key: "drum", x: "time", xKind: "time", y: ["drum_*"], yKind: "fraction", from: 0 },
    { key: "still", x: "time", xKind: "time", y: ["still_*"], yKind: "fraction", from: 0 },
    { key: "temperatures", x: "time", xKind: "time", y: ["top_temperature", "bottom_temperature"], yKind: "temperature" },
    { key: "reflux_over_time", x: "time", xKind: "time", y: ["reflux"], yKind: "number", from: 0 },
  ],
  request: ({ steps, ...request }) => ({ ...request, steps: (steps as Record<string, unknown>[]).map(({ end_time, end_amount, end_fraction, end_temperature, receiver, ...step }) => (
    { ...step, receiver: Math.round(Number(receiver ?? 1)), value: end_time ?? end_amount ?? end_fraction ?? end_temperature })) }),
};

/** Reflux ratio with the largest product per time (T403). */
export const BATCH_CYCLE: ModelDef = {
  tool: "batch_cycle", document: true, components: 2,
  fields: [
    { heading: "product" },
    { key: "component", component: true },
    { key: "product_purity", kind: "fraction", start: 0.98 },
    { key: "lowest_recovery", kind: "fraction", start: 0 },
    { key: "longest_batch", kind: "time" },
    { key: "turnaround", kind: "time", start: 1800 },
    { key: "duty", kind: "power", start: 100000 },
    { key: "total_reflux_time", kind: "time" },
    { key: "lowest_ratio", kind: "number", start: 0.5 },
    { key: "highest_ratio", kind: "number", start: 20 },
    ...COLUMN,
  ],
  figures: [["best_ratio", "number", 3], ["product_rate", "molar_flow"], ["product_amount", "amount", 1], ["product_of_component", "mass", 1], ["average_purity", "fraction"], ["product_recovery", "fraction"], ["start_up_time", "time", 0], ["batch_time", "time", 0], ["cycle_time", "time", 0], ["batches_per_year", "number", 0]],
  charts: [{ key: "rate_by_ratio", x: "ratio", xKind: "number", y: ["product_rate"], yKind: "molar_flow", from: 0 }, { key: "recovery_by_ratio", x: "ratio", xKind: "number", y: ["product_recovery"], yKind: "fraction", from: 0 }],
};
