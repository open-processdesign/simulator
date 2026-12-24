import type { Field, Form, ModelDef } from "./types";

const is = (key: string, ...values: string[]) => (form: Form) => values.includes(String(form[key]));
const ATM = 101325;
const SET: Field[] = [
  { key: "set_pressure", kind: "pressure", start: 1.1e6 },
  { key: "overpressure", kind: "fraction", start: 0.1 },
  { key: "back_pressure", kind: "pressure", start: ATM },
];
export const ORIFICES = ["D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "Q", "R", "T"];

/** Orifice for gas, liquid, flashing or two-phase flow (T491). */
export const RELIEF_FLOW: ModelDef = {
  tool: "relief_flow", from: { stream: "any" },
  fields: [
    ...SET,
    { key: "condition", options: ["temperature", "quality"], start: "temperature" },
    { key: "temperature", kind: "temperature", when: is("condition", "temperature") },
    { key: "quality", kind: "fraction", start: 0, when: is("condition", "quality") },
    { key: "mass_flow", kind: "mass_flow" },
    { key: "discharge_coefficient", kind: "fraction" },
    { key: "combination", check: true },
  ],
  figures: [["area", "orifice_area"], ["orifice_area", "orifice_area"], ["relief_load", "mass_flow"], ["capacity", "mass_flow"], ["mass_flux", "mass_flux", 0], ["discharge_coefficient", "fraction", 3], ["relieving_pressure", "pressure"], ["relieving_temperature", "temperature", 1], ["inlet_vapour", "fraction"],
    ["throat_pressure", "pressure"], ["throat_temperature", "temperature", 1], ["throat_vapour", "fraction"], ["omega", "number", 3], ["omega_area", "orifice_area"]],
  charts: [{ key: "flux_by_pressure", x: "pressure", xKind: "pressure", y: ["flux"], yKind: "mass_flux", from: 0 }, { key: "vapour_by_pressure", x: "pressure", xKind: "pressure", y: ["vapour"], yKind: "fraction", from: 0 }],
};

/** An installed valve with its lines (T496, T497). */
export const RELIEF_RATING: ModelDef = {
  tool: "relief_rating", from: { stream: "any" },
  fields: [
    { key: "valve", options: ["conventional", "balanced", "pilot"], start: "conventional" },
    { key: "orifice", options: ORIFICES, start: "K" },
    { key: "orifice_area", kind: "orifice_area" },
    { key: "discharge_coefficient", kind: "fraction" },
    ...SET,
    { key: "temperature", kind: "temperature" },
    { key: "mass_flow", kind: "mass_flow" },
    { heading: "inlet_line" },
    { key: "inlet_length", kind: "length", start: 1 },
    { key: "inlet_diameter", kind: "diameter", start: 0.0779 },
    { key: "inlet_losses", kind: "number", start: 0.5 },
    { heading: "outlet_line" },
    { key: "outlet_length", kind: "length", start: 5 },
    { key: "outlet_diameter", kind: "diameter", start: 0.1541 },
    { key: "outlet_losses", kind: "number", start: 0.6 },
    { key: "roughness", kind: "roughness", start: 4.5e-5 },
  ],
  figures: [["capacity", "mass_flow"], ["capacity_free", "mass_flow"], ["relief_load", "mass_flow"], ["load_share", "fraction", 3], ["orifice_area", "orifice_area"], ["relieving_pressure", "pressure"], ["inlet_loss", "pressure_drop"], ["inlet_loss_share", "fraction"],
    ["outlet_pressure", "pressure"], ["built_up", "pressure_drop"], ["built_up_share", "fraction"], ["outlet_velocity", "velocity", 1], ["outlet_mach", "number", 3], ["outlet_temperature", "temperature", 1], ["roughness", "roughness"]],
};

/** Bursting disc by its discharge coefficient or its flow resistance (T498). */
export const RUPTURE_DISK: ModelDef = {
  tool: "rupture_disk", from: { stream: "any" },
  fields: [
    { key: "service", options: ["sole", "secondary", "fire"], start: "sole" },
    { key: "design_pressure", kind: "pressure", start: 1.1e6 },
    { key: "burst_pressure", kind: "pressure" },
    { key: "back_pressure", kind: "pressure", start: ATM },
    { key: "temperature", kind: "temperature" },
    { key: "mass_flow", kind: "mass_flow" },
    { key: "diameter", kind: "diameter", start: 0.0779 },
    { key: "disk_resistance", kind: "number", start: 2.4 },
    { key: "inlet_length", kind: "length", start: 0.3 },
    { key: "outlet_length", kind: "length", start: 10 },
    { key: "losses", kind: "number", start: 0.5 },
    { key: "entrance", kind: "number", start: 0.5 },
    { key: "roughness", kind: "roughness", start: 4.5e-5 },
  ],
  figures: [["capacity", "mass_flow"], ["relief_load", "mass_flow"], ["load_share", "fraction", 3], ["least_diameter", "diameter"], ["coefficient_capacity", "mass_flow"], ["resistance_capacity", "mass_flow"], ["relieving_pressure", "pressure"], ["marked_limit", "pressure"], ["burst_low", "pressure"], ["burst_high", "pressure"], ["roughness", "roughness"]],
  charts: [{ key: "capacity_by_bore", x: "bore", xKind: "diameter", y: ["by_coefficient", "by_resistance"], yKind: "mass_flow", from: 0 }],
};

/** Pressures and Mach numbers in the header to a flare or vent (T499). */
export const FLARE_HEADER: ModelDef = {
  tool: "flare_header",
  fields: [
    { key: "pipes", named: true, columns: [{ key: "to", of: "pipes", options: ["tip"] }, { key: "length", kind: "length" }, { key: "diameter", kind: "diameter" }, { key: "losses", kind: "number" }], rows: [
      { name: "Stack", to: "tip", length: 40, diameter: 0.4, losses: 1 },
      { name: "Header", to: "Stack", length: 150, diameter: 0.4, losses: 1.5 },
      { name: "A", to: "Header", length: 30, diameter: 0.2, losses: 0.8 },
      { name: "B", to: "Header", length: 50, diameter: 0.2, losses: 0.8 },
    ] },
    { key: "sources", stacked: true, named: true, columns: [{ key: "pipe", of: "pipes" }, { key: "mass_flow", kind: "mass_flow" }, { key: "molar_mass", kind: "molar_mass" }, { key: "temperature", kind: "temperature" }, { key: "heat_capacity_ratio", kind: "number" }, { key: "allowed", kind: "pressure", optional: true }], rows: [
      { name: "PSV-1", pipe: "A", mass_flow: 5, molar_mass: 0.03, temperature: 350, heat_capacity_ratio: 1.25, allowed: 200000 },
      { name: "PSV-2", pipe: "B", mass_flow: 3, molar_mass: 0.044, temperature: 320, heat_capacity_ratio: 1.13, allowed: 200000 },
    ] },
    { key: "end_pressure", kind: "pressure", start: ATM },
    { key: "mach_limit", kind: "number", start: 0.5 },
    { key: "viscosity", kind: "viscosity", start: 1.2e-5 },
    { key: "roughness", kind: "roughness", start: 4.5e-5 },
  ],
  figures: [["total_flow", "mass_flow"], ["highest_pressure", "pressure"], ["highest_mach", "number", 3], ["tip_mach", "number", 3], ["mixed_molar_mass", "molar_mass"], ["mixed_temperature", "temperature", 1], ["roughness", "roughness"]],
};

/** A vessel that is let down through an orifice, in a fire or not (T493, T494). */
export const BLOWDOWN: ModelDef = {
  tool: "blowdown", from: { stream: "any" },
  fields: [
    { heading: "vessel" },
    { key: "position", options: ["upright", "lying"], start: "upright" },
    { key: "diameter", kind: "length", start: 2 },
    { key: "length", kind: "length", start: 6 },
    { key: "wall_thickness", kind: "diameter", start: 0.025 },
    { key: "level", kind: "fraction", start: 0 },
    { key: "start_pressure", kind: "pressure" },
    { key: "temperature", kind: "temperature" },
    { heading: "letting_down" },
    { key: "outlet", options: ["vapour", "liquid"], start: "vapour" },
    { key: "orifice", kind: "diameter" },
    { key: "discharge_coefficient", kind: "fraction", start: 0.85 },
    { key: "back_pressure", kind: "pressure", start: ATM },
    { key: "target_pressure", kind: "pressure" },
    { key: "target_time", kind: "time", start: 900 },
    { key: "duration", kind: "time" },
    { heading: "heat" },
    { key: "fire", options: ["none", "pool", "jet"], start: "none" },
    { key: "outside_coefficient", kind: "htc", start: 8, when: is("fire", "none") },
    { key: "surroundings", kind: "temperature", when: is("fire", "none") },
    { key: "liquid_coefficient", kind: "htc", start: 1000, when: (f) => Number(f.level ?? 0) > 0 },
  ],
  figures: [["orifice", "diameter"], ["aim_pressure", "pressure"], ["aim_time", "time", 0], ["peak_flow", "mass_flow"], ["end_pressure", "pressure"], ["lowest_temperature", "temperature", 1], ["lowest_wall", "temperature", 1], ["highest_wall", "temperature", 1], ["start_mass", "mass", 1], ["released_mass", "mass", 1],
    ["material_error", "fraction", 6], ["energy_error", "fraction", 6]],
  charts: [
    { key: "pressure_over_time", x: "time", xKind: "time", y: ["pressure"], yKind: "pressure", from: 0 },
    { key: "temperatures_over_time", x: "time", xKind: "time", y: ["contents", "coldest_wall", "hottest_wall"], yKind: "temperature" },
    { key: "flow_over_time", x: "time", xKind: "time", y: ["flow"], yKind: "mass_flow", from: 0 },
    { key: "level_over_time", x: "time", xKind: "time", y: ["liquid_level"], yKind: "length", from: 0 },
  ],
};
