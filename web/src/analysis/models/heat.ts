import type { Field, ModelDef } from "./types";

const typed = (form: Record<string, unknown>) => form.typed === true;

/** Two single-phase streams typed by the user instead of a solved exchanger. */
const STREAMS: Field[] = (["hot", "cold"] as const).flatMap((side): Field[] => [
  { heading: side, when: typed },
  { key: `${side}.mass_flow`, kind: "mass_flow", start: side === "hot" ? 0.1 : 0.2, when: typed },
  { key: `${side}.inlet_temperature`, kind: "temperature", start: side === "hot" ? 373.15 : 303.15, when: typed },
  { key: `${side}.outlet_temperature`, kind: "temperature", start: side === "hot" ? 333.15 : undefined, when: typed },
  { key: `${side}.density`, kind: "density", start: side === "hot" ? 852 : 994, when: typed },
  { key: `${side}.specific_heat`, kind: "specific_heat", start: side === "hot" ? 2131 : 4178, when: typed },
  { key: `${side}.viscosity`, kind: "viscosity", start: side === "hot" ? 0.0325 : 0.000725, when: typed },
  { key: `${side}.conductivity`, kind: "conductivity", start: side === "hot" ? 0.138 : 0.625, when: typed },
]);

export const DOUBLE_PIPE: ModelDef = {
  tool: "double_pipe", from: { units: ["heat_exchanger"] }, typed: true,
  fields: [
    ...STREAMS,
    { heading: "geometry" },
    { key: "tube_side", options: ["cold", "hot"], start: "cold" },
    { key: "tube_inner_diameter", kind: "diameter", start: 0.0525 },
    { key: "tube_outer_diameter", kind: "diameter", start: 0.0603 },
    { key: "pipe_inner_diameter", kind: "diameter", start: 0.0779 },
    { key: "hairpin_length", kind: "length", start: 6 },
    { key: "wall_conductivity", kind: "conductivity", start: 45 },
    { key: "roughness", kind: "diameter", start: 4.6e-5 },
    { key: "fouling_tube", kind: "fouling", start: 0 },
    { key: "fouling_annulus", kind: "fouling", start: 0 },
    { key: "hairpin_loss", kind: "number", start: 1.5 },
    { heading: "task" },
    { key: "max_pressure_drop", kind: "pressure_difference", start: 1e5 },
    { key: "hairpins", kind: "number", whole: true },
    { key: "branches", kind: "number", whole: true },
  ],
  figures: [["hairpins", "number", 0], ["branches", "number", 0], ["area", "area", 2], ["area_required", "area", 2], ["overdesign", "fraction", 2], ["u_overall", "htc", 0],
    ["duty", "power"], ["mean_temperature_difference", "temperature_difference", 1]],
  sides: [["velocity", "velocity"], ["reynolds", "number", 0], ["h", "htc", 0], ["friction_factor", "fraction"], ["pressure_drop", "pressure_difference"]],
  request: ({ typed: _, ...request }) => request,
};
