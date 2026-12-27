import type { Calculation } from "@/engine/bootstrap";

/**
 * The calculation, step by step. Each step takes the comparison of the one before and returns a new one, `{ ok, comparison, issues }`.
 * A step without a `call` is not in the engine yet: the screen says so instead of showing numbers for it (T1373 to T1375).
 */
export interface Step { key: "sequences" | "screening" | "rigorous" | "cost" | "report"; call?: Calculation }

export const STEPS: readonly Step[] = [
  { key: "sequences", call: "distillation_sequences" },
  { key: "screening" },
  { key: "rigorous" },
  { key: "cost" },
  { key: "report" },
];
