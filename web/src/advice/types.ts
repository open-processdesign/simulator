import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";

export interface Value { value: number; unit: string }
export interface Texts { en: string; tr: string }

export interface Rule {
  id: string; group: string; limits: Record<string, Value>; reason: Texts; drawback: Texts; range: Texts; own: Texts | null;
  sources: { text: string; url: string }[]; check: string;
}
/** A place where a rule speaks. The values and the estimate come from the present solution; nothing was solved again. */
export interface Advice {
  id: string; rule: string; units: string[]; about: string | null; check: string;
  change: { op: string; name?: string; value?: Value | number }[]; values: Record<string, Value>; estimate: Record<string, Value>;
}
export interface Found { advice: Advice[]; rules: Rule[] }

export type Outcome = "better" | "running_cost_lower" | "simpler" | "faster" | "closes" | "trade_off" | "matters" | "cost_unknown" | "does_not_matter" | "still_open" | "no_gain" | "product_lost" | "not_solved";
export const FIGURES = ["heating", "cooling", "power", "running_cost", "co2", "capital", "annual_cost"] as const;
export type FigureName = (typeof FIGURES)[number];
export interface Compared { before: number; after: number; difference: number | null; unit: string }

/** The answer of the check of an advice: the flowsheet before and after the change, both solved (D908, D912). */
export interface Tried {
  ok: boolean; issues: EngineIssue[]; outcome: Outcome | null; figures: Partial<Record<FigureName, Compared>>; payback: number | null; document: Flowsheet | null;
  products: { product: string; component: string; flow: { before: number; after: number }; fraction: { before: number; after: number }; kept: boolean }[];
  missing?: { utilities: string[]; equipment: string[] };
  economics?: { discount_rate: number; operating_years: number; assumed: boolean } | null;
  facts?: {
    passes?: Record<string, number | null>; open?: string[]; moved?: Record<string, number>; largest?: string;
    lost?: Record<string, Value>; break_even?: Value | null;
  };
}
