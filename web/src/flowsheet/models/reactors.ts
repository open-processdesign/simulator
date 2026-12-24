import type { SpecGroup } from "../catalog";
import type { Setting, UnitModelDef } from "./types";

const numbers = (...names: string[]): Setting[] => names.map((spec) => ({ spec }));
const given = (...names: string[]): SpecGroup[] => names.map((name) => ({ key: name, options: [name] }));
const DECAY = { time_on_stream: ["s", "time"], decay_rate: ["1/s", "rate_constant"], decay_order: ["1", "number"] } as Record<string, [string, string]>;
const GAS_LIQUID = { inlets: ["liquid_in", "gas_in"], outlets: ["vapor", "liquid"] };
const COMMON = { conversion: "fraction", bed_pressure_drop: "pressure_difference", catalyst_activity: "fraction", superficial_velocity: "velocity" };

/** Catalytic beds and the gas–liquid reactor (T407 to T411, T417). */
export const REACTOR_MODELS: UnitModelDef[] = [
  {
    type: "packed_bed_reactor", category: "reaction", prefix: "PB", inlets: ["in"], outlets: ["out"], family: "reactor", kinetics: true,
    groups: [{ key: "bed_thermal", options: ["temperature", "coolant_temperature"], optional: true }],
    specs: { coolant_temperature: ["K", "temperature"], bed_length: ["m", "length"], bed_diameter: ["m", "length"], tubes: ["1", "number"], particle_diameter: ["m", "diameter"], voidage: ["1", "fraction"],
      catalyst_density: ["kg/m3", "density"], wall_coefficient: ["W/m2/K", "htc"], gas_diffusivity: ["m2/s", "diffusivity"], effective_diffusivity: ["m2/s", "diffusivity"], ...DECAY },
    settings: [...numbers("bed_length", "bed_diameter", "tubes", "particle_diameter", "voidage", "catalyst_density", "wall_coefficient"), { option: "transfer", values: ["none", "film_and_pores"] },
      { spec: "gas_diffusivity", when: ["transfer", "film_and_pores"] }, { spec: "effective_diffusivity", when: ["transfer", "film_and_pores"] }, ...numbers("time_on_stream", "decay_rate", "decay_order")],
    results: { ...COMMON, hot_spot_temperature: "temperature", hot_spot_position: "length", bed_volume: "volume", effectiveness_inlet: "fraction", effectiveness_outlet: "fraction" },
    drawings: { multitubular: "conversion_reactor.multitubular", fixed_bed: "conversion_reactor.fixed_bed" }, pictures: { multitubular: "reactor_multitubular", fixed_bed: "reactor_fixed_bed" }, sources: ["fogler"],
  },
  {
    type: "fluidised_bed_reactor", category: "reaction", prefix: "FB", inlets: ["in"], outlets: ["out"], family: "reactor", kinetics: true,
    groups: given("temperature"),
    specs: { bed_height: ["m", "length"], particle_density: ["kg/m3", "density"], bubble_diameter: ["m", "length"], minimum_voidage: ["1", "fraction"] },
    settings: numbers("bed_height", "bed_diameter", "particle_diameter", "particle_density", "bubble_diameter", "minimum_voidage", "gas_diffusivity", "time_on_stream", "decay_rate", "decay_order"),
    results: { minimum_fluidisation_velocity: "velocity", terminal_velocity: "velocity", bubble_velocity: "velocity", bubble_fraction: "fraction", exchange_coefficient: "rate_constant" },
    drawings: { bubbling: "conversion_reactor.fluidised_bed" }, pictures: { bubbling: "reactor_fluidised" }, sources: ["fogler"],
  },
  {
    type: "trickle_bed_reactor", category: "reaction", prefix: "TB", ...GAS_LIQUID, family: "reactor", kinetics: true,
    groups: given("temperature"),
    specs: { gas_liquid_transfer: ["1/s", "rate_constant"], liquid_solid_transfer: ["1/s", "rate_constant"], effectiveness: ["1", "fraction"], wetting: ["1", "fraction"] },
    settings: numbers("pressure_drop", "bed_length", "bed_diameter", "catalyst_density", "gas_liquid_transfer", "liquid_solid_transfer", "effectiveness", "wetting", "time_on_stream", "decay_rate", "decay_order"),
    results: { henry_volume_constant: "henry_volume", resistance_gas_liquid: "fraction", resistance_liquid_solid: "fraction", resistance_reaction: "fraction", liquid_velocity: "velocity", gas_velocity: "velocity" },
    drawings: { trickle: "trickle" }, pictures: { trickle: "column_packed" }, sources: ["fogler"],
  },
  {
    type: "gas_liquid_reactor", category: "reaction", prefix: "GL", ...GAS_LIQUID, family: "reactor", kinetics: true,
    groups: given("temperature"),
    specs: { liquid_volume: ["m3", "volume"], interfacial_area: ["1/m", "specific_area"], gas_reactant_diffusivity: ["m2/s", "diffusivity"], liquid_reactant_diffusivity: ["m2/s", "diffusivity"] },
    settings: [{ component: "gas_reactant" }, { component: "liquid_reactant" }, ...numbers("pressure_drop", "liquid_volume", "gas_liquid_transfer", "interfacial_area", "gas_reactant_diffusivity", "liquid_reactant_diffusivity")],
    results: { conversion_gas_reactant: "fraction", conversion_liquid_reactant: "fraction", hatta_number: "number", enhancement_factor: "number", enhancement_limit: "number", resistance_film: "fraction",
      reaction_rate_volume: "reaction_rate", liquid_reactant_concentration: "molar_density" },
    drawings: { sparged: "sparged" }, pictures: { sparged: "bubble_column" }, sources: ["fogler"],
  },
];
