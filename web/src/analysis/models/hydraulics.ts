import type { ModelDef } from "./types";

/** The three-reservoir problem with a pump, for the liquid of the solved stream. */
export const PRESSURE_NETWORK: ModelDef = {
  tool: "pressure_network", from: { stream: "any" },
  fields: [
    { key: "nodes", named: true, columns: [{ key: "elevation", kind: "length" }, { key: "pressure", kind: "pressure", optional: true }, { key: "outflow", kind: "mass_flow" }],
      rows: [{ name: "A", elevation: 0, pressure: 300000, outflow: 0 }, { name: "B", elevation: 0, pressure: null, outflow: 0 }, { name: "C", elevation: 5, pressure: null, outflow: 1 }, { name: "D", elevation: 2, pressure: 200000, outflow: 0 }] },
    { key: "pipes", stacked: true, named: true, columns: [{ key: "from", of: "nodes" }, { key: "to", of: "nodes" }, { key: "length", kind: "length" }, { key: "diameter", kind: "diameter" }, { key: "loss_coefficient", kind: "number" }, { key: "flow_direction", options: ["both", "one_way"] }],
      rows: [{ name: "1", from: "A", to: "B", length: 100, diameter: 0.1, loss_coefficient: 0, flow_direction: "both" }, { name: "2", from: "B", to: "C", length: 80, diameter: 0.08, loss_coefficient: 2, flow_direction: "both" },
        { name: "3", from: "C", to: "D", length: 60, diameter: 0.08, loss_coefficient: 0, flow_direction: "both" }] },
    { key: "pumps", stacked: true, named: true, least: 0, columns: [{ key: "from", of: "nodes" }, { key: "to", of: "nodes" }, { key: "shutoff_head", kind: "length" }, { key: "rated_flow", kind: "volumetric_flow" }, { key: "rated_head", kind: "length" }],
      rows: [], blank: { from: "A", to: "B", shutoff_head: 30, rated_flow: 0.01, rated_head: 22 } },
    { key: "roughness", kind: "roughness", start: 4.6e-5 },
    { key: "method", options: ["Beggs-Brill", "Lockhart_Martinelli", "Friedel", "Muller_Steinhagen_Heck", "Chisholm"], start: "Beggs-Brill" },
  ],
  figures: [["supply", "mass_flow"], ["lowest_pressure", "pressure"], ["highest_velocity", "velocity", 2], ["temperature", "temperature"], ["mass_imbalance", "mass_flow", 9], ["iterations", "number", 0]],
};

const is = (key: string, ...values: string[]) => (form: Record<string, unknown>) => values.includes(String(form[key]));
const LIQUID = is("service", "liquid"), GAS = is("service", "gas");

export const PIPE_TRANSIENT: ModelDef = {
  tool: "pipe_transient",
  fields: [
    { key: "service", options: ["liquid", "gas"], start: "liquid" },
    { key: "length", kind: "length", start: 1000 },
    { key: "diameter", kind: "diameter", start: 0.2 },
    { key: "roughness", kind: "roughness", start: 4.6e-5 },
    { key: "viscosity", kind: "viscosity", start: 1e-3 },
    { key: "density", kind: "density", start: 998, when: LIQUID },
    { key: "velocity", kind: "velocity", start: 1.5, when: LIQUID },
    { key: "reservoir_head", kind: "length", start: 100, when: LIQUID },
    { key: "closure_time", kind: "time", start: 1, when: LIQUID },
    { key: "bulk_modulus", kind: "pressure", start: 2.2e9, when: LIQUID },
    { key: "wall_modulus", kind: "pressure", start: 2e11, when: LIQUID },
    { key: "wall_thickness", kind: "diameter", start: 0.006, when: LIQUID },
    { key: "wave_speed", kind: "velocity", when: LIQUID },
    { key: "vapor_head", kind: "length", start: -10, when: LIQUID },
    { key: "inlet_pressure", kind: "pressure", start: 6e6, when: GAS },
    { key: "mass_flow", kind: "mass_flow", start: 1, when: GAS },
    { key: "new_flow", kind: "mass_flow", start: 0, when: GAS },
    { key: "temperature", kind: "temperature", start: 288.15, when: GAS },
    { key: "molar_mass", kind: "molar_mass", start: 0.017, when: GAS },
    { key: "compressibility", kind: "number", start: 0.88, when: GAS },
    { key: "time", kind: "time", start: 15 },
  ],
  figures: [["highest_pressure", "pressure"], ["highest_head", "length", 1], ["lowest_head", "length", 1], ["joukowsky_head", "length", 1], ["steady_valve_head", "length", 1], ["wave_speed", "velocity", 0], ["reflection_time", "time", 2],
    ["start_outlet_pressure", "pressure"], ["end_outlet_pressure", "pressure"], ["steady_outlet_pressure", "pressure"], ["start_inventory", "mass", 0], ["end_inventory", "mass", 0], ["volume_error", "fraction", 6], ["roughness", "roughness"]],
  charts: [
    { key: "heads", x: "time", xKind: "time", y: ["valve_head", "middle_head"], yKind: "length" }, { key: "outflow", x: "time", xKind: "time", y: ["outflow"], yKind: "volumetric_flow" },
    { key: "outlet_pressure", x: "time", xKind: "time", y: ["outlet_pressure"], yKind: "pressure" }, { key: "inventory", x: "time", xKind: "time", y: ["inventory"], yKind: "mass", from: 0 }, { key: "inflow", x: "time", xKind: "time", y: ["inflow"], yKind: "mass_flow" },
  ],
};

export const FLOW_METER: ModelDef = {
  tool: "flow_meter",
  fields: [
    { key: "solve_for", options: ["flow", "pressure_difference", "bore"], start: "flow" },
    { key: "meter", options: ["orifice", "nozzle", "venturi_machined", "venturi_cast", "venturi_welded"], start: "orifice" },
    { key: "taps", options: ["corner", "flange", "d_and_half"], start: "corner", when: is("meter", "orifice") },
    { key: "fluid", options: ["liquid", "gas"], start: "liquid" },
    { key: "pipe_diameter", kind: "diameter", start: 0.15 },
    { key: "bore", kind: "diameter", start: 0.09, when: is("solve_for", "flow", "pressure_difference") },
    { key: "mass_flow", kind: "mass_flow", start: 25, when: is("solve_for", "bore", "pressure_difference") },
    { key: "pressure_difference", kind: "pressure_difference", start: 25000, when: is("solve_for", "flow", "bore") },
    { key: "inlet_pressure", kind: "pressure", start: 5e5 },
    { key: "density", kind: "density", start: 998 },
    { key: "viscosity", kind: "viscosity", start: 1e-3 },
    { key: "isentropic_exponent", kind: "number", start: 1.4, when: is("fluid", "gas") },
    { key: "discharge_coefficient", kind: "number" },
  ],
  figures: [["mass_flow", "mass_flow"], ["volume_flow", "volumetric_flow"], ["pressure_difference", "pressure_difference"], ["bore", "diameter"], ["beta", "number", 4], ["discharge_coefficient", "number", 4], ["expansibility", "number", 4],
    ["reynolds", "number", 0], ["lasting_loss", "pressure_difference"], ["pipe_velocity", "velocity", 2]],
  charts: [{ key: "flow_curve", x: "drop", xKind: "pressure_difference", y: ["flow_curve"], yKind: "mass_flow", from: 0 }],
};

export const STEAM_EJECTOR: ModelDef = {
  tool: "steam_ejector",
  fields: [{ key: "suction_pressure", kind: "pressure", start: 1300 }, { key: "discharge_pressure", kind: "pressure", start: 4000 }, { key: "suction_flow", kind: "mass_flow", start: 0.01 }],
  figures: [["motive_flow", "mass_flow", 4], ["motive_pressure", "pressure"], ["entrainment_ratio", "number", 3], ["compression_ratio", "number", 2], ["nozzle_throat", "diameter"], ["mixing_throat", "diameter"], ["mach", "number", 2]],
};
