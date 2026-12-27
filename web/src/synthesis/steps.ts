import type { Calculation } from "@/engine/bootstrap";

/**
 * The calculation, step by step. Each step takes the comparison of the one before and returns a new one, `{ ok, comparison, issues }`.
 * A step without a `call` is not in the engine yet: the screen says so instead of showing numbers for it (T1373, T1374).
 */
export interface Step { key: "sequences" | "screening" | "rigorous" | "cost"; call?: Calculation }

export const STEPS: readonly Step[] = [
  { key: "sequences", call: "distillation_sequences" },
  { key: "screening", call: "screen_sequences" },
  { key: "rigorous" },
  { key: "cost" },
];

/** Gives the verdicts and the report on what is known so far; it runs after every step (T1375). */
export const REPORT: Calculation = "sequence_report";
