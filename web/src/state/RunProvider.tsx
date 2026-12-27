import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import type { EngineIssue } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet, StreamResult, Quantity, StudyVariable } from "@/opd/types";

export interface StudyResults {
  adjustments: { input: StudyVariable; output: StudyVariable; value: Quantity; observed: Quantity }[];
  formulas?: { id: string; value: Quantity }[];
  optimum?: {
    goal: "minimize" | "maximize"; evaluations: number; failed: number; active_constraints: number;
    variables: { input: StudyVariable; value: Quantity; at_bound: "lower" | "upper" | null }[];
    objective: { output: StudyVariable; value: number };
  };
  sensitivity?: {
    input: StudyVariable;
    outputs: StudyVariable[];
    rows: ({ input: Quantity; outputs: Quantity[] } | { input: Quantity; error: string })[];
  };
}
import { useFlowsheet } from "./FlowsheetProvider";

export interface RunResults {
  engine: string;
  engine_version: string;
  converged: boolean;
  timestamp?: string;
  streams: Record<string, StreamResult>;
  units: Record<string, Record<string, Quantity>>;
  /** Material and energy balance check (T146). */
  balance?: Balance;
  /** Values along a unit, e.g. per column stage (optional). */
  profiles?: Record<string, Profile>;
  study?: StudyResults;
  /** How the engine solved each unit, step by step (optional, T130). */
  traces?: Record<string, Trace>;
}

export interface Balance {
  overall: Record<string, Quantity>;
  components: Record<string, Record<string, Quantity>>;
  units: Record<string, Record<string, Quantity>>;
  /** Mass flow of each solid in and out (T159B2). */
  solid_components?: Record<string, Record<string, Quantity>>;
}

export interface TraceStep {
  key: string;
  values?: Record<string, Quantity>;
  table?: { columns: { name: string; unit: string }[]; rows: { label: string; values: number[] }[] };
  /** Lowest and highest number for which the source gives the equation, in the unit of the value (T1411). */
  limits?: Record<string, [number, number]>;
}

export interface Trace {
  references?: string[];
  steps: TraceStep[];
}

export interface Profile {
  axis: { name: string; unit: string; values: number[] };
  series: Record<string, { unit: string; values: number[] }>;
}

export type RunState =
  | { state: "idle" }
  | { state: "running" }
  | { state: "done"; converged: boolean; results: RunResults | null; issues: EngineIssue[]; ms: number; input: string; /** Steps that are not saved: of the streams (T1409) or, without results, of the solvers (T1408). */ traces?: Record<string, Trace> }
  | { state: "failed"; error: string };

/** Process data used to identify the input to a simulation run. */
export function runInput(doc: Flowsheet): string {
  const { results: _r, layout: _l, economics: _e, safety: _s, pid: _p, drawing: _d, subflowsheets: _b, ...rest } = doc;
  return JSON.stringify(rest);
}

export type RunOutcome = "solved" | "failed";

interface RunContextValue {
  run: RunState;
  /** True when the document changed since the last run. */
  stale: boolean;
  start: () => Promise<RunOutcome>;
}

const RunContext = createContext<RunContextValue | null>(null);

/** Runs the flowsheet in the engine and keeps the last result (DECISIONS.md D017). */
export function RunProvider({ children }: { children: ReactNode }) {
  const { doc } = useFlowsheet();
  const { client, status } = useEngine();
  const [run, setRun] = useState<RunState>({ state: "idle" });

  const start = useCallback(async (): Promise<RunOutcome> => {
    if (!client || status.state !== "ready") return "failed";
    const input = runInput(doc);
    setRun({ state: "running" });
    try {
      const { result, ms } = await client.simulate(doc);
      const results = result.converged ? (result.document.results as RunResults) : null;
      setRun({ state: "done", converged: result.converged, results, issues: result.issues, ms, input, traces: result.traces });
      return result.converged ? "solved" : "failed";
    } catch (error) {
      setRun({ state: "failed", error: String(error) });
      return "failed";
    }
  }, [client, status.state, doc]);

  const currentInput = useMemo(() => runInput(doc), [doc]);
  const stale = run.state === "done" && run.input !== currentInput;

  return <RunContext.Provider value={{ run, stale, start }}>{children}</RunContext.Provider>;
}

export function useRun() {
  const value = useContext(RunContext);
  if (!value) throw new Error("useRun must be used inside <RunProvider>");
  return value;
}
