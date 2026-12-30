import { TRACE_STEPS } from "./traceCatalog";

/**
 * Range of use and other ways of each step (T1411, D920). The texts are `trace.limits.<key>` and `trace.others.<key>`.
 * What a limit says stands in the theory manual or in the source that is named with it; nothing is added from elsewhere.
 */
export interface StepNotes {
  /** A balance, a definition or a choice of the user: right wherever its inputs are. */
  exact?: boolean;
  limits: string[];
  /** The limits of the property method of the flowsheet count too, and any other method can be chosen. */
  method?: boolean;
  /** Other ways that the app offers for the same task. */
  others: string[];
}

/** Sources of the limits: keys of `trace.refs`. A limit without an entry stands in the theory manual alone. */
export const LIMIT_REFERENCES: Record<string, string> = {
  steady_state: "felder", equilibrium: "seader_flash", log_mean: "kern", shell_side: "kern", constant_volatility: "seader_column", bubble_point: "wang_henke",
  one_liquid: "naphtali_sandholm", wegstein_steps: "wegstein", turton_curve: "turton", six_tenths: "turton", turton_pressure: "turton", turton_wall: "turton", netl_curve: "netl_costs",
  local_optimum: "scipy_optimize", equal_years: "turton_economics", default_prices: "wvu_utilities", steam: "iapws_if97",
};

type Rule = [steps: string, notes: Partial<StepNotes>];
const exact = { exact: true }, balance = { limits: ["steady_state"] };
const shortcut = { limits: ["constant_volatility"], others: ["rigorous_columns"] };
const pressure = { exact: true, others: ["pressure_input"] };

/** The first rule that fits a step counts. A name ends with * where it stands for several steps. */
const RULES: Rule[] = [
  ["common.pressure_*", pressure],
  ["common.flash_*", { limits: ["equilibrium"], method: true, others: ["state_input"] }],
  ["common.energy_balance", balance],
  ["mixer.energy_balance", balance],
  ["mixer.pressure_*", { exact: true, others: ["mixer_pressure"] }],
  ["mixer.*", exact],
  ["splitter.*", exact],
  ["heater.temperature_change", { exact: true, others: ["state_input"] }],
  ["heater.*", { limits: ["equilibrium"], method: true, others: ["state_input"] }],
  ["flash.k_values_*", { limits: ["equilibrium"], method: true }],
  ["flash.single_phase_*", { limits: ["equilibrium"], method: true }],
  ["flash.*", exact],
  ["valve.*", { limits: ["steady_state"], others: ["rated_valve"] }],
  ["pump.*", { limits: ["incompressible", "no_drive_losses"], others: ["rated_pump"] }],
  ["machine.pressure_increase", pressure],
  ["machine.expansion_work", { limits: ["no_drive_losses"], method: true }],
  ["machine.intercooled_stages", { limits: ["no_drive_losses"], method: true, others: ["single_compressors"] }],
  ["machine.*", { limits: ["no_drive_losses"], method: true, others: ["compressors"] }],
  ["pipe.*", { limits: ["pipe_flow", "two_phase"], others: ["two_phase_methods"] }],
  ["exchanger.geometry_rating", { limits: ["shell_side"], others: ["exchanger_input"] }],
  ["exchanger.lmtd_*", { limits: ["log_mean"], others: ["zones"] }],
  ["exchanger.zoned_ua", { limits: ["zone_mean"] }],
  ["exchanger.ua_rating", { limits: ["zone_mean"], others: ["exchanger_input"] }],
  ["exchanger.*", { limits: ["steady_state"], others: ["exchanger_input"] }],
  ["reactor.conversion", { limits: ["own_conversion"], others: ["reactors"] }],
  ["reactor.equilibrium_*", { limits: ["reaction_equilibrium"], method: true, others: ["reactors"] }],
  ["reactor.cstr_*", { limits: ["ideal_mixing", "rate_range"], others: ["reactors"] }],
  ["reactor.pfr_*", { limits: ["plug_flow", "rate_range"], others: ["reactors"] }],
  ["reactor.component_balance", exact],
  ["reactor.*", balance],
  ["separator.recoveries", { limits: ["own_split"], others: ["separators"] }],
  ["separator.energy_balance", balance],
  ["separator.*", { limits: ["equilibrium"], method: true }],
  ["column.fenske", shortcut], ["column.distribution", shortcut], ["column.underwood", shortcut], ["column.gilliland_kirkbride", shortcut],
  ["column.shortcut_duties", balance], ["column.total_duties", balance], ["column.partial_duties", balance], ["column.surroundings", balance],
  ["column.newton_*", { limits: ["one_liquid", "several_solutions"], method: true, others: ["other_columns"] }],
  ["column.stop_newton", { limits: ["several_solutions"], others: ["other_columns"] }],
  ["column.stop_no_start", { limits: ["several_solutions"], others: ["other_columns"] }],
  ["column.target_search", { exact: true, others: ["other_columns"] }],
  ["column.*", { limits: ["bubble_point"], method: true, others: ["other_columns"] }],
  ["recycle.start", { exact: true, others: ["loop_start"] }],
  ["recycle.wegstein*", { limits: ["wegstein_steps"], others: ["loop_methods"] }],
  ["recycle.*", { others: ["loop_methods"] }],
  ["optimiser.input", exact],
  ["optimiser.stop_every_combination", exact],
  ["optimiser.*", { limits: ["local_optimum"], others: ["studies"] }],
  ["stream.molar_mass", exact],
  ["stream.density_correlation", { limits: ["liquid_volume"] }],
  ["stream.heat_capacity_liquid", { limits: ["liquid_heat"] }],
  ["stream.*_steam", { limits: ["steam"], method: true }],
  ["stream.phases_*", { limits: ["equilibrium"], method: true }],
  ["stream.*", { method: true }],
  ["cost.size_from_result", exact],
  ["cost.utility_exchanger", { limits: ["assumed_coefficient"], others: ["coefficient"] }],
  ["cost.area_from_ua", { limits: ["assumed_coefficient"], others: ["coefficient"] }],
  ["cost.reactor_vessel", { limits: ["vessel_shape"] }],
  ["cost.column_shell", { limits: ["extra_height"], others: ["extra_height"] }],
  ["cost.base_curve", { limits: ["turton_curve"], others: ["quoted_price"] }],
  ["cost.*six_tenths", { limits: ["six_tenths"], others: ["quoted_price"] }],
  ["cost.pressure_curve", { limits: ["turton_pressure"], others: ["quoted_price"] }],
  ["cost.vessel_wall", { limits: ["turton_wall"], others: ["quoted_price"] }],
  ["cost.vessel_vacuum", { limits: ["turton_wall"], others: ["quoted_price"] }],
  ["cost.open_*", { limits: ["netl_curve"], others: ["quoted_price"] }],
  ["cost.purchase", { limits: ["cost_index"], others: ["quoted_price"] }],
  ["cost.bare_module", { limits: ["module_factors"], others: ["quoted_price"] }],
  ["cost.total_module", { limits: ["module_factors"], others: ["quoted_price"] }],
  ["cost.grassroots", { limits: ["module_factors"], others: ["quoted_price"] }],
  ["cost.*", exact],
  ["utility.cheapest", { exact: true, others: ["utility_choice"] }],
  ["utility.chosen", { exact: true, others: ["utility_choice"] }],
  ["utility.annual_cost", { limits: ["default_prices"], others: ["own_prices"] }],
  ["utility.*", exact],
  ["economics.annuity", { limits: ["equal_years"], others: ["cash_flow"] }],
  ["economics.npv_level", { limits: ["equal_years"], others: ["cash_flow"] }],
  ["economics.annual_net", { limits: ["equal_years"], others: ["cash_flow"] }],
  ["economics.purchase_update", { limits: ["cost_index"], others: ["quoted_price"] }],
  ["economics.roi", { limits: ["no_time_value"], others: ["measures"] }],
  ["economics.payback", { limits: ["no_time_value"], others: ["measures"] }],
  ["economics.*", exact],
];

const fits = (rule: string, step: string) => {
  const star = rule.indexOf("*");
  return star < 0 ? rule === step : step.startsWith(rule.slice(0, star)) && step.endsWith(rule.slice(star + 1));
};

/** Undefined for a step that nobody has written about; a test keeps the catalogue and the notes together. */
export function stepNotes(step: string): StepNotes | undefined {
  const notes = RULES.find(([rule]) => fits(rule, step))?.[1];
  return notes && { limits: [], others: [], ...notes };
}

/** Rules that no step of the catalogue uses. */
export const unusedRules = () => {
  const used = new Set(Object.keys(TRACE_STEPS).map((step) => RULES.find(([rule]) => fits(rule, step))));
  return RULES.filter((rule) => !used.has(rule)).map(([rule]) => rule);
};
