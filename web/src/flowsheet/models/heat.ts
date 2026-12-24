import type { SpecGroup } from "../catalog";
import type { UnitModelDef } from "./types";

const PRESSURE: SpecGroup = { key: "outlet_pressure", options: ["pressure", "pressure_drop"], optional: true };
const STREAMS = ["hot_1", "hot_2", "hot_3", "cold_1", "cold_2", "cold_3"];

export const HEAT_MODELS: UnitModelDef[] = [
  {
    type: "fired_heater", category: "heat", prefix: "FH", inlets: ["in"], outlets: ["out"], family: "heat",
    groups: [{ key: "thermal", options: ["temperature", "duty"] }, PRESSURE],
    specs: { excess_air: ["1", "fraction"], stack_temperature: ["K", "temperature"], combustion_air_temperature: ["K", "temperature"], heat_loss: ["1", "fraction"] },
    settings: [{ option: "fuel", values: ["methane", "ethane", "propane", "hydrogen"] }, { spec: "excess_air" }, { spec: "stack_temperature" }, { spec: "combustion_air_temperature" }, { spec: "heat_loss" }],
    results: { fuel_energy: "power", fuel_flow: "mass_flow", combustion_air_flow: "mass_flow", flue_flow: "mass_flow", co2_flow: "mass_flow", flame_temperature: "temperature", dew_temperature: "temperature",
      stack_loss: "power", casing_loss: "power", flue_oxygen: "fraction" },
    drawings: { fired: "heater.fired" }, pictures: { fired: "fired_heater" }, sources: ["felder", "towler"],
  },
  {
    type: "multistream_exchanger", category: "heat", prefix: "MX", inlets: STREAMS, outlets: STREAMS.map((s) => `${s}_out`), family: "heat",
    groups: [{ key: "exchanger_target", options: ["target_ua", "target_approach"], optional: true }],
    specs: { ...Object.fromEntries(STREAMS.flatMap((s): [string, [string, string]][] => [[`outlet_temperature_${s}`, ["K", "temperature"]], [`pressure_drop_${s}`, ["Pa", "pressure_difference"]]])),
      target_ua: ["W/K", "ua"], target_approach: ["K", "temperature_difference"] },
    settings: ["outlet_temperature", "pressure_drop"].flatMap((name) => STREAMS.map((s) => ({ spec: `${name}_${s}` }))),
    results: { exchanged_heat: "power", pinch_temperature_hot: "temperature", pinch_temperature_cold: "temperature", approach_warm_end: "temperature_difference" },
    drawings: { cold_box: "cold_box" }, pictures: { cold_box: "plate_exchanger" }, sources: ["towler"],
  },
  {
    type: "multi_effect_evaporator", category: "heat", prefix: "EV", inlets: ["in"], outlets: ["vapor", "condensate", "concentrate"], family: "heat",
    groups: [{ key: "evaporator_target", options: ["product_fraction", "effect_area"] }],
    specs: { product_fraction: ["1", "fraction"], effect_area: ["m2", "area"], effects: ["1", "number"], steam_pressure: ["Pa", "pressure"], last_pressure: ["Pa", "pressure"],
      first_coefficient: ["W/m2/K", "htc"], last_coefficient: ["W/m2/K", "htc"], boiling_point_rise: ["K", "temperature_difference"] },
    settings: [{ component: "solvent" }, { option: "arrangement", values: ["forward", "backward"] }, { spec: "effects" }, { spec: "steam_pressure" }, { spec: "last_pressure" }, { spec: "first_coefficient" },
      { spec: "last_coefficient" }, { spec: "boiling_point_rise" }],
    results: { steam_duty: "power", steam_mass_flow: "mass_flow", steam_economy: "number", total_area: "area", evaporated_mass_flow: "mass_flow", first_effect_pressure: "pressure", last_effect_temperature: "temperature" },
    drawings: { effects: "effects" }, pictures: { effects: "kettle" }, sources: ["towler"],
  },
];
