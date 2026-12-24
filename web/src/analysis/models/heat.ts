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
    { key: "roughness", kind: "roughness", start: 4.6e-5 },
    { key: "fouling_tube", kind: "fouling", start: 0 },
    { key: "fouling_annulus", kind: "fouling", start: 0 },
    { key: "hairpin_loss", kind: "number", start: 1.5 },
    { heading: "task" },
    { key: "max_pressure_drop", kind: "pressure_difference", start: 1e5 },
    { key: "hairpins", kind: "number", whole: true },
    { key: "branches", kind: "number", whole: true },
  ],
  figures: [["hairpins", "number", 0], ["branches", "number", 0], ["area", "area", 2], ["area_required", "area", 2], ["overdesign", "fraction", 2], ["u_overall", "htc", 0],
    ["duty", "power"], ["mean_temperature_difference", "temperature_difference", 1], ["ua_required", "ua"]],
  sides: [["velocity", "velocity"], ["reynolds", "number", 0], ["h", "htc", 0], ["friction_factor", "fraction"], ["pressure_drop", "pressure_difference"]],
  request: ({ typed: _, ...request }) => request,
};

/** Properties of a saturated fluid typed by the user. */
const SATURATED: Field[] = [
  { heading: "fluid", when: typed },
  ...([["saturation_temperature", "temperature", 373.15], ["pressure", "pressure", 101325], ["critical_pressure", "pressure", 22064000], ["molar_mass", "molar_mass", 0.018015],
    ["latent_heat", "specific_energy", 2257000], ["density_liquid", "density", 958], ["density_vapor", "density", 0.596], ["viscosity_liquid", "viscosity", 0.000279],
    ["viscosity_vapor", "viscosity", 0.0000123], ["conductivity_liquid", "conductivity", 0.68], ["specific_heat_liquid", "specific_heat", 4217], ["surface_tension", "surface_tension", 0.0589]] as const)
    .map(([key, kind, start]): Field => ({ key: `fluid.${key}`, kind, start, when: typed })),
];

const service = (...names: string[]) => (form: Record<string, unknown>) => names.includes(String(form.service));
const IN_FLOW = service("condensing_tube", "boiling_tube", "boiling_plate");

export const PHASE_CHANGE: ModelDef = {
  tool: "phase_change", from: { stream: "any" }, typed: true,
  fields: [
    { key: "service", options: ["condensing_tube", "condensing_wall", "condensing_tubes", "boiling_tube", "boiling_pool", "boiling_plate"], start: "condensing_tube" },
    { key: "mass_flow", kind: "mass_flow", start: 0.02, when: IN_FLOW },
    { key: "diameter", kind: "diameter", start: 0.02, when: service("condensing_tube", "boiling_tube", "condensing_tubes") },
    { key: "plate_width", kind: "length", start: 0.3, when: service("boiling_plate") },
    { key: "gap", kind: "diameter", start: 0.003, when: service("boiling_plate") },
    { key: "corrugation_pitch", kind: "diameter", start: 0.01, when: service("boiling_plate") },
    { key: "chevron_angle", kind: "number", start: 45, when: service("boiling_plate") },
    { key: "length", kind: "length", start: 3, when: service("condensing_tube", "boiling_tube", "boiling_plate", "condensing_wall") },
    { key: "rows", kind: "number", start: 10, whole: true, when: service("condensing_tubes") },
    { key: "quality_in", kind: "fraction", when: IN_FLOW },
    { key: "quality_out", kind: "fraction", when: IN_FLOW },
    { key: "temperature_difference", kind: "temperature_difference", start: 10, when: service("condensing_wall", "condensing_tubes") },
    { key: "heat_flux", kind: "heat_flux", start: 50000, when: service("boiling_tube", "boiling_pool", "boiling_plate") },
    ...SATURATED,
  ],
  figures: [["h", "htc", 0], ["superheat", "temperature_difference", 1], ["heat_flux", "heat_flux"], ["condensation_rate", "mass_flux"], ["film_reynolds", "number", 0],
    ["critical_heat_flux", "heat_flux"], ["mass_flux", "mass_flux", 2], ["liquid_reynolds", "number", 0], ["pressure_drop", "pressure_difference"], ["friction_drop", "pressure_difference"],
    ["acceleration_drop", "pressure_difference"], ["heat_flux_from_balance", "heat_flux"], ["saturation_temperature", "temperature"], ["latent_heat", "specific_energy"]],
  charts: [{ key: "h", x: "quality", xKind: "fraction", y: ["shah", "cavallini", "boyko", "akers", "liu_winterton", "chen", "amalfi", "han_lee_kim", "yan_lin"], yKind: "htc", from: 0 }],
  // Usual ends when the user leaves them open: all the vapour condenses, or most of the liquid boils.
  request: ({ typed: _, ...request }) => (IN_FLOW(request) ? { quality_in: request.service === "condensing_tube" ? 1 : 0, quality_out: request.service === "condensing_tube" ? 0 : 0.7, ...request } : request),
};

const KETTLE = service("kettle"), VERTICAL = service("thermosiphon", "forced");

export const REBOILER: ModelDef = {
  tool: "reboiler", from: { stream: "any" }, typed: true,
  fields: [
    { key: "service", options: ["kettle", "thermosiphon", "forced"], start: "kettle" },
    { key: "duty", kind: "power" },
    { key: "feed_temperature", kind: "temperature", when: KETTLE },
    { key: "circulation", kind: "mass_flow", start: 20, when: service("forced") },
    { heading: "heating" },
    { key: "heating_temperature", kind: "temperature", start: 453.15 },
    { key: "heating_coefficient", kind: "htc", start: 8000 },
    { key: "fouling_heating", kind: "fouling", start: 0.0002 },
    { key: "fouling_process", kind: "fouling", start: 0.0001 },
    { heading: "geometry" },
    { key: "tubes", kind: "number", start: 52, whole: true },
    { key: "outer_diameter", kind: "diameter", start: 0.03 },
    { key: "inner_diameter", kind: "diameter", start: 0.025 },
    { key: "length", kind: "length", start: 2.4 },
    { key: "wall_conductivity", kind: "conductivity", start: 55 },
    { key: "pitch", kind: "diameter", start: 0.045, when: KETTLE },
    { key: "layout", options: ["square", "triangular"], start: "square", when: KETTLE },
    { key: "shell_diameter", kind: "length", start: 0.84, when: KETTLE },
    { key: "liquid_level", kind: "length", start: 0.5, when: KETTLE },
    { key: "boiling_method", options: ["mostinski", "cooper"], start: "mostinski", when: KETTLE },
    { key: "liquid_head", kind: "length", start: 2.4, when: VERTICAL },
    { key: "feed_diameter", kind: "diameter", start: 0.15, when: VERTICAL },
    { key: "feed_length", kind: "length", start: 10, when: VERTICAL },
    { key: "return_diameter", kind: "diameter", start: 0.25, when: VERTICAL },
    { key: "return_length", kind: "length", start: 10, when: VERTICAL },
    { key: "roughness", kind: "roughness", start: 4.6e-5, when: VERTICAL },
    ...SATURATED,
  ],
  figures: [["available_duty", "power"], ["duty_share", "fraction", 2], ["area", "area", 2], ["u_overall", "htc", 0], ["heat_flux", "heat_flux"], ["h_boiling", "htc", 0],
    ["allowed_heat_flux", "heat_flux"], ["critical_heat_flux", "heat_flux"], ["surface_velocity", "velocity"], ["surface_velocity_limit", "velocity"],
    ["circulation", "mass_flow"], ["circulation_ratio", "number", 1], ["outlet_quality", "fraction"], ["vapor_mass_flow", "mass_flow"], ["mass_flux", "mass_flux", 2], ["sensible_length", "length", 2],
    ["liquid_head_pressure", "pressure_difference"], ["feed_line_drop", "pressure_difference"], ["static_drop", "pressure_difference"], ["friction_drop", "pressure_difference"],
    ["acceleration_drop", "pressure_difference"], ["return_line_drop", "pressure_difference"], ["pump_pressure", "pressure_difference"], ["saturation_temperature", "temperature"]],
  charts: [{ key: "coefficient", x: "height", xKind: "length", y: ["coefficient"], yKind: "htc", from: 0 }, { key: "quality", x: "height", xKind: "length", y: ["quality"], yKind: "fraction", from: 0 }],
  request: ({ typed: _, ...request }) => request,
};
