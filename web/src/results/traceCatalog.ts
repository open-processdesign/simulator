/**
 * Equations for the solution traces (T130, D050). The engine records each step's key and
 * numbers (`results.traces`); the step titles and explanations live in `web/locales`
 * under `trace.steps.<key>`, and the equations below are the same in every language.
 * Sources are listed under `trace.refs.<key>`.
 */
export type RowLabel = "component" | "iteration" | "stream";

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
};

/** Display kind for a traced value, from its SI unit and name. */
export function traceKind(name: string, unit: string): string {
  if (unit === "K") return "temperature";
  if (unit === "Pa") return name.includes("drop") ? "pressure_difference" : "pressure";
  if (unit === "mol/s") return "molar_flow";
  if (unit === "W") return "power";
  if (unit === "J/mol") return "molar_energy";
  return "fraction";
}
