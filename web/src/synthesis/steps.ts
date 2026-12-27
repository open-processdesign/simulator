import type { Calculation } from "@/engine/bootstrap";

/** The calculation, step by step. Each step takes the comparison of the one before and returns a new one, `{ ok, comparison, issues }`. */
export interface Step { key: "sequences" | "screening" | "rigorous" | "cost"; call: Calculation }

export const STEPS: readonly Step[] = [
  { key: "sequences", call: "distillation_sequences" },
  { key: "screening", call: "screen_sequences" },
  { key: "rigorous", call: "evaluate_sequences" },
  { key: "cost", call: "cost_sequences" },
];

/** Gives the verdicts and the report on what is known so far; it runs after every step (T1375). */
export const REPORT: Calculation = "sequence_report";

/** What the costs rest on, entered by the user: h/year, share of the capital per year, and the uncertainty as a share of the annual cost. */
export interface CostSettings { operating_hours: number; capital_charge: number; relative_uncertainty: number }
