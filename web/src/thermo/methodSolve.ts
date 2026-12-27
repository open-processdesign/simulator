/**
 * The whole flowsheet solved with several property methods, on copies (T1418). It lives outside the page, so that it goes on
 * while the user looks at something else and the answers are there when he comes back. An input that was solved is not solved again.
 */
import { useSyncExternalStore } from "react";
import type { EngineIssue } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import type { Flowsheet, Thermo, ThermoPackage } from "@/opd/types";
import { runInput, type RunResults } from "@/state/RunProvider";

export interface MethodSolution {
  method: ThermoPackage;
  /** What was solved: the flowsheet with this method, without results. */
  input: string;
  thermo: Thermo;
  /** Only of a converged solution. */
  results?: RunResults;
  issues: EngineIssue[];
  /** The engine itself stopped with this message. */
  error?: string;
  /** Milliseconds; absent for the results that the flowsheet had already. */
  ms?: number;
}

export interface MethodSolutions {
  state: "idle" | "running" | "done" | "failed";
  /** The flowsheet without its method; another one makes the solutions old. */
  process?: string;
  running?: ThermoPackage;
  asked: ThermoPackage[];
  solutions: MethodSolution[];
  issues: EngineIssue[];
  error?: string;
  stopping: boolean;
}

const IDLE: MethodSolutions = { state: "idle", asked: [], solutions: [], issues: [], stopping: false };
const sessions = new Map<string, MethodSolutions>();
/** Every solution of the open process, also of methods that are not shown now. */
const kept = new Map<string, MethodSolution[]>();
const listeners = new Set<() => void>();
const set = (id: string, session: MethodSolutions) => { sessions.set(id, session); listeners.forEach((l) => l()); };
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };

export const useMethodSolutions = (id: string) => useSyncExternalStore(subscribe, () => sessions.get(id) ?? IDLE);
export const clearMethodSolutions = () => { sessions.clear(); kept.clear(); listeners.forEach((l) => l()); };

/** Everything that the solution depends on but the choice of the method. */
export const processOf = (doc: Flowsheet) => runInput({ ...doc, thermo: { ...doc.thermo, package: "IDEAL" } });

/** Ends after the method that runs; what is solved by then stays. */
export function stopSolving(id: string) {
  const session = sessions.get(id);
  if (session?.state === "running") set(id, { ...session, stopping: true });
}

/** `own`: the results of the last run, if they belong to this flowsheet as it stands. */
export async function solveMethods(id: string, client: EngineClient, doc: Flowsheet, methods: ThermoPackage[], own: RunResults | null) {
  if (sessions.get(id)?.state === "running") return;
  const process = processOf(doc);
  if (sessions.get(id)?.process !== process) kept.delete(id);
  // The flowsheet's own method comes first: the others are compared with it.
  const asked = [...methods].sort((a, b) => Number(b === doc.thermo.package) - Number(a === doc.thermo.package));
  let session: MethodSolutions = { ...IDLE, state: "running", process, asked };
  const update = (part: Partial<MethodSolutions>) => { session = { ...session, stopping: sessions.get(id)?.stopping ?? false, ...part }; set(id, session); };
  update({ stopping: false });
  try {
    const answer = await client.calculate("method_variants", doc, { methods: asked }) as unknown as { ok: boolean; issues: EngineIssue[]; methods: { method: ThermoPackage; thermo: Thermo }[] };
    if (!answer.ok) return update({ state: "failed", issues: answer.issues });
    for (const { method, thermo } of answer.methods) {
      if (session.stopping) break;
      const copy = { ...doc, results: undefined, thermo }, input = runInput(copy as Flowsheet);
      let solution = kept.get(id)?.find((s) => s.method === method && s.input === input);
      if (!solution && own?.converged && input === runInput(doc)) solution = { method, input, thermo, results: own, issues: [] };
      if (!solution) {
        update({ running: method });
        try {
          const { result, ms } = await client.simulate({ ...copy, results: null });
          solution = { method, input, thermo, ms, issues: result.issues, results: result.converged ? result.document.results as unknown as RunResults : undefined };
        } catch (error) {
          solution = { method, input, thermo, issues: [], error: String(error) };
        }
      }
      // A solution that broke off is asked for again; one that did not converge would not converge the next time either.
      if (!solution.error) kept.set(id, [...(kept.get(id) ?? []).filter((s) => s !== solution), solution]);
      update({ running: undefined, solutions: [...session.solutions, solution] });
    }
    update({ state: "done", running: undefined, stopping: false });
  } catch (error) {
    update({ state: "failed", running: undefined, stopping: false, error: String(error) });
  }
}

/** Differences of one unit that was solved with the other method and the same inlets (`methods/difference.py`). */
export interface UnitDifference {
  unit: string; type: string; status: "same" | "differs" | "failed" | "not_compared"; why: ("flow" | "temperature" | "vapor_fraction" | "heat")[]; loop: boolean;
  flow?: number; temperature?: { value: number; stream: string | null }; vapor_fraction?: { value: number; stream: string | null };
  heat?: { name: string; first: number; second: number } | null; issue?: EngineIssue;
}
export interface MethodDifference {
  ok: boolean; issues: EngineIssue[]; units: UnitDifference[]; first: string | null; failed: string[];
  thresholds: { flow: number; temperature: number; vapor_fraction: number; heat: number; heat_floor: number };
}

export interface CostRequest { operating_hours: number; capital_charge: number; cepci: number }
/** Sizes, utilities and annual cost with the results of one method (`methods/cost.py`). */
export interface MethodCost {
  ok: boolean; issues: EngineIssue[]; complete: boolean; missing: string[];
  basis: { operating_hours: number; capital_charge: number; cepci: number; currency: string; prices: Record<string, number> } | null;
  equipment: { unit: string; equipment: string; items: number; size: { value: number; unit: string }; bare_module_cost: { value: number; unit: string } }[];
  loads: { id: string; unit: string; result: string; duty: { value: number }; utility: string | null; annual_cost?: { value: number } }[];
  totals: Partial<Record<"capital" | "utilities" | "annual", { value: number; unit: string }>>;
}

/** One result under every method, and whether it changes with them (`methods/decisions.py`). */
export interface DecisionRow {
  quantity: "annual" | "capital" | "utilities" | "purity" | "phase" | "stages" | "size" | "duty"; name: string; stream?: string; unit?: string; component?: string; measure?: string;
  values: Partial<Record<ThermoPackage, number | string | null>>; spread: number | null; changes: boolean;
}
export interface MethodDecisions {
  ok: boolean; issues: EngineIssue[]; methods: ThermoPackage[]; unsolved: ThermoPackage[]; rows: DecisionRow[]; changes: number;
  thresholds: Record<Exclude<DecisionRow["quantity"], "phase">, number>;
}
