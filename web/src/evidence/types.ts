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
