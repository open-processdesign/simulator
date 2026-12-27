/** Answers of `opd_engine.evidence`; all temperatures in K. */
export type Origin = "data" | "user" | "estimate" | "missing" | "default";
export type Span = [low: number, high: number];

/** One correlation or pair parameter of a solved flowsheet (T1402). */
export interface OriginLine {
  kind: "property" | "pair" | "k_value" | "method"; name: string; components: string[]; names: string[]; enters: "balance" | "stream_table";
  origin: Origin; source: string; range: Span | null; used: Span | null; beyond: { below: number; above: number } | null;
  /** Of a property: [temperature, value]; of a pair: [name, value]. */
  values: [number | string, number | null][]; unit: string; above_critical: boolean; units: string[];
}
export interface OriginsAnswer { ok: boolean; lines: OriginLine[]; counts: Record<"lines" | "outside" | "estimate" | "missing" | "without_range", number> | null }

/** What a reader has to look at: extrapolated, estimated or missing. */
export const needsLook = (x: OriginLine) => x.beyond !== null || x.origin === "estimate" || x.origin === "missing";

/** Errors of one quantity with one method against one kind of evidence (T1403). */
export interface ErrorLine {
  group: string; quantity: string; method: string; evidence: Evidence; scale: "K" | "1" | "relative" | null; points: number;
  mean_absolute: number | null; root_mean_square: number | null; bias: number | null;
  largest: { error: number; case: string; label: { en: string; tr: string }; reference: number; value: number; unit: string } | null;
  without_value: number; near_zero: number; cases: string[];
}
export type Evidence = "experiment" | "standard" | "textbook" | "simulator";

export type Verdict = "covered" | "partly" | "none";
export type Difference =
  | { what: "method"; here: string[]; case: string[] } | { what: "parameters"; here: unknown[]; case: unknown[] }
  | { what: "temperature" | "pressure"; here: Span; case: Span } | { what: "composition"; component: string; name: string; here: Span; case: Span };
export interface CaseMatch {
  case: string; title: { en: string; tr: string }; evidence: Evidence; source: { text: string; url?: string; data?: string }; units: string[]; methods: string[];
  points: number; compared: string[]; differences: Difference[]; unknown: ("temperature" | "pressure" | "composition")[]; own: boolean;
}
/** A unit or a phase equilibrium of the flowsheet with the published cases that speak about it (T1401). */
export interface MatchItem {
  subject: "unit" | "equilibrium"; unit: string; label: string | null; type: string; phases: string[]; method: string; components: Record<string, string>;
  verdict: Verdict; cases: CaseMatch[]; without_case: string[]; other_methods: string[]; pairs: { pair: string[]; names: string[]; cases: string[] }[];
}
export interface MatchAnswer { ok: boolean; items: MatchItem[]; counts: Record<"unit" | "equilibrium", Record<Verdict, number>> | null }
/** Everything the evidence list needs beside the results themselves. */
export interface Evidences { items: MatchItem[]; counts: Record<"unit" | "equilibrium", Record<Verdict, number>>; lines: OriginLine[] }

/** One line of a file in `validation/releases/`, and a change between two of them (T1406). */
export type ReleaseLine = Pick<ErrorLine, "quantity" | "method" | "scale" | "points" | "mean_absolute" | "bias" | "without_value"> & { largest: number | null };
export type ChangeKind = "smaller" | "larger" | "other" | "same" | "new" | "lost" | "reference";
export interface ChangeLine {
  case: string; title: { en: string; tr: string }; group: string; evidence: Evidence; quantity: string; method: string; change: ChangeKind;
  before: ReleaseLine | null; after: ReleaseLine | null;
}
export interface ChangesAnswer { ok: boolean; counts: Record<ChangeKind, number>; lines: ChangeLine[] }
