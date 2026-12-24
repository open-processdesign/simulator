import type { SpecGroup } from "../catalog";
import { STEEL_ROUGHNESS, type Setting, type UnitModelDef } from "./types";

const numbers = (...names: string[]): Setting[] => names.map((spec) => ({ spec }));
const ONE = { inlets: ["in"], outlets: ["out"] };
const LINES = ["out1", "out2", "out3"];
const LINE: [string, string, string][] = [["end_pressure", "Pa", "pressure"], ["line_length", "m", "length"], ["line_diameter", "m", "diameter"], ["line_loss", "1", "number"], ["line_rise", "m", "length"]];
const outlet = (...options: string[]): SpecGroup => ({ key: "machine_target", options });

// Illustrative curves, not those of a real machine: the pump of the pump tool and, for the compressor, Equinor's eCalc example (LGPL-3.0).
const PUMP = [[36, 50, 45, 1.5], [72, 45, 68, 2.2], [108, 37, 76, 3.2], [144, 26, 70, 4.6], [180, 12, 55, 6.5]].map(([q, h, e, n]) => [q / 3600, h, e / 100, n]);
const COMPRESSOR = [[7500, 3000, 8500, 0.72], [7500, 3500, 8000, 0.75], [7500, 4000, 7500, 0.74], [7500, 4500, 6500, 0.7], [10500, 4100, 16500, 0.72], [10500, 4600, 16000, 0.73], [10500, 5000, 15500, 0.74],
  [10500, 5500, 14500, 0.74], [10500, 6000, 13500, 0.72], [10500, 6500, 12000, 0.7]].map(([n, q, h, e]) => [n, q / 3600, h * 9.80665, e]);

/** Machines and valves with their curves, and a header with its lines (T460 to T462, T467, T468). */
export const PRESSURE_MODELS: UnitModelDef[] = [
  {
    type: "rated_pump", category: "pressure", prefix: "RP", ...ONE, family: "rotating",
    groups: [{ ...outlet("speed_ratio", "pressure"), optional: true }],
    specs: { speed_ratio: ["1", "number"], pumps_parallel: ["1", "number"], pumps_series: ["1", "number"] },
    settings: [{ table: "curve", columns: [{ key: "flow", kind: "volumetric_flow" }, { key: "head", kind: "length" }, { key: "efficiency", kind: "fraction", optional: true }, { key: "npsh", kind: "length", optional: true }], example: PUMP },
      ...numbers("pumps_parallel", "pumps_series", "efficiency")],
    results: { pump_head: "length", flow_per_pump: "volumetric_flow", best_flow_share: "fraction", npsh_available: "length", npsh_required: "length" },
    drawings: { centrifugal: "pump.centrifugal" }, pictures: { centrifugal: "pump_centrifugal" }, sources: ["towler"],
  },
  {
    type: "rated_compressor", category: "pressure", prefix: "RC", ...ONE, family: "rotating",
    groups: [outlet("speed", "pressure")],
    specs: { speed: ["1", "number"], map_temperature: ["K", "temperature"], map_molar_mass: ["kg/mol", "molar_mass"], map_compressibility: ["1", "number"] },
    settings: [{ table: "map", columns: [{ key: "speed", kind: "number" }, { key: "flow", kind: "volumetric_flow" }, { key: "polytropic_head", kind: "specific_energy" }, { key: "efficiency", kind: "fraction" }], example: COMPRESSOR },
      ...numbers("map_temperature", "map_molar_mass", "map_compressibility")],
    results: { polytropic_head: "specific_energy", inlet_flow: "volumetric_flow", surge_flow: "volumetric_flow", choke_flow: "volumetric_flow", surge_margin: "fraction", recycle_flow: "volumetric_flow" },
    drawings: { centrifugal: "compressor.centrifugal" }, pictures: { centrifugal: "compressor_centrifugal" }, sources: ["towler"],
  },
  {
    type: "rated_valve", category: "pressure", prefix: "CV", ...ONE, family: "mixing",
    groups: [outlet("opening", "pressure", "pressure_drop")],
    specs: { opening: ["1", "fraction"], valve_kv_full: ["m3/s", "valve_flow_coefficient"], valve_size: ["m", "diameter"], rangeability: ["1", "number"], cavitation_limit: ["1", "number"] },
    settings: [...numbers("valve_kv_full", "valve_size", "valve_diameter"), { option: "characteristic", values: ["equal_percentage", "linear"] }, ...numbers("rangeability", "valve_fl", "valve_fd", "valve_xt", "cavitation_limit")],
    results: { choked_drop: "pressure_difference", cavitation_index: "number" },
    drawings: { control: "valve.control" }, pictures: { control: "valve_control" }, sources: ["towler"],
  },
  {
    type: "line_manifold", category: "pressure", prefix: "HD", inlets: ["in1", "in2", "in3"], outlets: LINES, family: "mixing",
    groups: [],
    specs: { ...Object.fromEntries(LINES.flatMap((p) => LINE.map(([name, unit, kind]): [string, [string, string]] => [`${name}_${p}`, [unit, kind]]))), line_roughness: ["m", "roughness"] },
    settings: [...LINES.flatMap((p) => LINE.map(([name]) => ({ spec: `${name}_${p}` }))), { spec: "line_roughness" }],
    results: { header_pressure: "pressure", throttled_pressure: "pressure_difference", ...Object.fromEntries(LINES.flatMap((p) => [[`line_velocity_${p}`, "velocity"], [`split_${p}`, "fraction"]])) },
    drawings: { header: "header" }, pictures: { header: "manifold" }, sources: ["towler"], start: { line_roughness: STEEL_ROUGHNESS },
  },
];
