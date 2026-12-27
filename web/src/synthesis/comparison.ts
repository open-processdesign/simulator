/**
 * The data that the parts of the sequence prototype exchange, as the app reads them (T1376).
 * Source of truth: engine/opd_engine/synthesis/contract.py. All quantities are SI, money is in the currency of the basis.
 */
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet, StreamState } from "@/opd/types";

export interface Source { kind: "calculation" | "input" | "literature"; ref: string; unit?: string; stream?: string }
export interface Figure { quantity: string; value: number; unit: string; source: Source }
/** Why something was kept, left out, failed or decided: a code, names, and the numbers behind it. */
export interface Reason { code: string; params: Record<string, string | string[]>; figures: Figure[] }

export interface Target { component: string; purity: number; recovery: number }
export interface Problem {
  components: string[]; feed: StreamState; targets: Target[]; pressure: number; reflux_ratio_factor: number;
}

export interface SequenceColumn { unit: string; distillate: string[]; bottoms: string[] }
export interface Product { component: string; stream: string; purity: Figure; recovery: Figure }

export interface Candidate {
  id: string;
  /** The splits in the order of the units, e.g. "A/BC, B/C"; A is the lightest component. */
  structure: string;
  columns: SequenceColumn[];
  /** Component → its product stream, in both documents. */
  products: Record<string, string>;
  /** An ordinary flowsheet with shortcut columns. */
  document: Flowsheet;
  validation: "ternary" | "not_validated";
  screening: { status: "not_run" | "kept" | "eliminated"; reasons: Reason[]; figures: Figure[] };
  rigorous: {
    status: "not_run" | "solved" | "not_converged" | "infeasible" | "not_solved"; reasons: Reason[]; figures: Figure[]; products: Product[];
    /** The flowsheet with rigorous columns that gave the numbers. */
    document?: Flowsheet;
  };
  cost: {
    status: "not_run" | "costed" | "incomplete" | "not_costed"; reasons: Reason[]; figures: Figure[];
    annual_cost?: Figure; uncertainty?: Figure;
  };
  verdict: { status: "pending" | "accepted" | "rejected" | "undecided"; reasons: Reason[] };
}

export interface Basis {
  currency: string; cost_year: number; cost_index: Figure; operating_hours: Figure; capital_charge: Figure; utility_prices: Figure[];
}
export interface Search { budget: number; used: number; stopped: "finished" | "budget" | "user" }

export interface Comparison {
  version: "0.1";
  /** `fixture` marks invented test data, which the app never shows as a result. */
  origin: "calculated" | "fixture";
  problem: Problem;
  candidates: Candidate[];
  /** Azeotropes and second liquids: nothing after them is run. */
  halted: Reason[];
  basis?: Basis;
  search?: Search;
}

/** Answer of every step. */
export interface ComparisonAnswer { ok: boolean; comparison: Comparison | null; issues: EngineIssue[] }

const VERDICTS = ["accepted", "undecided", "pending", "rejected"];
const last = Number.POSITIVE_INFINITY;

/** Best first: by verdict, then what the screening kept, then the cost; otherwise in the order they were generated. */
export function ranked(candidates: Candidate[]): Candidate[] {
  const key = (c: Candidate) => [VERDICTS.indexOf(c.verdict.status), c.screening.status === "eliminated" ? 1 : 0, c.cost.annual_cost?.value ?? last];
  return candidates.map((c, k) => ({ c, key: [...key(c), k] }))
    .sort((a, b) => { const j = a.key.findIndex((v, i) => v !== b.key[i]); return j < 0 ? 0 : a.key[j] - b.key[j]; })
    .map(({ c }) => c);
}

/** The flowsheet behind the numbers of a candidate: the rigorous one once there is one. Results stay behind; the user's own run gives them. */
export function flowsheetOf(candidate: Candidate, shortcut = false): Flowsheet {
  const { results: _results, ...document } = (!shortcut && candidate.rigorous.document) || candidate.document;
  return document;
}
