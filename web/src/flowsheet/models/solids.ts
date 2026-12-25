import type { SpecGroup } from "../catalog";
import type { Setting, UnitModelDef } from "./types";

const numbers = (...names: string[]): Setting[] => names.map((spec) => ({ spec }));
const given = (...names: string[]): SpecGroup[] => names.map((name) => ({ key: name, options: [name] }));
const DUST = { inlets: ["in"], outlets: ["gas", "dust"] }, SLURRY = { inlets: ["in"], outlets: ["overflow", "underflow"] }, ONE = { inlets: ["in"], outlets: ["out"] };
const COLLECTED = { collection_efficiency: "fraction", caught_flow: "mass_flow" };
const GROUND = { specific_work: "specific_energy", reduction_ratio: "number" };
const DRYER = { inlets: ["in", "gas_in"], outlets: ["solid", "gas"] };
const DRIED = { inlet_moisture: "fraction", saturation_temperature: "temperature", outlet_humidity: "fraction" };
const DRYING: Record<string, [string, string]> = { film_coefficient: ["W/m2/K", "htc"], critical_moisture: ["1", "fraction"], equilibrium_moisture: ["1", "fraction"], solids_loading: ["kg/m2", "number"] };
const BRINE = { duty: "power", crystal_flow: "mass_flow", water_activity: "number", ionic_strength: "number" };
const TRAYS: Setting[] = numbers("film_coefficient", "critical_moisture", "equilibrium_moisture", "solids_loading", "solid_temperature", "dryer_heat_loss");
// Coulson and Richardson, volume 2, example 5.2: settling velocities of a calcium carbonate slurry, mm/min.
const SETTLING = [[200, 13.4], [225, 10.76], [257, 8.6], [300, 6.6], [360, 4.9], [450, 3.2], [600, 1.8], [692, 1.21], [818, 0.8], [1000, 0.4]].map(([c, u]) => [c, u / 60000]);

/** Units that sort, make, grind and dry particles (T435 to T448). */
export const SOLIDS_MODELS: UnitModelDef[] = [
  {
    type: "gas_cyclone", category: "solids", prefix: "CY", ...DUST, family: "vessel",
    groups: [{ key: "separator_size", options: ["inlet_velocity", "cyclone_diameter"], optional: true }],
    specs: { inlet_velocity: ["m/s", "velocity"], cyclone_diameter: ["m", "diameter"], count: ["1", "number"], turns: ["1", "number"] },
    settings: numbers("count", "turns"), results: { ...COLLECTED, cyclone_inlet_velocity: "velocity", cut_size: "particle_size", equipment_diameter: "length" },
    drawings: { cyclone: "cyclone" }, pictures: { cyclone: "cyclone" }, sources: ["coulson"],
  },
  {
    type: "bag_filter", category: "solids", prefix: "BF", ...DUST, family: "vessel",
    groups: [{ key: "separator_size", options: ["cloth_velocity", "cloth_area"] }, { key: "fabric_target", options: ["pulse_pressure", "fabric_drag"] }, ...given("dust_efficiency")],
    specs: { cloth_velocity: ["m/s", "settling_velocity"], cloth_area: ["m2", "area"], fabric_drag: ["Pa*s/m", "number"], pulse_pressure: ["Pa", "pressure_difference"], dust_cake_resistance: ["1/s", "number"], cleaning_interval: ["s", "time"],
      housing_drop: ["Pa", "pressure_difference"], dust_efficiency: ["1", "fraction"] },
    settings: numbers("dust_cake_resistance", "cleaning_interval", "housing_drop"), results: { ...COLLECTED, filter_area: "area", fabric_drop: "pressure_difference", dust_load: "density", dust_per_area: "number" },
    drawings: { bags: "bags" }, pictures: { bags: "separator_block" }, sources: ["epa"],
  },
  {
    type: "electrostatic_precipitator", category: "solids", prefix: "EP", ...DUST, family: "vessel",
    groups: [{ key: "separator_size", options: ["dust_efficiency", "collecting_area"] }],
    specs: { collecting_area: ["m2", "area"], migration_velocity: ["m/s", "velocity"] },
    settings: [...numbers("migration_velocity"), { table: "migration", columns: [{ key: "size", kind: "particle_size" }, { key: "velocity", kind: "velocity" }], example: [[1e-6, 0.05], [1e-5, 0.1], [1e-4, 0.2]] }, ...numbers("pressure_drop")],
    results: { ...COLLECTED, plate_area: "area", specific_collecting_area: "number" },
    drawings: { plates: "plates" }, pictures: { plates: "separator_block" }, sources: ["epa"],
  },
  {
    type: "hydrocyclone", category: "solids", prefix: "HC", ...SLURRY, family: "vessel",
    groups: [], specs: { feed_opening: ["m", "diameter"], overflow_opening: ["m", "diameter"], underflow_opening: ["m", "diameter"], vortex_height: ["m", "length"], cut_factor: ["1", "number"] },
    settings: numbers("cyclone_diameter", "feed_opening", "overflow_opening", "underflow_opening", "vortex_height", "count", "cut_factor"),
    results: { ...COLLECTED, sharpness: "number", liquid_to_underflow: "fraction", solids_volume_fraction: "fraction" },
    drawings: { hydrocyclone: "hydrocyclone" }, pictures: { hydrocyclone: "cyclone" }, sources: ["coulson"],
  },
  {
    type: "sedimenting_centrifuge", category: "solids", prefix: "CF", inlets: ["in"], outlets: ["centrate", "cake"], family: "rotating",
    groups: [], specs: { rotation_speed: ["1/s", "number"], inner_radius: ["m", "diameter"], outer_radius: ["m", "diameter"], bowl_length: ["m", "length"], discs: ["1", "number"], disc_angle: ["rad", "number"], cake_liquid_ratio: ["1", "number"] },
    settings: [{ option: "bowl", values: ["tubular", "disc"] }, ...numbers("rotation_speed", "inner_radius", "outer_radius"), { spec: "bowl_length", when: ["bowl", "tubular"] }, { spec: "discs", when: ["bowl", "disc"] }, { spec: "disc_angle", when: ["bowl", "disc"] },
      ...numbers("cake_liquid_ratio", "count")],
    results: { ...COLLECTED, sigma_area: "area", critical_size: "particle_size", acceleration_ratio: "number", residence_time: "time" },
    drawings: { bowl: "centrifuge" }, pictures: { bowl: "separator_block" }, sources: ["coulson"],
  },
  {
    type: "thickener", category: "solids", prefix: "TH", ...SLURRY, family: "vessel",
    groups: given("underflow_concentration"), specs: { underflow_concentration: ["kg/m3", "density"], thickener_diameter: ["m", "length"], area_factor: ["1", "number"] },
    settings: [{ table: "settling", columns: [{ key: "concentration", kind: "density" }, { key: "velocity", kind: "settling_velocity" }], example: SETTLING }, ...numbers("thickener_diameter", "area_factor")],
    results: { thickener_area: "area", limiting_concentration: "density", solids_flux: "mass_flux", area_used: "fraction", liquid_to_underflow: "fraction" },
    drawings: { thickener: "thickener" }, pictures: { thickener: "cone_tank" }, sources: ["coulson"],
  },
  {
    type: "washing_thickeners", category: "solids", prefix: "WT", inlets: ["in", "wash_in"], outlets: ["overflow", "underflow"], family: "vessel",
    groups: given("underflow_liquid_ratio"), specs: { underflow_liquid_ratio: ["1", "number"], wash_stages: ["1", "number"] },
    settings: numbers("wash_stages"), results: { washed_out: "fraction", wash_ratio: "number", liquid_to_underflow: "fraction" },
    drawings: { train: "washing" }, pictures: { train: "cone_tank" }, sources: ["coulson"],
  },
  {
    type: "crusher", category: "solids", prefix: "CR", ...ONE, family: "rotating",
    groups: given("product_size"), specs: { product_size: ["m", "particle_size"], size_slope: ["1", "number"], work_index: ["J/kg", "specific_energy"], rittinger_constant: ["J*m/kg", "number"], kick_constant: ["J/kg", "specific_energy"] },
    settings: [{ option: "law", values: ["bond", "rittinger", "kick"] }, { spec: "work_index", when: ["law", "bond"] }, { spec: "rittinger_constant", when: ["law", "rittinger"] }, { spec: "kick_constant", when: ["law", "kick"] }, ...numbers("size_slope")],
    results: GROUND, drawings: { jaws: "crusher" }, pictures: { jaws: "separator_block" }, sources: ["coulson"],
  },
  {
    type: "ball_mill", category: "solids", prefix: "BM", ...ONE, family: "rotating",
    groups: [{ key: "mill_time", options: ["residence_time", "mill_holdup"] }],
    specs: { residence_time: ["s", "time"], mill_holdup: ["kg", "mass"], mill_power: ["W", "power"], mill_tanks: ["1", "number"], breakage_rate: ["1/s", "rate_constant"], breakage_exponent: ["1", "number"], breakage_peak_size: ["m", "particle_size"],
      breakage_fall: ["1", "number"], fines_share: ["1", "fraction"], fines_exponent: ["1", "number"], coarse_exponent: ["1", "number"] },
    settings: numbers("work_index", "mill_power", "mill_tanks", "breakage_rate", "breakage_exponent", "breakage_peak_size", "breakage_fall", "fines_share", "fines_exponent", "coarse_exponent"),
    results: { ...GROUND, solids_holdup: "mass" }, drawings: { drum: "mill" }, pictures: { drum: "drum_lying" }, sources: ["coulson"],
  },
  {
    type: "screen", category: "solids", prefix: "SC", inlets: ["in"], outlets: ["oversize", "undersize"], family: "mixing",
    groups: [], specs: { screen_opening: ["m", "particle_size"], wire_diameter: ["m", "particle_size"], chances: ["1", "number"], screen_cut: ["m", "particle_size"], screen_sharpness: ["1", "number"], liquid_to_oversize: ["1", "fraction"] },
    settings: [{ option: "screen_model", values: ["opening", "cut_size", "table"] }, ...["screen_opening", "wire_diameter", "chances"].map((spec): Setting => ({ spec, when: ["screen_model", "opening"] })),
      ...["screen_cut", "screen_sharpness"].map((spec): Setting => ({ spec, when: ["screen_model", "cut_size"] })),
      { table: "partition", columns: [{ key: "size", kind: "particle_size" }, { key: "share", kind: "fraction" }], example: [[0.002, 0], [0.004, 0.2], [0.005, 0.5], [0.006, 0.8], [0.008, 1]], when: ["screen_model", "table"] }, ...numbers("liquid_to_oversize")],
    results: { oversize_flow: "mass_flow", undersize_flow: "mass_flow", screen_efficiency: "fraction" },
    drawings: { deck: "screen" }, pictures: { deck: "separator_block" }, sources: ["coulson"],
  },
  {
    type: "solution_crystallizer", category: "solids", prefix: "CX", inlets: ["in"], outlets: ["vapor", "slurry"], family: "vessel",
    groups: given("temperature"),
    specs: { evaporated_share: ["1", "fraction"], hydrate_ratio: ["1", "number"], growth_rate: ["m/s", "growth_rate"], crystal_density: ["kg/m3", "density"], crystal_heat_capacity: ["J/kg/K", "specific_heat"], crystallisation_heat: ["J/kg", "specific_energy"] },
    settings: [{ component: "solute" }, { component: "crystal_solvent" }, { table: "solubility", columns: [{ key: "temperature", kind: "temperature" }, { key: "solubility", kind: "number" }], example: [[293.15, 1.08], [313.15, 1.67]] },
      ...numbers("growth_rate", "residence_time", "crystal_density", "crystal_heat_capacity", "crystallisation_heat", "hydrate_ratio", "evaporated_share", "pressure")],
    results: { crystal_flow: "mass_flow", crystal_yield: "fraction", mean_size: "particle_size", mother_liquor_solubility: "number", evaporated_mass_flow: "mass_flow", crystallizer_volume: "volume" },
    drawings: { mixed: "crystallizer" }, pictures: { mixed: "cstr_closed" }, sources: ["coulson"],
  },
  {
    type: "rotary_dryer", category: "solids", prefix: "RD", ...DRYER, family: "heat",
    groups: [{ key: "evaporator_target", options: ["outlet_moisture", "dryer_length"] }, { key: "separator_size", options: ["gas_mass_velocity", "dryer_diameter"] }],
    specs: { outlet_moisture: ["1", "fraction"], dryer_length: ["m", "length"], gas_mass_velocity: ["kg/m2/s", "mass_flux"], dryer_diameter: ["m", "length"], solid_temperature: ["K", "temperature"], dryer_heat_loss: ["W", "power"], solids_fill: ["1", "fraction"], bulk_density: ["kg/m3", "density"] },
    settings: [{ component: "moisture" }, ...numbers("solid_temperature", "dryer_heat_loss", "solids_fill", "bulk_density")],
    results: { ...DRIED, transfer_units: "number", volumetric_coefficient: "number", equipment_length: "length" },
    drawings: { drum: "rotary" }, pictures: { drum: "drum_lying" }, sources: ["nptel"],
  },
  {
    type: "tunnel_dryer", category: "solids", prefix: "TD", ...DRYER, family: "heat",
    groups: given("outlet_moisture"), specs: DRYING, settings: [{ component: "moisture" }, { option: "gas_direction", values: ["counter", "along"] }, ...TRAYS],
    results: { ...DRIED, drying_surface: "area", drying_time: "time" }, drawings: { belt: "belt" }, pictures: { belt: "separator_block" }, sources: ["coulson"],
  },
  {
    type: "batch_dryer", category: "solids", prefix: "BD", ...DRYER, family: "heat",
    groups: given("outlet_moisture", "batch_mass"), specs: { ...DRYING, batch_mass: ["kg", "mass"], turnaround_time: ["s", "time"] }, settings: [{ component: "moisture" }, ...TRAYS, ...numbers("turnaround_time")],
    results: { ...DRIED, drying_surface: "area", drying_time: "time", cycle_time: "time", chambers: "number", batches_per_day: "number" }, drawings: { trays: "trays" }, pictures: { trays: "separator_block" }, sources: ["coulson"],
  },
  // Salt solutions, with the property method PITZER (T347).
  {
    type: "evaporator", category: "solids", prefix: "BE", inlets: ["in"], outlets: ["vapor", "out"], family: "vessel",
    groups: given("temperature", "water_fraction"), specs: { water_fraction: ["1", "fraction"] }, settings: [], results: { ...BRINE, pressure: "pressure" },
    drawings: { mixed: "brine_evaporator" }, pictures: { mixed: "cstr_closed" }, sources: ["coulson"], method: "PITZER",
  },
  {
    type: "crystallizer", category: "solids", prefix: "BC", ...ONE, family: "vessel",
    groups: given("temperature"), specs: {}, settings: [], results: BRINE,
    drawings: { mixed: "brine_crystallizer" }, pictures: { mixed: "cstr_closed" }, sources: ["coulson"], method: "PITZER",
  },
];
