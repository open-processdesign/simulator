import type { AnalysisResult, PartialResult, BinaryParameterRow, OwnComponentRow, Calculation, EngineIssue, EngineResult, Timing } from "./bootstrap";

/** Messages from the page to the engine worker. */
export type ScopeSelection = { unit_ids: string[]; direction?: "selected" | "upstream" | "downstream" };
export type ScopePlan = {
  units: string[];
  inlets: { stream: string; source: string; kind: "feed" | "full" }[];
  outlets: string[];
  streams: string[];
  recycles: string[];
};
export type SelectedRequest = ScopeSelection & { prior?: unknown; inlet_details?: Record<string, unknown>; preview?: boolean };
export type WorkerRequest =
  | { id: number; type: "simulate"; doc: unknown; scope?: SelectedRequest; stop?: string }
  | { id: number; type: "binary_parameters"; doc: unknown }
  | { id: number; type: "component_properties"; doc: unknown }
  | { id: number; type: "validate"; doc: unknown }
  | { id: number; type: "calculate"; name: Calculation; doc: unknown; request: unknown; /** An address that stops answering when the user presses Stop (`stopSignal.ts`). */ stop?: string };

/** Messages from the engine worker to the page. */
export type WorkerResponse =
  | { type: "progress"; step: string }
  | { type: "ready"; version: string; timings: Timing[] }
  /** The engine is kept on this device for use without a network. */
  | { type: "kept" }
  | { type: "failed"; error: string }
  | { id: number; type: "result"; result: EngineResult; ms: number }
  | { id: number; type: "binary_parameters"; rows: BinaryParameterRow[] }
  | { id: number; type: "component_properties"; rows: OwnComponentRow[] }
  | { id: number; type: "validate"; issues: EngineIssue[] }
  | { id: number; type: "calculate"; result: AnalysisResult }
  /** Rows of a calculation that is still running (T239). */
  | { id: number; type: "partial"; partial: PartialResult }
  | { id: number; type: "error"; error: string };
