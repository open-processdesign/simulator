/**
 * Unit sets for display and input. Documents and the engine always use SI (DECISIONS.md D007);
 * conversion happens only here, at the UI edge.
 */
import { MODEL_KINDS } from "@/flowsheet/models";

export type UnitSet = "SI" | "METRIC" | "ENGLISH";
export const UNIT_SETS: UnitSet[] = ["SI", "METRIC", "ENGLISH"];

export type Kind =
  | "temperature" | "temperature_difference" | "pressure" | "pressure_difference"
  | "molar_flow" | "power" | "ua" | "fraction" | "number" | "volume" | "time" | "molar_energy"
  | "length" | "diameter" | "area" | "orifice_area" | "htc" | "fouling" | "velocity" | "conductivity" | "valve_flow_coefficient"
  | "mass" | "mass_flow" | "volumetric_flow" | "molar_mass" | "density" | "molar_heat_capacity" | "specific_heat" | "viscosity" | "amount" | "energy" | "percent"
  | "money" | "energy_price" | "emission" | "molar_volume" | "permeance" | "loading" | "rate_constant"
  | "particle_size" | "growth_rate" | "cake_resistance" | "medium_resistance" | "mass_flux" | "nuclei_rate" | "molar_density" | "surface_tension" | "heat_flux" | "specific_energy";

type Conversion = { unit: string; toDisplay: (si: number) => number; fromDisplay: (v: number) => number; digits: number };

const id = (unit: string, digits: number): Conversion => ({ unit, toDisplay: (v) => v, fromDisplay: (v) => v, digits });
const scale = (unit: string, factor: number, digits: number): Conversion => ({
  unit, toDisplay: (v) => v * factor, fromDisplay: (v) => v / factor, digits });

const PSI = 6894.757293168; // Pa per psi
const LBMOL = 453.59237; // mol per lbmol
const LB = 0.45359237; // kg per lb
const FT3 = 35.31466672; // ft³ per m³
const BTU_H = 3.412141633; // Btu/h per W (IT Btu)

const TABLE: Record<Kind, Record<UnitSet, Conversion>> = {
  temperature: {
    SI: id("K", 2),
    METRIC: { unit: "°C", toDisplay: (k) => k - 273.15, fromDisplay: (c) => c + 273.15, digits: 2 },
    ENGLISH: { unit: "°F", toDisplay: (k) => k * 1.8 - 459.67, fromDisplay: (f) => (f + 459.67) / 1.8, digits: 2 },
  },
  temperature_difference: { SI: id("K", 2), METRIC: id("°C", 2), ENGLISH: scale("°F", 1.8, 2) },
  pressure: { SI: id("Pa", 0), METRIC: scale("bar", 1e-5, 4), ENGLISH: scale("psia", 1 / PSI, 3) },
  pressure_difference: { SI: id("Pa", 0), METRIC: scale("bar", 1e-5, 4), ENGLISH: scale("psi", 1 / PSI, 3) },
  molar_flow: { SI: id("mol/s", 4), METRIC: scale("kmol/h", 3.6, 3), ENGLISH: scale("lbmol/h", 3600 / LBMOL, 3) },
  power: { SI: id("W", 0), METRIC: scale("kW", 1e-3, 2), ENGLISH: scale("Btu/h", BTU_H, 0) },
  ua: { SI: id("W/K", 1), METRIC: scale("kW/K", 1e-3, 3), ENGLISH: scale("Btu/(h·°F)", BTU_H / 1.8, 1) },
  volume: { SI: id("m³", 4), METRIC: id("m³", 4), ENGLISH: scale("ft³", 35.31466672, 3) },
  time: { SI: id("s", 2), METRIC: id("s", 2), ENGLISH: id("s", 2) },
  molar_energy: { SI: id("J/mol", 0), METRIC: scale("kJ/mol", 1e-3, 3), ENGLISH: scale("Btu/lbmol", 0.429922614, 1) },
  fraction: { SI: id("–", 4), METRIC: id("–", 4), ENGLISH: id("–", 4) },
  length: { SI: id("m", 3), METRIC: id("m", 3), ENGLISH: scale("ft", 3.280839895, 3) },
  diameter: { SI: id("m", 4), METRIC: scale("mm", 1e3, 2), ENGLISH: scale("in", 39.37007874, 3) },
  area: { SI: id("m²", 2), METRIC: id("m²", 2), ENGLISH: scale("ft²", 10.76391042, 1) },
  orifice_area: { SI: id("m²", 6), METRIC: scale("mm²", 1e6, 0), ENGLISH: scale("in²", 1550.0031, 3) },
  htc: { SI: id("W/(m²·K)", 1), METRIC: id("W/(m²·K)", 1), ENGLISH: scale("Btu/(h·ft²·°F)", 0.1761101838, 2) },
  fouling: { SI: id("m²·K/W", 6), METRIC: id("m²·K/W", 6), ENGLISH: scale("h·ft²·°F/Btu", 5.678263341, 5) },
  velocity: { SI: id("m/s", 3), METRIC: id("m/s", 3), ENGLISH: scale("ft/s", 3.280839895, 3) },
  conductivity: { SI: id("W/(m·K)", 2), METRIC: id("W/(m·K)", 2), ENGLISH: scale("Btu/(h·ft·°F)", 0.5777893165, 2) },
  mass: { SI: id("kg", 3), METRIC: id("kg", 3), ENGLISH: scale("lb", 1 / LB, 3) },
  mass_flow: { SI: id("kg/s", 4), METRIC: scale("kg/h", 3600, 2), ENGLISH: scale("lb/h", 3600 / LB, 2) },
  volumetric_flow: { SI: id("m³/s", 6), METRIC: scale("m³/h", 3600, 4), ENGLISH: scale("ft³/h", 3600 * FT3, 3) },
  molar_volume: { SI: id("m³/mol", 7), METRIC: scale("cm³/mol", 1e6, 1), ENGLISH: scale("ft³/lbmol", FT3 * LBMOL, 3) },
  molar_density: { SI: id("mol/m³", 1), METRIC: scale("kmol/m³", 1e-3, 4), ENGLISH: scale("lbmol/ft³", 1 / (LBMOL * FT3), 4) },
  surface_tension: { SI: id("N/m", 5), METRIC: scale("mN/m", 1e3, 2), ENGLISH: scale("dyn/cm", 1e3, 2) },
  molar_mass: { SI: id("kg/mol", 5), METRIC: scale("g/mol", 1e3, 3), ENGLISH: scale("lb/lbmol", 1e3, 3) },
  density: { SI: id("kg/m³", 3), METRIC: id("kg/m³", 3), ENGLISH: scale("lb/ft³", 1 / (LB * FT3), 4) },
  molar_heat_capacity: { SI: id("J/(mol·K)", 2), METRIC: id("J/(mol·K)", 2), ENGLISH: scale("Btu/(lbmol·°F)", 0.429922614 / 1.8, 3) },
  specific_heat: { SI: id("J/(kg·K)", 1), METRIC: scale("kJ/(kg·K)", 1e-3, 4), ENGLISH: scale("Btu/(lb·°F)", 1 / 4186.8, 4) },
  viscosity: { SI: id("Pa·s", 8), METRIC: scale("mPa·s", 1e3, 5), ENGLISH: scale("cP", 1e3, 5) },
  amount: { SI: id("mol", 2), METRIC: id("mol", 2), ENGLISH: scale("lbmol", 1 / LBMOL, 4) },
  energy: { SI: id("J", 0), METRIC: scale("kJ", 1e-3, 1), ENGLISH: scale("Btu", BTU_H / 3600, 1) },
  percent: { SI: id("%", 2), METRIC: id("%", 2), ENGLISH: id("%", 2) },
  money: { SI: id("USD", 0), METRIC: id("USD", 0), ENGLISH: id("USD", 0) },
  energy_price: { SI: scale("USD/GJ", 1e9, 2), METRIC: scale("USD/GJ", 1e9, 2), ENGLISH: scale("USD/MMBtu", 1055055852.62, 2) },
  emission: { SI: scale("t", 1e-3, 0), METRIC: scale("t", 1e-3, 0), ENGLISH: scale("t", 1e-3, 0) },
  number: { SI: id("–", 2), METRIC: id("–", 2), ENGLISH: id("–", 2) },
  // 1 GPU = 1e-6 cm³(STP)/(cm²·s·cmHg)
  permeance: { SI: scale("nmol/(m²·s·Pa)", 1e9, 4), METRIC: scale("GPU", 1 / 3.34643e-10, 2), ENGLISH: scale("GPU", 1 / 3.34643e-10, 2) },
  loading: { SI: id("mol/kg", 3), METRIC: id("mol/kg", 3), ENGLISH: scale("lbmol/lb", 1e-3, 5) },
  particle_size: { SI: scale("µm", 1e6, 1), METRIC: scale("µm", 1e6, 1), ENGLISH: scale("µm", 1e6, 1) },
  growth_rate: { SI: scale("µm/s", 1e6, 4), METRIC: scale("µm/s", 1e6, 4), ENGLISH: scale("µm/s", 1e6, 4) },
  cake_resistance: { SI: scale("10⁹ m/kg", 1e-9, 1), METRIC: scale("10⁹ m/kg", 1e-9, 1), ENGLISH: scale("10⁹ ft/lb", 3.280839895e-9 * LB, 1) },
  medium_resistance: { SI: scale("10⁹/m", 1e-9, 2), METRIC: scale("10⁹/m", 1e-9, 2), ENGLISH: scale("10⁹/ft", 1e-9 / 3.280839895, 2) },
  mass_flux: { SI: id("kg/(m²·s)", 6), METRIC: scale("kg/(m²·h)", 3600, 2), ENGLISH: scale("lb/(h·ft²)", 3600 / LB / 10.76391042, 3) },
  nuclei_rate: { SI: scale("10⁶/s", 1e-6, 2), METRIC: scale("10⁶/s", 1e-6, 2), ENGLISH: scale("10⁶/s", 1e-6, 2) },
  heat_flux: { SI: id("W/m²", 0), METRIC: scale("kW/m²", 1e-3, 2), ENGLISH: scale("Btu/(h·ft²)", BTU_H / 10.76391042, 0) },
  specific_energy: { SI: id("J/kg", 0), METRIC: scale("kJ/kg", 1e-3, 1), ENGLISH: scale("Btu/lb", 1 / 2326, 1) },
  rate_constant: { SI: id("1/s", 5), METRIC: id("1/s", 5), ENGLISH: id("1/s", 5) },
  valve_flow_coefficient: { SI: scale("m³/h", 3600, 3), METRIC: scale("m³/h", 3600, 3), ENGLISH: scale("m³/h", 3600, 3) },
};

export const KIND_NAMES = Object.keys(TABLE) as Kind[];

const KIND_BY_NAME: Record<string, Kind> = {
  temperature: "temperature",
  hot_outlet_temperature: "temperature",
  cold_outlet_temperature: "temperature",
  isentropic_temperature: "temperature",
  approach_hot_end: "temperature_difference",
  approach_cold_end: "temperature_difference",
  approach_inlet_end: "temperature_difference",
  approach_outlet_end: "temperature_difference",
  lmtd: "temperature_difference",
  minimum_approach: "temperature_difference",
  mean_temperature_difference: "temperature_difference",
  zones: "number",
  area: "area",
  u_overall: "htc",
  h_tube: "htc",
  h_shell: "htc",
  h_hot: "htc",
  h_cold: "htc",
  velocity_hot: "velocity",
  velocity_cold: "velocity",
  reynolds_hot: "number",
  reynolds_cold: "number",
  pressure_drop_hot: "pressure_difference",
  pressure_drop_cold: "pressure_difference",
  velocity_tube: "velocity",
  velocity_shell: "velocity",
  reynolds_tube: "number",
  reynolds_shell: "number",
  pressure_drop_tube: "pressure_difference",
  pressure_drop_shell: "pressure_difference",
  f_correction: "number",
  overdesign: "fraction",
  baffles: "number",
  tube_outer_diameter: "diameter",
  tube_inner_diameter: "diameter",
  pitch: "diameter",
  tube_length: "length",
  pipe_length: "length",
  pipe_diameter: "diameter",
  pipe_roughness: "diameter",
  pipe_elevation: "length",
  static_pressure_drop: "pressure_difference",
  fittings_pressure_drop: "pressure_difference",
  fittings_k: "number",
  intercool_temperature: "temperature",
  intercooling_duty: "power",
  darcy_factor: "fraction",
  reynolds: "number",
  velocity: "velocity",
  vessel_k_factor: "velocity",
  shaft_design_factor: "number",
  driver_efficiency: "fraction",
  rated_shaft_power: "power",
  rated_driver_input_power: "power",
  valve_diameter: "diameter",
  valve_fl: "fraction",
  valve_fd: "fraction",
  valve_xt: "fraction",
  valve_kv: "valve_flow_coefficient",
  vessel_retention_time: "time",
  vessel_height_ratio: "number",
  vessel_liquid_level: "fraction",
  vessel_diameter: "diameter",
  vessel_height: "length",
  vessel_liquid_volume: "volume",
  vessel_gas_velocity_limit: "velocity",
  column_vapor_velocity: "velocity",
  column_tray_spacing: "length",
  column_tray_efficiency: "fraction",
  column_hetp: "length",
  column_diameter: "diameter",
  column_active_height: "length",
  column_internal_stages: "number",
  column_actual_trays: "number",
  shell_inner_diameter: "length",
  baffle_spacing: "length",
  tube_count: "number",
  wall_conductivity: "conductivity",
  fouling_tube: "fouling",
  fouling_shell: "fouling",
  crossflow_area: "area",
  crossflow_tube_fraction: "fraction",
  shell_leakage_area: "area",
  tube_leakage_area: "area",
  bundle_bypass_fraction: "fraction",
  seal_strips: "number",
  crossflow_rows: "number",
  total_rows: "number",
  pressure: "pressure",
  pressure_drop: "pressure_difference",
  pressure_increase: "pressure_difference",
  hot_pressure_drop: "pressure_difference",
  cold_pressure_drop: "pressure_difference",
  molar_flow: "molar_flow",
  duty: "power",
  power: "power",
  condenser_duty: "power",
  reboiler_duty: "power",
  reboiler_vapor_fraction: "fraction",
  reboiler_circulation_rate: "molar_flow",
  reboiler_liquid_return_rate: "molar_flow",
  target_distillate_min: "molar_flow",
  target_distillate_max: "molar_flow",
  ua: "ua",
  minimum_stages: "number",
  stages: "number",
  feed_stage: "number",
  minimum_reflux_ratio: "number",
  reflux_ratio: "number",
  relative_volatility: "number",
  number_of_stages: "number",
  reflux_rate: "molar_flow",
  boilup_rate: "molar_flow",
  distillate_rate: "molar_flow",
  top_temperature: "temperature",
  bottom_temperature: "temperature",
  iterations: "number",
  volume: "volume",
  catalyst_mass: "mass",
  space_time: "time",
  activation_energy: "molar_energy",
  rate_constant: "number",
  order: "number",
  mass_flow: "mass_flow",
  volumetric_flow: "volumetric_flow",
  molar_mass: "molar_mass",
  density: "density",
  specific_heat: "specific_heat",
  air_temperature: "temperature",
  air_outlet_temperature: "temperature",
  process_coefficient: "htc",
  air_coefficient: "htc",
  rows: "number",
  passes: "number",
  tubes: "number",
  face_velocity: "velocity",
  required_area: "area",
  available_area: "area",
  width: "length",
  air_flow: "mass_flow",
  air_pressure_drop: "pressure_difference",
  fan_power: "power",
  molar_enthalpy: "molar_energy",
  enthalpy_flow: "power",
  molar_entropy: "molar_heat_capacity",
  molar_heat_capacity: "molar_heat_capacity",
  viscosity: "viscosity",
  bundle_width: "length",
};

/** Kind of a spec, state field or result by its OPD name (unknown names are dimensionless). */
export function kindOf(name: string): Kind {
  if (name.startsWith("extent_")) return "molar_flow";
  if (name.startsWith("equilibrium_constant_")) return "number";
  return KIND_BY_NAME[name] ?? (MODEL_KINDS[name] as Kind | undefined) ?? "fraction";
}

export function conversion(kind: Kind, set: UnitSet): Conversion {
  return TABLE[kind][set];
}
