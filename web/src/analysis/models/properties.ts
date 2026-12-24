import type { ModelDef } from "./types";

const equation = (...names: string[]) => (form: Record<string, unknown>) => names.includes(form.equation as string);

// Vapour pressure of water in kPa, IAPWS-95, rounded to four digits.
const DATA = `T P
300 3.537
305 4.719
310 6.231
315 8.145
320 10.55
325 13.53
330 17.21
335 21.72
340 27.19
345 33.78
350 41.68`;

export const PROPERTY_FIT: ModelDef = {
  tool: "property_fit",
  fields: [
    { key: "equation", options: ["ANTOINE", "DIPPR101", "WAGNER25", "WAGNER36", "DIPPR100", "DIPPR102", "DIPPR105", "DIPPR106", "DIPPR107", "DIPPR116"], start: "ANTOINE" },
    { key: "data", text: 11, start: DATA },
    { key: "terms", kind: "number", whole: true, when: equation("DIPPR100", "DIPPR101", "DIPPR102", "DIPPR106", "DIPPR116") },
    { key: "exponent", kind: "number", start: 6, when: (f) => f.equation === "DIPPR101" && f.terms === 4 },
    { key: "critical_temperature", kind: "temperature", when: equation("DIPPR105", "DIPPR106", "DIPPR116", "WAGNER25", "WAGNER36") },
    { key: "critical_pressure", kind: "pressure", when: equation("WAGNER25", "WAGNER36") },
    { key: "factor", kind: "number", start: 1, when: equation("WAGNER25", "WAGNER36") },
    { key: "weighting", options: ["relative", "absolute", "given"], start: "relative" },
    { key: "temperature", kind: "temperature" },
  ],
  figures: [["points", "number", 0], ["constants", "number", 0], ["mean_deviation", "fraction", 4], ["largest_deviation", "fraction", 4], ["standard_deviation", "number"], ["sum_of_squares", "number"], ["condition_number", "number", 1],
    ["lowest_temperature", "temperature"], ["highest_temperature", "temperature"], ["value_there", "number"], ["band_there", "number"]],
  charts: [{ key: "curve_chart", x: "temperature", xKind: "temperature", y: ["curve", "curve_low", "curve_high"], yKind: "number" }],
};
