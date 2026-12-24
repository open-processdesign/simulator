/**
 * Pictures of real equipment (T168), one for every subtype of `equipment.tsx`. They are drawn from
 * our own models with `tools/equipment-pictures`; units that use the same apparatus share a picture.
 */
import { MODEL_PICTURES } from "./models";

const files = import.meta.glob<string>("./pictures/*.webp", { eager: true, query: "?url", import: "default" });

const storage = { cone_tank: "cone_tank", floating_roof_tank: "floating_roof_tank", sphere: "sphere", bullet: "bullet_tank", gas_cylinders: "gas_cylinders" };
const settler = { boot: "drum_boot", weir: "drum_weir", plate_pack: "drum_plates", vertical: "settler_upright" };
const contact = { packed: "column_packed", trays: "column_trays", structured: "column_structured", spray: "column_spray" };
const vessel = { vessel: "reactor_vessel", fixed_bed: "reactor_fixed_bed", jacketed: "reactor_jacketed" };

export const PICTURES: Record<string, Record<string, string>> = {
  feed: { arrow: "feed_line", ...storage },
  product: { arrow: "product_line", ...storage },
  mixer: { triangle: "mixing_tee", static: "static_mixer", stirred: "stirred_mixer", box: "mixing_box" },
  splitter: { triangle: "splitting_tee", manifold: "manifold", box: "splitter_box" },
  component_splitter: { block: "separator_block", membrane: "membrane_skid", adsorber: "adsorber_beds" },
  filter: { press: "filter_press", drum: "filter_drum" },
  flash: { vertical: "drum_upright", demister: "drum_demister", horizontal: "drum_lying", cyclone: "cyclone" },
  decanter: settler,
  three_phase_flash: settler,
  absorber: contact,
  stripper: contact,
  liquid_liquid_extractor: { sieve_plates: "extractor_sieve", rotating_discs: "extractor_discs", packed: "column_packed" },
  shortcut_column: { shortcut: "still_closed", trays: "still_trays", packed: "still_packed" },
  distillation_column: { trays: "still_trays", packed: "still_packed", structured: "still_structured" },
  heater: { round: "exchanger_closed", shell_tube: "exchanger_fixed", fired: "fired_heater", electric: "electric_heater", air_cooler: "air_cooler" },
  air_cooler: { forced: "air_cooler", induced: "air_cooler_induced" },
  heat_exchanger: { fixed_tubes: "exchanger_fixed", u_tubes: "exchanger_u", kettle: "kettle", plate: "plate_exchanger", double_pipe: "double_pipe", spiral: "spiral_exchanger", air_cooled: "air_cooler" },
  valve: { control: "valve_control", gate: "valve_gate", globe: "valve_globe", ball: "valve_ball", butterfly: "valve_butterfly", check: "valve_check" },
  pump: { centrifugal: "pump_centrifugal", gear: "pump_gear", piston: "pump_piston", diaphragm: "pump_diaphragm", screw: "pump_screw", vertical_inline: "pump_inline" },
  compressor: { centrifugal: "compressor_centrifugal", axial: "compressor_axial", reciprocating: "compressor_reciprocating", screw: "compressor_screw", blower: "blower" },
  polytropic_compressor: { staged: "compressor_barrel", axial: "compressor_axial", screw: "compressor_screw" },
  multistage_compressor: { two_stage: "compressor_two_stage", three_stage: "compressor_three_stage", reciprocating: "compressor_reciprocating" },
  expander: { turbine: "turbine", generator: "turbine_generator", radial: "turbine_radial" },
  pipe: { straight: "pipe_flanged", insulated: "pipe_insulated", expansion_loop: "pipe_loop" },
  conversion_reactor: { fixed_bed: "reactor_fixed_bed", multi_bed: "reactor_multi_bed", multitubular: "reactor_multitubular", fluidised_bed: "reactor_fluidised", bubble_column: "bubble_column" },
  equilibrium_reactor: vessel,
  gibbs_reactor: vessel,
  yield_reactor: vessel,
  cstr: { stirred: "cstr_closed", jacketed: "cstr_jacketed", coil: "cstr_coil", open_tank: "cstr_open" },
  pfr: { empty_tube: "tube_empty", packed_tube: "tube_packed", multitubular: "tube_bundle", jacketed: "tube_jacketed", coil: "tube_coil" },
  ...MODEL_PICTURES,
};

/** Address of the picture of an equipment subtype. */
export const pictureOf = (type: string, subtype: string): string | undefined => files[`./pictures/${PICTURES[type]?.[subtype]}.webp`];

export const pictureFiles = () => Object.keys(files).map((path) => path.slice("./pictures/".length, -".webp".length));
