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
