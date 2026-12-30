/**
 * Equations for the solution traces (T130, D050). The engine records each step's key and
 * numbers (`results.traces`); the step titles and explanations live in `web/locales`
 * under `trace.steps.<key>`, and the equations below are the same in every language.
 * Sources are listed under `trace.refs.<key>`.
 */
import type { Kind } from "@/units/units";

export type RowLabel = "component" | "iteration" | "stream" | "point" | "stage" | "reaction" | "year" | "utility" | "equipment" | "tear" | "run" | "trial" | "input" | "phase";

export interface StepInfo {
  /** Absent where a step states a choice and calculates nothing. */
  equation?: string;
  rows?: RowLabel;
}

export const TRACE_STEPS: Record<string, StepInfo> = {
  "common.pressure_spec": { equation: "P_out = P_spec" },
  "common.pressure_drop": { equation: "P_out = P_in − ΔP" },
  "common.pressure_same": { equation: "P_out = P_in" },
  "common.flash_pt": { equation: "(T, P) → phase equilibrium → V/F, h_out" },
  "common.flash_pvf": { equation: "(P, V/F) → phase equilibrium → T, h_out" },
  "common.flash_duty": { equation: "h_out = h_in + Q / F;   (P, h_out) → phase equilibrium → T, V/F" },
  "common.flash_ph": { equation: "(P, h_out) → phase equilibrium → T, V/F" },
  "common.energy_balance": { equation: "Q = F · (h_out − h_in)" },
  "mixer.material_balance": { equation: "F_out = Σ_j F_j", rows: "stream" },
  "mixer.composition": { equation: "z_i = Σ_j F_j z_ij / F_out", rows: "component" },
  "mixer.energy_balance": { equation: "h_out = Σ_j F_j h_j / F_out", rows: "stream" },
  "mixer.pressure_spec": { equation: "P_out = P_spec" },
  "mixer.pressure_lowest": { equation: "P_out = min_j P_j" },
  "splitter.fractions": { equation: "F_k = s_k · F_in", rows: "stream" },
  "splitter.molar_flow": { equation: "F_k = specified;   F_last = F_in − Σ_k F_k", rows: "stream" },
  "splitter.mass_flow": { equation: "m_k = specified;   m_last = m_in − Σ_k m_k", rows: "stream" },
  "heater.subcooling": { equation: "T_out = T_bubble(P_out) − ΔT" },
  "heater.superheat": { equation: "T_out = T_dew(P_out) + ΔT" },
  "heater.temperature_change": { equation: "T_out = T_in + ΔT" },
  "pump.pressure_ratio": { equation: "P_out = r P_in" },
  "pump.shaft_power": { equation: "P_out = P_in + W η / (F V_L)" },
  "splitter.rest": { equation: "s_last = 1 − Σ_k s_k" },
  "splitter.same_state": { equation: "T_k = T_in,   P_k = P_in,   z_k = z_in" },
  "flash.k_values_ideal": { equation: "K_i = y_i / x_i = P_i^sat(T) / P", rows: "component" },
  "flash.k_values_activity": { equation: "K_i = y_i / x_i = γ_i(T, x) · P_i^sat(T) / P", rows: "component" },
  "flash.k_values_eos": { equation: "K_i = y_i / x_i = φ_i^L(T, P, x) / φ_i^V(T, P, y)", rows: "component" },
  "flash.rachford_rice": {
    equation: "f(β) = Σ_i z_i (K_i − 1) / [1 + β (K_i − 1)] = 0;   β_(n+1) = β_n − f(β_n) / f′(β_n)",
    rows: "iteration",
  },
  "flash.single_phase_vapor": { equation: "Σ_i z_i / K_i ≤ 1  →  β = 1" },
  "flash.single_phase_liquid": { equation: "Σ_i z_i K_i ≤ 1  →  β = 0" },
  "flash.material_balance": { equation: "V = β · F,   L = F − V" },
  // Equipment, reactors and columns (T312)
  "valve.isenthalpic": { equation: "h_out = h_in" },
  "machine.pressure_increase": { equation: "P_out = P_in + ΔP" },
  "pump.work": { equation: "W = F V_L ΔP / η" },
  "machine.enthalpy_rise": { equation: "h_out = h_in + W/F" },
  "machine.isentropic_state": { equation: "s_s = s_in;   (P_out, s_s) → (T_s, h_s)" },
  "machine.compression_work": { equation: "Δh = (h_s − h_in)/η;   h_out = h_in + Δh;   W = F Δh" },
  "machine.expansion_work": { equation: "Δh = η(h_s − h_in);   h_out = h_in + Δh;   W = −F Δh" },
  "machine.polytropic_state": { equation: "dh/d ln(P/P_in) = P V(P, h)/η" },
  "machine.polytropic_work": { equation: "W = F(h_out − h_in)" },
  "exchanger.hot_temperature": { equation: "Q = F_h(h_hi − h_ho) = F_c(h_co − h_ci)" },
  "exchanger.cold_temperature": { equation: "Q = F_c(h_co − h_ci) = F_h(h_hi − h_ho)" },
  "exchanger.specified_duty": { equation: "h_ho = h_hi − Q/F_h;   h_co = h_ci + Q/F_c" },
  "exchanger.ua_rating": { equation: "UA_zones(Q) = UA_spec;   h_ho = h_hi − Q/F_h;   h_co = h_ci + Q/F_c" },
  "exchanger.geometry_rating": { equation: "UA_zones(Q) = U A F_correct;   h_ho = h_hi − Q/F_h;   h_co = h_ci + Q/F_c" },
  "exchanger.lmtd_co_current": { equation: "a = T_hi − T_ci;   b = T_ho − T_co;   LMTD = (a − b)/ln(a/b)" },
  "exchanger.lmtd_counter_current": { equation: "a = T_hi − T_co;   b = T_ho − T_ci;   LMTD = (a − b)/ln(a/b)" },
  "exchanger.zoned_ua": { equation: "UA = Σ_k ΔQ_k/LMTD_k;   ΔT_mean = Q/UA", rows: "point" },
  "separator.recoveries": { equation: "n_top,i = r_i n_in,i;   n_bottom,i = n_in,i − n_top,i", rows: "component" },
  "separator.energy_balance": { equation: "Q = Σ_j F_j h_j − F_in h_in", rows: "stream" },
  "separator.decanter": { equation: "f_i^L1 = f_i^L2;   F_j = β_j F_in", rows: "stream" },
  "separator.three_phase": { equation: "f_i^j = f_i^k;   F_j = β_j F_in", rows: "stream" },
  "separator.pure_phase": { equation: "(T, P, z) → β_j;   F_j = β_j F_in", rows: "stream" },
  "pipe.isenthalpic_march": { equation: "h(z) = h_in;   P_(k+1) = P_k − ΔP_k", rows: "point" },
  "pipe.pressure_balance": { equation: "ΔP = P_in − P_out = ΔP_friction + ΔP_elevation + ΔP_fittings" },
  "machine.intercooled_stages": { equation: "P_j = P_in(P_out/P_in)^(j/N);   h_j = h_in,j + (h_s,j − h_in,j)/η;   W = Σ_j F(h_j − h_in,j);   Q_cool = Σ_j F(h_j − h_cooled,j)", rows: "stage" },
  "reactor.conversion": { equation: "ξ_j = X_j F_key,j/(−ν_key,j)", rows: "reaction" },
  "reactor.equilibrium_gas": { equation: "Σ_i ν_ij ln(f_i/P°) = ln K_j", rows: "reaction" },
  "reactor.equilibrium_liquid": { equation: "Σ_i ν_ij ln(f_i/f_i^pure) = ln K_j", rows: "reaction" },
  "reactor.cstr_gas": { equation: "ξ_j = V r_j,out   |   ξ_j = W_cat r_j,out", rows: "reaction" },
  "reactor.cstr_liquid": { equation: "ξ_j = V r_j,out   |   ξ_j = W_cat r_j,out", rows: "reaction" },
  "reactor.pfr_gas": { equation: "dξ_j/ds = r_j;   dF_i/ds = Σ_j ν_ij r_j", rows: "reaction" },
  "reactor.pfr_liquid": { equation: "dξ_j/ds = r_j;   dF_i/ds = Σ_j ν_ij r_j", rows: "reaction" },
  "reactor.component_balance": { equation: "F_i,out = F_i,in + Σ_j ν_ij ξ_j", rows: "component" },
  "reactor.fixed_temperature": { equation: "Q = Ḣ_out − Ḣ_in;   Ḣ = F(h + Σ_i z_i ΔH°_f,i)" },
  "reactor.specified_heat": { equation: "Ḣ_out = Ḣ_in + Q;   Ḣ = F(h + Σ_i z_i ΔH°_f,i)" },
  "column.fenske": { equation: "N_min = ln[(r_LK/(1 − r_LK))(r_HK/(1 − r_HK))]/ln α_LK", rows: "component" },
  "column.distribution": { equation: "s_i = α_i^N_min (1 − r_HK)/r_HK;   d_i = f_i s_i/(1 + s_i);   b_i = f_i − d_i", rows: "component" },
  "column.underwood": { equation: "Σ_i α_i z_i/(α_i − θ) = 1 − q;   R_min = Σ_i α_i x_D,i/(α_i − θ) − 1;   R = m R_min", rows: "component" },
  "column.gilliland_kirkbride": { equation: "X = (R − R_min)/(R + 1);   Y = 1 − exp[(1 + 54.4X)(X − 1)/((11 + 117.2X)√X)];   N = (N_min + Y)/(1 − Y);   ρ = [(z_HK/z_LK)(x_B,LK/x_D,HK)² B/D]^0.206;   N_feed = Nρ/(1 + ρ)" },
  "column.shortcut_duties": { equation: "Q_c = D h_D + R D h_R − (R + 1)D h_dew;   Q_r = D h_D + B h_B − F h_F − Q_c" },
  "column.bubble_point_stages": { equation: "y_i,j = K_i,j x_i,j;   Σ_i y_i,j = 1", rows: "stage" },
  "column.total_duties": { equation: "ΣF_in = ΣF_out;   Q_c = L_1 h_L,1 + D h_L,1 − V_2 h_V,2;   Q_r = Σ_out F h − Σ_in F h − Q_c", rows: "stream" },
  "column.surroundings": { equation: "Q_c and Q_r above close the balance with W added by the pumps and Q_s from the surroundings" },
  "column.partial_duties": { equation: "ΣF_in = ΣF_out;   Q_c = L_1 h_L,1 + D h_V,1 − V_2 h_V,2;   Q_r = Σ_out F h − Σ_in F h − Q_c", rows: "stream" },
  // Costs, utilities and economics (T1407)
  "cost.size_from_result": { equation: "A = result of the unit" },
  "cost.utility_exchanger": { equation: "LMTD = (a − b)/ln(a/b);   A = Q/(U · LMTD)", rows: "utility" },
  "cost.fired_duty": { equation: "A = Q" },
  "cost.area_from_ua": { equation: "A = UA/U" },
  "cost.vessel_volume": { equation: "A = π/4 · D² · H" },
  "cost.reactor_vessel": { equation: "D = (4V/3π)^(1/3);   H = 3D" },
  "cost.column_shell": { equation: "A = π/4 · D² · (H + H_added)" },
  "cost.tray_area": { equation: "A = π/4 · D²;   N < 20:  log₁₀ f_q = 0.4771 + 0.08561 log₁₀ N − 0.3473 (log₁₀ N)²" },
  "cost.packing_volume": { equation: "A = π/4 · D² · H" },
  "cost.dryer_shell": { equation: "A = π · D · L" },
  "cost.parallel_items": { equation: "n = ⌈A/A_max⌉;   A_each = A/n" },
  "cost.base_curve": { equation: "log₁₀ C = K1 + K2 log₁₀ A + K3 (log₁₀ A)²" },
  "cost.six_tenths": { equation: "C° = C(A_min) · (A/A_min)^0.6" },
  "cost.pressure_curve": { equation: "log₁₀ F_P = C1 + C2 log₁₀ p + C3 (log₁₀ p)²;   F_P ≥ 1" },
  "cost.vessel_wall": { equation: "t = (p + 1)D/[2(850 − 0.6(p + 1))] + 0.00315 m;   F_P = max(1, t/0.0063 m)" },
  "cost.vessel_vacuum": { equation: "p < −0.5 bar:   F_P = 1.25" },
  "cost.purchase": { equation: "C_p = C° · N · f_q · CEPCI/397" },
  "cost.bare_module": { equation: "C_BM = C_p (B1 + B2 F_M F_P)" },
  "cost.open_curve": { equation: "ln C between the printed points, linear in ln A" },
  "cost.open_material": { equation: "ΔC = C (F_M − 1)" },
  "cost.open_six_tenths": { equation: "f = (A/A_min)^0.6" },
  "cost.open_total": { equation: "s = N · f · CEPCI/389.5;   C_p = s (C + ΔC);   C_BM = s (C_installed + ΔC)" },
  "cost.sum": { equation: "Σ_k C_k", rows: "equipment" },
  "cost.total_module": { equation: "C_TM = 1.18 Σ C_BM" },
  "cost.grassroots": { equation: "C_GR = C_TM + 0.5 Σ C_BM,base" },
  "utility.cheapest": { equation: "heating: T_supply ≥ T_high + ΔT,  T_return ≥ T_low + ΔT;   cooling: T_supply ≤ T_low − ΔT,  T_return ≤ T_high − ΔT", rows: "utility" },
  "utility.chosen": { rows: "utility" },
  "utility.motor": { equation: "E = W/η" },
  "utility.generator": { equation: "E = −W · η" },
  "utility.annual_cost": { equation: "cost = E · t · price" },
  "utility.annual_co2": { equation: "m_CO₂ = E · t · factor" },
  "utility.mass_flow": { equation: "ṁ = E/Δh" },
  "utility.sum": { equation: "Σ_k cost_k,   Σ_k m_CO₂,k", rows: "utility" },
  "economics.yearly_cash_flow": { equation: "CF_t = Σ (income − spending of year t)", rows: "year" },
  "economics.discounting": { equation: "NPV = Σ_t CF_t/(1 + i)^t", rows: "year" },
  "economics.roi": { equation: "ROI = [Σ(revenue − cost) − C_fixed + sale]/(n · investment)" },
  "economics.payback": { equation: "Σ_(t ≤ T) (revenue − cost)_t = C_fixed", rows: "year" },
  "economics.discounted_payback": { equation: "Σ_(t ≤ T) (revenue − cost)_t/(1 + i)^t = C_fixed,discounted", rows: "year" },
  "economics.project_tax": { equation: "tax_t = rate · (income_t − carried losses);   CF_project = CF − tax", rows: "year" },
  "economics.equity_tax": { equation: "CF_owners = CF − tax + loan − interest − repayment", rows: "year" },
  "economics.purchase_update": { equation: "C_p = C_ref · CEPCI/CEPCI_ref" },
  "economics.installed": { equation: "C_installed = C_p · f" },
  "economics.total_capex": { equation: "CAPEX = C_installed + C_other" },
  "economics.annual_net": { equation: "CF = revenue − cost" },
  "economics.annuity": { equation: "a = [1 − (1 + i)^(−n)]/i" },
  "economics.npv_level": { equation: "NPV = CF · a − CAPEX" },
  // Iterative solvers (T1408)
  "recycle.start": { equation: "x_0", rows: "tear" },
  "recycle.wegstein": { equation: "s = (g_k − g_(k−1))/(x_k − x_(k−1));   q = s/(s − 1), −5 ≤ q ≤ 0;   x_(k+1) = q x_k + (1 − q) g_k", rows: "iteration" },
  "recycle.wegstein_broyden": { equation: "x_(k+1) = q x_k + (1 − q) g_k;   then x_(k+1) = x_k − H_k (g_k − x_k)", rows: "iteration" },
  "recycle.broyden": { equation: "x_(k+1) = x_k − H_k (g_k − x_k),   H_0 = −I", rows: "iteration" },
  "recycle.newton": { equation: "(∂g/∂x − I) Δx = −(g_k − x_k);   x_(k+1) = x_k + Δx", rows: "iteration" },
  "recycle.direct": { equation: "x_(k+1) = g(x_k)", rows: "iteration" },
  "recycle.stop_converged": { equation: "max |g − x|/scale ≤ tolerance" },
  "recycle.stop_limit": { equation: "k = k_max" },
  "recycle.stop_pressure_falls": { equation: "P_k − P(g_k) = constant > 0" },
  "recycle.stop_unit_failed": {},
  "column.target_search": { equation: "f(R or D) − f_target = 0", rows: "trial" },
  "column.bubble_point_start": { equation: "T_j linear from T_bubble − 5 K to T_dew + 5 K;   V_j = (R + 1) D" },
  "column.bubble_point_iterations": { equation: "K_i,j → x_i,j (component balances) → T_j (Σ_i K_i,j x_i,j = 1) → V_j (energy balances)", rows: "iteration" },
  "column.stop_converged": { equation: "max |ΔT_j| < tol_T   and   max |ΔV_j/V_j| < tol_V" },
  "column.stop_limit": { equation: "k = k_max" },
  "column.stop_negative_flow": { equation: "L_j ≤ 0   or   V_j ≤ 0" },
  "column.newton_runs": { equation: "F(v, l, T) = 0;   J ΔX = −F;   X ← X + t ΔX,  t ≤ 1", rows: "run" },
  "column.newton_iterations": { equation: "max |F|", rows: "iteration" },
  "column.stop_newton": { equation: "max |F| < tolerance" },
  "column.stop_no_start": {},
  "optimiser.input": { rows: "input" },
  "optimiser.trials": { equation: "min or max f(x),   x_low ≤ x ≤ x_high", rows: "trial" },
  "optimiser.stop_every_combination": {},
  "optimiser.stop_settled": { equation: "min_k |x_k − x_(k−1)|/(x_high − x_low) ≤ 10⁻⁵" },
  "optimiser.stop_ended": {},
  "optimiser.stop_no_result": {},
  // Properties of a stream (T1409)
  "flash.k_values_curve": { equation: "K_i = y_i / x_i = K_i(T)", rows: "component" },
  "flash.k_values_grayson": { equation: "K_i = y_i / x_i = ν_i° γ_i / φ_i^V", rows: "component" },
  "stream.phases_single": { equation: "(T, P, z) → one phase", rows: "phase" },
  "stream.phases_two": { equation: "(T, P, z) → V/F, x, y", rows: "phase" },
  "stream.phases_liquids": { equation: "(T, P, z) → β_j", rows: "phase" },
  "stream.molar_mass": { equation: "M = Σ_i z_i M_i;   w_i = z_i M_i/M;   ṁ = F · M", rows: "component" },
  "stream.enthalpy_eos": { equation: "h = Σ_j β_j (h_j^ig + h_j^dep);   h^ig = Σ_i z_i ∫ Cp_i^ig dT", rows: "phase" },
  "stream.enthalpy_activity": { equation: "h = Σ_j β_j (h_j^ig + h_j^dep);   h_L^dep = h^E − Σ_i x_i ΔH_vap,i (at low pressure)", rows: "phase" },
  "stream.enthalpy_steam": { equation: "h = Σ_j β_j h_j(T, P)", rows: "phase" },
  "stream.density_correlation": { equation: "V = Σ_j β_j V_j;   ρ = M/V;   V̇ = F · V", rows: "phase" },
  "stream.density_method": { equation: "V = Σ_j β_j V_j;   ρ = M/V;   V̇ = F · V", rows: "phase" },
  "stream.heat_capacity_gas": { equation: "Cp = Cp^ig + Cp^dep" },
  "stream.heat_capacity_liquid": { equation: "Cp from the pure liquids at T" },
  "stream.heat_capacity_steam": { equation: "Cp(T, P)" },
};

const BY_UNIT: Record<string, Kind> = {
  K: "temperature", Pa: "pressure", "mol/s": "molar_flow", W: "power", "J/mol": "molar_energy", "m3/mol": "molar_volume",
  "J/mol/K": "molar_heat_capacity", "W/K": "ua", "W/m2/K": "htc", m: "length", m2: "area", m3: "volume", "m/s": "velocity",
  "kg/s": "mass_flow", kg: "mass", s: "time", USD: "money", "USD/J": "energy_price", "J/kg": "specific_energy",
  "kg/mol": "molar_mass", "kg/m3": "density", "m3/s": "volumetric_flow", "J/(mol*K)": "molar_heat_capacity",
};
const BY_NAME: Record<string, Kind> = {
  lmtd: "temperature_difference", mean_temperature_difference: "temperature_difference", minimum_approach: "temperature_difference",
  pressure_increase: "pressure_difference", friction: "pressure_difference", elevation: "pressure_difference", fittings: "pressure_difference",
  diameter: "diameter", roughness: "roughness", approach: "temperature_difference", difference_a: "temperature_difference",
  difference_b: "temperature_difference", utility_lmtd: "temperature_difference", temperature_change: "temperature_difference", temperature_tolerance: "temperature_difference", temperature_offset: "temperature_difference", annual_co2: "emission",
};

/** Display kind for a traced value, from its SI unit and name. */
export function traceKind(name: string, unit: string): Kind {
  if (BY_NAME[name]) return BY_NAME[name];
  if (unit === "K" && name.startsWith("approach_")) return "temperature_difference";
  if (unit === "Pa" && name.includes("drop")) return "pressure_difference";
  return BY_UNIT[unit] ?? "fraction";
}

/** Shown in one unit whatever the unit set: factor from the unit of the engine and decimals. */
const FIXED: Record<string, { unit: string; factor: number; digits: number }> = {
  operating_time: { unit: "h", factor: 1 / 3600, digits: 0 }, co2_factor: { unit: "kg/GJ", factor: 1e9, digits: 2 },
  wall_thickness: { unit: "mm", factor: 1000, digits: 2 },
};

/** The unit of a value that no unit set converts: the size in a price correlation, a gauge pressure in bar, or money in another currency. */
export function fixedUnit(name: string, unit: string) {
  if (FIXED[name]) return FIXED[name];
  if (name.includes("capacity") || unit === "bar") return { unit: unit.replace(/(\D)([23])$/, (_, a: string, n: string) => a + (n === "2" ? "²" : "³")), factor: 1, digits: 2 };
  return /^[A-Z]{3}$/.test(unit) && unit !== "USD" ? { unit, factor: 1, digits: 0 } : undefined;
}

/** Values without a unit that count something, shown without decimals when whole. */
export const COUNTS = new Set(["zones", "segments", "profile_points", "iterations", "stages", "feed_stage", "stage", "items", "parallel_items", "trays", "cepci", "base_cepci",
  "reference_cepci", "estimate_cepci", "operating_years", "payback", "discounted_payback",
  "tear_streams", "passes", "refused_passes", "iteration_limit", "runs", "trials", "failed_trials"]);

/** What is left when a solver stops: small, and never shown as zero. */
export const RESIDUALS = new Set(["temperature_change", "temperature_tolerance", "flow_change"]);
