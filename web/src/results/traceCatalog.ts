/**
 * Equations for the solution traces (T130, D050). The engine records each step's key and
 * numbers (`results.traces`); the step titles and explanations live in `web/locales`
 * under `trace.steps.<key>`, and the equations below are the same in every language.
 * Sources are listed under `trace.refs.<key>`.
 */
import type { Kind } from "@/units/units";

export type RowLabel = "component" | "iteration" | "stream" | "point" | "stage" | "reaction";

export interface StepInfo {
  equation: string;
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
  "column.partial_duties": { equation: "ΣF_in = ΣF_out;   Q_c = L_1 h_L,1 + D h_V,1 − V_2 h_V,2;   Q_r = Σ_out F h − Σ_in F h − Q_c", rows: "stream" },
};

const BY_UNIT: Record<string, Kind> = {
  K: "temperature", Pa: "pressure", "mol/s": "molar_flow", W: "power", "J/mol": "molar_energy", "m3/mol": "molar_volume",
  "J/mol/K": "molar_heat_capacity", "W/K": "ua", "W/m2/K": "htc", m: "length", m2: "area", m3: "volume", "m/s": "velocity",
  "kg/s": "mass_flow", kg: "mass", s: "time",
};
const BY_NAME: Record<string, Kind> = {
  lmtd: "temperature_difference", mean_temperature_difference: "temperature_difference", minimum_approach: "temperature_difference",
  pressure_increase: "pressure_difference", friction: "pressure_difference", elevation: "pressure_difference", fittings: "pressure_difference",
  diameter: "diameter", roughness: "roughness",
};

/** Display kind for a traced value, from its SI unit and name. */
export function traceKind(name: string, unit: string): Kind {
  if (BY_NAME[name]) return BY_NAME[name];
  if (unit === "K" && name.startsWith("approach_")) return "temperature_difference";
  if (unit === "Pa" && name.includes("drop")) return "pressure_difference";
  return BY_UNIT[unit] ?? "fraction";
}

/** Values without a unit that count something, shown without decimals when whole. */
export const COUNTS = new Set(["zones", "segments", "profile_points", "iterations", "stages", "feed_stage", "stage"]);
