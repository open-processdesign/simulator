/** Safety records of a document (T264–T270, D200): what the user enters; `opd_engine` checks it. */
import type { Flowsheet } from "@/opd/types";

export interface NodeRef { kind: "stream" | "unit"; id: string }
export interface Rating { severity: string; likelihood: string }
export interface HazopAction {
  id: string; text: string; responsible: string; due_date: string; status: "open" | "done"; completion_date?: string | null;
}
export interface HazopRow {
  id: string; node: NodeRef; parameter: string; guide_word: string;
  causes: string; consequences: string; safeguards: string;
  status: "open" | "reviewed" | "closed"; reviewer: string; review_date: string | null;
  actions: HazopAction[]; risk_rating: { before?: Rating | null; after?: Rating | null } | null;
}
export interface Level { id: string; label: string }
export interface RiskMatrix {
  /** Set until the user changes the matrix. */
  example?: boolean;
  severity: Level[]; likelihood: Level[]; classes: Level[];
  /** One row per severity, one class ID per likelihood. */
  cells: string[][];
}
export interface HazopSheet { rows: HazopRow[]; risk_matrix?: RiskMatrix; highest_tolerable_class?: string }

export const LIMITS = ["design_min", "low_low", "low", "normal_low", "normal_high", "high", "high_high", "design_max"] as const;
export const ALARMS = ["low_low", "low", "high", "high_high"] as const;
export type LimitName = (typeof LIMITS)[number];
export type AlarmName = (typeof ALARMS)[number];
export interface AlarmSetting {
  value: number; priority?: string; cause?: string; consequence?: string; operator_action?: string; response_time?: number; deadband?: number;
}
export type AlarmLimits = Partial<Record<Exclude<LimitName, AlarmName>, number>> & Partial<Record<AlarmName, AlarmSetting>>;
export interface AlarmRow { node: NodeRef; variable: string; unit: string; limits: AlarmLimits }

/** A safety data sheet of a supplier (T261); the engine wants either a web address or a file name. */
export interface SheetRow { cas: string; supplier: string; product_name: string; language: string; jurisdiction: string; version: string; revision_date: string; url?: string; file_name?: string }
/** One hazard class of a substance as a source states it (T262). */
export interface HazardRow { cas: string; jurisdiction: string; hazard_class: string; category: string; h_code: string; pictogram: string | null; signal_word: string | null; source: string; date: string }
/** What a source says about two components together (T263). */
export interface PairRow {
  kind: "component"; pair: [string, string]; result: "incompatible" | "caution" | "no reaction expected"; hazard_text: string;
  evidence: { source: string; date: string }; review: { status: "reviewed" | "unreviewed"; name: string | null; date: string | null };
}
export interface ChemicalRecords { sheets?: SheetRow[]; max_age_days?: number; hazards?: HazardRow[]; pairs?: PairRow[] }

export const MATERIAL_PARTS = ["shell", "tube", "internals", "gasket", "piping"] as const;
export const MATERIAL_STATUS = ["proposed", "checked", "approved"] as const;
/** The material of one part of a unit or of a pipe (T284). Numbers are SI and pressure is absolute; those not entered yet are missing. */
export interface MaterialRow {
  node: NodeRef; part: (typeof MATERIAL_PARTS)[number]; material: string; grade: string; lining_or_coating?: string;
  corrosion_allowance?: number; design_temperature?: number; design_pressure?: number;
  reference: { document: string; edition: string; clause: string; page: string };
  status: (typeof MATERIAL_STATUS)[number]; name?: string; date?: string | null;
}

export interface SafetyRecord {
  hazop?: HazopSheet;
  alarms?: { rows: AlarmRow[] };
  /** Requests of the relief valve and storage tank tools, sized again for the report. */
  sizing?: Record<string, unknown>[];
  chemicals?: ChemicalRecords;
  materials?: MaterialRow[];
  assumptions?: string[];
  documents?: string[];
  reviewers?: string[];
  approver?: { name?: string; date?: string };
}

const list = <T,>(value: T[] | undefined): T[] => (Array.isArray(value) ? value : []);

/** The record of a document with every list present, also for files written by hand. */
export function safetyOf(doc: Flowsheet) {
  const record = doc.safety ?? {};
  return {
    hazop: { ...record.hazop, rows: list(record.hazop?.rows) } as HazopSheet,
    alarms: list(record.alarms?.rows),
    sizing: list(record.sizing),
    assumptions: list(record.assumptions),
    documents: list(record.documents),
    reviewers: list(record.reviewers),
    approver: record.approver ?? {},
  };
}

/** The chemical records of a document with every list present. */
export function chemicalsOf(doc: Flowsheet) {
  const c = doc.safety?.chemicals ?? {};
  return { sheets: list(c.sheets), max_age_days: c.max_age_days ?? 3 * 365, hazards: list(c.hazards), pairs: list(c.pairs) };
}

/** The request of `safety_report`: only the parts that hold something, so that the others read as not supplied. */
export function reportRequest(doc: Flowsheet, today: string): Record<string, unknown> {
  const { hazop, alarms, sizing, approver, ...notes } = safetyOf(doc);
  return {
    ...notes,
    approver: { name: approver.name ?? "", date: approver.date || null },
    ...(hazop.rows.length ? { hazop: { ...hazop, as_of: today } } : {}),
    ...(alarms.length ? { alarms: { rows: alarms } } : {}),
    ...(sizing.length ? { safety: sizing } : {}),
  };
}

/** The local date as YYYY-MM-DD. */
export function isoToday(now = new Date()): string {
  return [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"), String(now.getDate()).padStart(2, "0")].join("-");
}

/** A rank-sum matrix of the given size; labels of an earlier matrix are kept. Same rule as `example_risk_matrix` of the engine. */
export function rankMatrix(severity: number, likelihood: number, classes: number, old?: RiskMatrix): RiskMatrix {
  const levels = (prefix: string, count: number, before?: Level[]) =>
    Array.from({ length: count }, (_, k) => before?.[k] ?? { id: `${prefix}${k + 1}`, label: `${prefix}${k + 1}` });
  const ranks = levels("C", classes, old?.classes);
  return {
    ...(old && !old.example ? {} : { example: true }),
    severity: levels("S", severity, old?.severity),
    likelihood: levels("L", likelihood, old?.likelihood),
    classes: ranks,
    cells: Array.from({ length: severity }, (_, i) => Array.from({ length: likelihood }, (_, j) => ranks[Math.floor(((i + j) * classes) / (severity + likelihood - 1))].id)),
  };
}

export function riskClass(matrix: RiskMatrix | undefined, rating: Rating | null | undefined): Level | undefined {
  if (!matrix || !rating) return undefined;
  const i = matrix.severity.findIndex((s) => s.id === rating.severity), j = matrix.likelihood.findIndex((l) => l.id === rating.likelihood);
  return matrix.classes.find((c) => c.id === matrix.cells[i]?.[j]);
}

/** Rows without the ratings that a changed matrix no longer has. */
export function dropLostRatings(rows: HazopRow[], matrix: RiskMatrix): HazopRow[] {
  const valid = (r?: Rating | null) => (r && riskClass(matrix, r) ? r : null);
  return rows.map((row) => (row.risk_rating ? { ...row, risk_rating: { before: valid(row.risk_rating.before), after: valid(row.risk_rating.after) } } : row));
}
