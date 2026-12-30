/**
 * Unit catalogue for the canvas. Ports and spec groups follow the reference engine's
 * conventions (DECISIONS.md D013); the engine remains the judge of what is complete.
 */
import { SPLIT_UNITS, splitBasis } from "./portSpec";
import { MODEL_SPEC_UNITS, MODEL_UNITS } from "./models";
import { STEEL_ROUGHNESS } from "./models/types";

export type Category = "io" | "mixing" | "separation" | "heat" | "pressure" | "reaction" | "solids";

/** Spec group: the user gives exactly one of `options` (or none if `optional`). */
export interface SpecGroup {
  key: string; // i18n key under flowsheet.groups
  options: string[]; // spec names
  optional?: boolean;
}

export interface UnitDef {
  type: string;
  category: Category;
  prefix: string; // id prefix, e.g. "F" → F-1
  inlets: string[];
  outlets: string[];
  groups: SpecGroup[];
  available: boolean; // supported by the demo engine
  /** Values a newly placed unit starts with, in SI units. A file without them keeps the default of the engine. */
  start?: Record<string, number>;
}

const PRESSURE_REQUIRED: SpecGroup = { key: "outlet_pressure", options: ["pressure", "pressure_drop"] };
const PRESSURE_OPTIONAL: SpecGroup = { ...PRESSURE_REQUIRED, optional: true };
const THERMAL: SpecGroup = { key: "thermal", options: ["temperature", "duty", "vapor_fraction"] };
const HEATER_THERMAL: SpecGroup = { ...THERMAL, options: [...THERMAL.options, "subcooling", "superheat", "temperature_change"] };
const TEMPERATURE: SpecGroup = { key: "thermal", options: ["temperature"] };
const PRESSURE_UP: SpecGroup = { key: "pressure_up", options: ["pressure", "pressure_increase"] };
const PUMP_UP: SpecGroup = { ...PRESSURE_UP, options: [...PRESSURE_UP.options, "pressure_ratio", "shaft_power"] };
const EFFICIENCY: SpecGroup = { key: "efficiency", options: ["efficiency"], optional: true };
const CONTACT_COLUMN_GROUPS: SpecGroup[] = [
  { key: "number_of_stages", options: ["number_of_stages"] }, TEMPERATURE,
  { key: "contact_pressure", options: ["pressure"], optional: true },
];

export const UNITS: UnitDef[] = [
  { type: "feed", category: "io", prefix: "FEED", inlets: [], outlets: ["out"], groups: [], available: true },
  { type: "product", category: "io", prefix: "PROD", inlets: ["in"], outlets: [], groups: [], available: true },
  { type: "mixer", category: "mixing", prefix: "M", inlets: ["in1", "in2", "in3"], outlets: ["out"],
    groups: [{ key: "mixer_pressure", options: ["pressure"], optional: true }], available: true },
  { type: "splitter", category: "mixing", prefix: "SP", inlets: ["in"], outlets: ["out1", "out2", "out3"], groups: [], available: true },
  { type: "flash", category: "separation", prefix: "F", inlets: ["in"], outlets: ["vapor", "liquid"], groups: [PRESSURE_REQUIRED, THERMAL], available: true },
  { type: "decanter", category: "separation", prefix: "D", inlets: ["in"], outlets: ["light_liquid", "heavy_liquid"],
    groups: [PRESSURE_OPTIONAL, { ...TEMPERATURE, optional: true }], available: true },
  { type: "three_phase_flash", category: "separation", prefix: "F3", inlets: ["in"],
    outlets: ["vapor", "light_liquid", "heavy_liquid"], groups: [PRESSURE_REQUIRED, THERMAL], available: true },
  { type: "component_splitter", category: "separation", prefix: "CS", inlets: ["in"], outlets: ["top", "bottom"],
    groups: [PRESSURE_OPTIONAL, { ...TEMPERATURE, optional: true }], available: true },
  { type: "filter", category: "separation", prefix: "FT", inlets: ["in"], outlets: ["filtrate", "cake"],
    groups: [{ key: "solids_recovery", options: ["solids_recovery"] }, { key: "cake_liquid_fraction", options: ["cake_liquid_fraction"] }], available: true },
  { type: "absorber", category: "separation", prefix: "ABS", inlets: ["liquid_in", "gas_in"],
    outlets: ["vapor", "liquid"], groups: CONTACT_COLUMN_GROUPS, available: true },
  { type: "stripper", category: "separation", prefix: "STR", inlets: ["liquid_in", "gas_in"],
    outlets: ["vapor", "liquid"], groups: CONTACT_COLUMN_GROUPS, available: true },
  { type: "liquid_liquid_extractor", category: "separation", prefix: "LLE", inlets: ["heavy_liquid_in", "light_liquid_in"],
    outlets: ["light_liquid", "heavy_liquid"], groups: CONTACT_COLUMN_GROUPS, available: true },
  { type: "heater", category: "heat", prefix: "H", inlets: ["in"], outlets: ["out"], groups: [HEATER_THERMAL, PRESSURE_OPTIONAL], available: true },
  { type: "air_cooler", category: "heat", prefix: "AC", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "thermal", options: ["temperature", "duty", "bundle_width"] }, PRESSURE_OPTIONAL], available: true },
  { type: "valve", category: "pressure", prefix: "V", inlets: ["in"], outlets: ["out"], groups: [PRESSURE_REQUIRED], available: true },
  { type: "heat_exchanger", category: "heat", prefix: "E", inlets: ["hot_in", "cold_in"], outlets: ["hot_out", "cold_out"],
    groups: [
      { key: "hx_spec", options: ["hot_outlet_temperature", "cold_outlet_temperature", "duty", "ua"], optional: true },
      { key: "hot_dp", options: ["hot_pressure_drop"], optional: true },
      { key: "cold_dp", options: ["cold_pressure_drop"], optional: true },
    ], available: true },
  { type: "pump", category: "pressure", prefix: "P", inlets: ["in"], outlets: ["out"], groups: [PUMP_UP, EFFICIENCY], available: true },
  { type: "compressor", category: "pressure", prefix: "C", inlets: ["in"], outlets: ["out"], groups: [PRESSURE_UP, EFFICIENCY], available: true },
  { type: "expander", category: "pressure", prefix: "X", inlets: ["in"], outlets: ["out"], groups: [PRESSURE_REQUIRED, EFFICIENCY], available: true },
  { type: "polytropic_compressor", category: "pressure", prefix: "CP", inlets: ["in"], outlets: ["out"],
    groups: [PRESSURE_UP, EFFICIENCY], available: true },
  { type: "multistage_compressor", category: "pressure", prefix: "CM", inlets: ["in"], outlets: ["out"],
    groups: [PRESSURE_UP, EFFICIENCY, { key: "number_of_stages", options: ["number_of_stages"] },
      { key: "intercool_temperature", options: ["intercool_temperature"] }], available: true },
  { type: "pipe", category: "pressure", prefix: "L", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "pipe_length", options: ["pipe_length"] }, { key: "pipe_diameter", options: ["pipe_diameter"] },
      { key: "pipe_roughness", options: ["pipe_roughness"], optional: true },
      { key: "pipe_elevation", options: ["pipe_elevation"], optional: true }], available: true,
    start: { pipe_roughness: STEEL_ROUGHNESS } }, // left empty, the pipe is smooth
  { type: "conversion_reactor", category: "reaction", prefix: "R", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "reactor_thermal", options: ["temperature", "duty"] }, PRESSURE_OPTIONAL], available: true },
  { type: "shortcut_column", category: "separation", prefix: "T", inlets: ["in"], outlets: ["distillate", "bottoms"],
    groups: [
      { key: "lk_recovery", options: ["lk_recovery"] },
      { key: "hk_recovery", options: ["hk_recovery"] },
      { key: "reflux", options: ["reflux_ratio_factor"] },
      { key: "column_pressure", options: ["pressure"], optional: true },
      { key: "column_dp", options: ["pressure_drop"], optional: true },
      { key: "condenser", options: ["condenser_temperature"], optional: true },
    ], available: true },
  { type: "cstr", category: "reaction", prefix: "R", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "volume", options: ["volume"] }, { key: "reactor_thermal", options: ["temperature", "duty"] }, PRESSURE_OPTIONAL], available: true },
  { type: "pfr", category: "reaction", prefix: "R", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "volume", options: ["volume"] }, { key: "reactor_thermal", options: ["temperature", "duty"] }, PRESSURE_OPTIONAL], available: true },
  { type: "equilibrium_reactor", category: "reaction", prefix: "R", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "reactor_thermal", options: ["temperature", "duty"] }, PRESSURE_OPTIONAL], available: true },
  { type: "yield_reactor", category: "reaction", prefix: "RY", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "reactor_thermal", options: ["temperature", "duty"] }, PRESSURE_OPTIONAL], available: true },
  { type: "gibbs_reactor", category: "reaction", prefix: "RG", inlets: ["in"], outlets: ["out"],
    groups: [{ key: "reactor_thermal", options: ["temperature"] }, PRESSURE_OPTIONAL], available: true },
  { type: "distillation_column", category: "separation", prefix: "T", inlets: ["in", "in2", "in3"],
    outlets: ["distillate", "bottoms", "liquid_side_draw", "vapor_side_draw"],
    groups: [
      { key: "number_of_stages", options: ["number_of_stages"] },
      { key: "feed_stage", options: ["feed_stage"] },
      { key: "reflux_ratio", options: ["reflux_ratio"] },
      { key: "distillate_rate", options: ["distillate_rate"] },
      { key: "column_pressure", options: ["pressure"], optional: true },
    ], available: true },
  ...MODEL_UNITS,
];

export const CATEGORIES: Category[] = ["io", "mixing", "separation", "heat", "pressure", "reaction", "solids"];

export function unitDef(type: string): UnitDef | undefined {
  return UNITS.find((u) => u.type === type);
}

/** SI unit and input step per spec / state field (DECISIONS.md D007). */
export const SPEC_UNITS: Record<string, string> = {
  temperature: "K",
  pressure: "Pa",
  pressure_drop: "Pa",
  duty: "W",
  vapor_fraction: "1",
  molar_flow: "mol/s",
  pressure_increase: "Pa",
  subcooling: "K",
  superheat: "K",
  temperature_change: "K",
  pressure_ratio: "1",
  shaft_power: "W",
  condenser_subcooling: "K",
  condenser_pressure_drop: "Pa",
  reflux_pump_pressure: "Pa",
  bottoms_pump_pressure: "Pa",
  heat_loss_area: "m2",
  heat_loss_coefficient: "W/m2/K",
  ambient_temperature: "K",
  efficiency: "1",
  shaft_design_factor: "1",
  driver_efficiency: "1",
  valve_diameter: "m",
  valve_fl: "1",
  valve_fd: "1",
  valve_xt: "1",
  hot_outlet_temperature: "K",
  cold_outlet_temperature: "K",
  hot_pressure_drop: "Pa",
  cold_pressure_drop: "Pa",
  lk_recovery: "1",
  hk_recovery: "1",
  reflux_ratio_factor: "1",
  condenser_temperature: "K",
  number_of_stages: "1",
  feed_stage: "1",
  reflux_ratio: "1",
  distillate_rate: "mol/s",
  target_distillate_min: "mol/s",
  target_distillate_max: "mol/s",
  vessel_k_factor: "m/s",
  vessel_retention_time: "s",
  column_vapor_velocity: "m/s",
  column_tray_spacing: "m",
  column_tray_efficiency: "1",
  column_hetp: "m",
  volume: "m3",
  catalyst_mass: "kg",
  intercool_temperature: "K",
  pipe_length: "m",
  pipe_diameter: "m",
  pipe_roughness: "m",
  pipe_elevation: "m",
  ua: "W/K",
  u_overall: "W/m2/K",
  area: "m2",
  air_temperature: "K",
  process_coefficient: "W/m2/K",
  face_velocity: "m/s",
  tube_length: "m",
  bundle_width: "m",
  fan_efficiency: "1",
  rows: "1",
  passes: "1",
  solids_recovery: "1",
  cake_liquid_fraction: "1",
};

export function specUnit(name: string): string {
  const basis = splitBasis(name);
  return SPEC_UNITS[name] ?? MODEL_SPEC_UNITS[name] ?? (basis ? SPLIT_UNITS[basis] : "");
}
