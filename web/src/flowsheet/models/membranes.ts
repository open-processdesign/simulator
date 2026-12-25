import type { SpecGroup } from "../catalog";
import type { Setting, UnitModelDef } from "./types";

const numbers = (...names: string[]): Setting[] => names.map((spec) => ({ spec }));
const choice = (key: string, ...options: string[]): SpecGroup => ({ key, options });
const TEMPERATURE: [string, string] = ["regeneration", "temperature"];

/** Membranes, adsorption beds (T450 to T455) and the freeze-out drum (T1301). */
export const MEMBRANE_MODELS: UnitModelDef[] = [
  {
    type: "gas_membrane", category: "separation", prefix: "GM", inlets: ["in"], outlets: ["retentate", "permeate"], family: "vessel",
    groups: [choice("membrane_target", "membrane_area", "stage_cut"), choice("permeate_pressure", "permeate_pressure")],
    specs: { membrane_area: ["m2", "area"], stage_cut: ["1", "fraction"], permeate_pressure: ["Pa", "pressure"], fibre_inner_diameter: ["m", "particle_size"], fibre_outer_diameter: ["m", "particle_size"], fibre_length: ["m", "length"] },
    settings: [{ option: "flow_pattern", values: ["counter", "cross", "parallel", "mixed"] }, { perComponent: "membrane_components", columns: [{ key: "permeances", kind: "permeance" }] },
      ...numbers("pressure_drop", "fibre_inner_diameter", "fibre_outer_diameter", "fibre_length")],
    results: { pressure_ratio: "number", fibres: "number", bore_drop: "pressure_difference" },
    drawings: { module: "membrane_module" }, pictures: { module: "membrane_skid" }, sources: ["geankoplis"],
  },
  {
    type: "reverse_osmosis", category: "separation", prefix: "RO", inlets: ["in"], outlets: ["concentrate", "permeate"], family: "vessel",
    groups: [choice("membrane_target", "membrane_area", "recovery"), choice("water_permeability", "water_permeability")],
    specs: { recovery: ["1", "fraction"], water_permeability: ["m/s/Pa", "water_permeability"], film_velocity: ["m/s", "membrane_flux"], osmotic_coefficient: ["1", "number"], feed_pressure: ["Pa", "pressure"], recovery_efficiency: ["1", "fraction"], concentrate_pressure: ["Pa", "pressure"] },
    settings: [{ component: "solvent" }, { perComponent: "osmosis_components", columns: [{ key: "solute_permeability", kind: "membrane_flux" }, { key: "ions", kind: "number" }] },
      ...numbers("film_velocity", "osmotic_coefficient", "permeate_pressure", "pressure_drop", "feed_pressure", "efficiency", "recovery_efficiency", "concentrate_pressure")],
    results: { water_flux: "membrane_flux", first_flux: "membrane_flux", last_flux: "membrane_flux", osmotic_pressure: "pressure_difference", concentrate_osmotic_pressure: "pressure_difference", salt_rejection: "fraction", polarisation: "number",
      least_energy: "volume_energy", specific_energy: "volume_energy", pump_power: "power", recovered_power: "power" },
    drawings: { module: "membrane_module_liquid" }, pictures: { module: "membrane_skid" }, sources: ["geankoplis"],
  },
  {
    type: "adsorption_beds", category: "separation", prefix: "AB", inlets: ["in", "regeneration_in"], outlets: ["treated", "regeneration_out"], family: "vessel",
    groups: [choice("adsorption_end", "adsorption_time", "outlet_limit"), choice("adsorbent_mass", "adsorbent_mass")],
    specs: { adsorbent_mass: ["kg", "mass"], adsorption_time: ["s", "time"], outlet_limit: ["1", "fraction"], beds: ["1", "number"], regenerating_beds: ["1", "number"], bed_voidage: ["1", "fraction"], isotherm_temperature: ["K", "temperature"],
      regeneration_temperature: ["K", "temperature"], regeneration_pressure: ["Pa", "pressure"], heating_share: ["1", "fraction"], adsorbent_heat_capacity: ["J/kg/K", "specific_heat"], vessel_heat_capacity: ["J/K", "heat_capacity"] },
    settings: [{ component: "key_component" }, { option: "regeneration", values: ["temperature", "pressure"] }, { option: "mixture_rule", values: ["extended", "ideal"] },
      { perComponent: "adsorption_components", columns: [{ key: "adsorption_capacity", kind: "loading" }, { key: "adsorption_affinity", kind: "affinity" }, { key: "adsorption_heat", kind: "molar_energy" }, { key: "uptake_rate", kind: "rate_constant" }] },
      ...numbers("isotherm_temperature", "beds", "regenerating_beds", "bulk_density", "bed_voidage", "bed_diameter"), { spec: "regeneration_temperature", when: TEMPERATURE }, ...numbers("regeneration_pressure"), { spec: "heating_share", when: TEMPERATURE },
      ...numbers("adsorbent_heat_capacity"), { spec: "vessel_heat_capacity", when: TEMPERATURE }, { spec: "heat_loss", when: TEMPERATURE }, ...numbers("pressure_drop")],
    results: { regeneration_heat: "power", bed_heat: "energy", least_regeneration_flow: "molar_flow", heat_use: "fraction", bed_swing: "temperature_difference", working_capacity: "loading", residual_loading: "loading", saturation_loading: "loading",
      bed_use: "fraction", key_removal: "fraction", product_yield: "fraction", total_adsorbent: "mass" },
    drawings: { beds: "adsorption_beds" }, pictures: { beds: "adsorber_beds" }, sources: ["ruthven"],
  },
  {
    type: "freeze_out_drum", category: "separation", prefix: "FO", inlets: ["in"], outlets: ["vapor", "liquid", "frozen"], family: "vessel",
    groups: [{ key: "thermal", options: ["temperature", "duty"] }, { key: "outlet_pressure", options: ["pressure", "pressure_drop"], optional: true }], specs: {},
    settings: [{ option: "solids", values: ["all", "co2"] }],
    results: { frozen_flow: "molar_flow", frozen_mass_flow: "mass_flow", frozen_share: "fraction", freezing_point: "temperature" },
    drawings: { drum: "freeze_out" }, pictures: { drum: "drum_upright" }, sources: ["seider"],
  },
];
