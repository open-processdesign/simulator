import { createContext, useCallback, useContext, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { balanceLimits } from "./balanceLimits";
import { snapshot } from "./snapshot";
import { afterEdit, overlay, scopedMarks, type Base } from "./selected";
import { check } from "@/flowsheet/useIssues";
import type { ScopePlan, ScopeSelection, SelectedRequest } from "@/engine/protocol";
import type { RunSnapshot } from "./revisions";
import type { EngineIssue, EngineResult, SolveDiagnostics } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { stopSignal } from "@/engine/stopSignal";
import type { Flowsheet, StreamResult, Quantity, StudyVariable } from "@/opd/types";
import { fresh, freshness, runInput, type Freshness, type RunIdentity, type RunStatus } from "./runIdentity";
export { runInput } from "./runIdentity";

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
  | { state: "running"; stopping?: boolean }
  | { state: "cancelled"; diagnostics?: SolveDiagnostics }
  | Done
  | { state: "failed"; error: string };

type Done = { state: "done"; converged: boolean; results: RunResults | null; issues: EngineIssue[]; ms: number; preflight?: boolean; traces?: Record<string, Trace>; inletDetails?: EngineResult["inlet_details"]; diagnostics?: SolveDiagnostics };
export type Success = Done & { base?: Base; marks?: Freshness; results: RunResults; doc: Flowsheet; identity: RunIdentity };
type Attempt = { identity: RunIdentity; run: RunState };
type Pending = { identity: RunIdentity; release: () => void; stop?: () => void;
  record: (identity: RunIdentity, results?: RunResults, engineVersion?: string) => void };
type Repeat = { document: string; selection?: ScopeSelection; units?: string[] };
type InputCheck = { state: "checking" | "refused" } | { state: "checked"; issues: EngineIssue[] } | { state: "failed"; error: string };
const idle: RunState = { state: "idle" };

export type RunOutcome = "solved" | "failed" | "discarded";

export type ScopePreview = {
  plan?: ScopePlan | null;
  expansion?: string[];
  issues: EngineIssue[];
  selection: ScopeSelection;
  document: string;
  revision: number;
  attemptId: number;
};

interface RunContextValue {
  document: string;
  snapshot: ReturnType<typeof snapshot>;
  run: RunState;
  identity: RunIdentity | null;
  runStatus: RunStatus;
  stale: boolean;
  freshness: ReturnType<typeof freshness>;
  lastSuccess: Success | null;
  inputCheck: InputCheck | null;
  checkInputs: () => void;
  start: () => Promise<RunOutcome>;
  inspectScope: (selection: ScopeSelection) => Promise<ScopePreview | undefined>;
  startScope: (preview: ScopePreview) => Promise<RunOutcome>;
  cancel: () => void;
  canRestart: boolean;
  restart: () => Promise<RunOutcome>;
  clearResults: () => void;
}

const RunContext = createContext<RunContextValue | null>(null);

async function preflight(client: Parameters<typeof check>[0], doc: Flowsheet) {
  const issues = await check(client, doc);
  // An empty draft is legal while editing. A full run requires both.
  const missing = [
    !doc.components.length && ["no_components", "component"],
    !doc.units.length && ["no_units", "unit"],
  ].flatMap((item): EngineIssue[] => item ? [{
    severity: "error", code: item[0], message_key: "issues." + item[0],
    target: { kind: item[1], id: null }, params: {},
  }] : []);
  return [...missing.filter(({ code }) => !issues.some((issue) => issue.code === code)), ...issues];
}

/** Only the matching live request, document and revision can publish. */
export function RunProvider({ children, historyId, historyError }: {
  children: ReactNode; historyId?: string; historyError?: () => void;
}) {
  const { doc, generation } = useFlowsheet();
  const document = useId() + "/" + generation;
  const [session] = useState(() => crypto.getRandomValues(new Uint32Array(4)).join("-"));
  const { client, status, reserve, restartWorker } = useEngine();
  const input = useMemo(() => runInput(doc), [doc]);
  const latest = useRef({ document, input, doc, revision: 0 });
  const pending = useRef<Pending | null>(null);
  const repeat = useRef<Repeat | null>(null);
  const nextId = useRef(0);
  const checkId = useRef(0);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [success, setSuccess] = useState<Success | null>(null);
  const [inputCheck, setInputCheck] = useState<InputCheck | null>(null);

  const cancelled = useCallback(({ identity, record }: Pending, diagnostics?: SolveDiagnostics) => {
    const ended = { ...identity, state: "cancelled" as const, finishedAt: new Date().toISOString() };
    record(ended);
    setAttempt((current) => current?.identity === identity ? {
      identity: ended,
      run: { state: "cancelled", diagnostics: latest.current.revision === identity.revision ? diagnostics : undefined },
    } : current);
  }, []);
  const cancel = useCallback(() => {
    const active = pending.current;
    if (!active) return;
    pending.current = null;
    if (active.stop) active.stop();
    else {
      active.release();
      cancelled(active);
    }
  }, [cancelled]);

  useLayoutEffect(() => {
    const prior = latest.current;
    const changed = prior.document !== document || prior.input !== input;
    latest.current = { document, input, doc, revision: prior.revision + Number(changed) };
    if (changed) {
      cancel();
      checkId.current++;
      setInputCheck(null);
      if (prior.document !== document) setSuccess(null);
    }
  }, [document, input, doc, cancel]);
  useLayoutEffect(() => () => { cancel(); checkId.current++; }, [cancel]);

  const checkInputs = async () => {
    if (!client || status.state !== "ready") return;
    const id = ++checkId.current;
    setInputCheck({ state: "checking" });
    try {
      const issues = await preflight(client, latest.current.doc);
      if (id === checkId.current) setInputCheck({ state: "checked", issues });
    } catch (error) {
      if (id === checkId.current) setInputCheck({ state: "failed", error: String(error) });
    }
  };

  const lastSuccess = success?.identity.document === document ? success : null;
  const base = useMemo(() => {
    if (lastSuccess?.identity.scope === "full") {
      return { doc: lastSuccess.doc, results: lastSuccess.results,
        runId: lastSuccess.identity.id, inletDetails: lastSuccess.inletDetails };
    }
    return lastSuccess?.base;
  }, [lastSuccess]);
  const request = useCallback((selection: ScopeSelection): SelectedRequest => ({
    ...selection, prior: base && { ...base.doc, results: base.results }, inlet_details: base?.inletDetails,
  }), [base]);
  const inspectScope = useCallback(async (selection: ScopeSelection) => {
    const initial = latest.current;
    const attemptId = nextId.current;
    if (!client || initial.document !== document) return;
    const { result } = await client.simulate(initial.doc, { ...request(selection), preview: true });
    if (latest.current.document !== document || latest.current.revision !== initial.revision
      || nextId.current !== attemptId) return;
    const { plan, expansion, issues } = result;
    return { plan, expansion, issues, selection, document, revision: initial.revision, attemptId };
  }, [client, document, request]);
  const marks = useMemo(() => {
    if (!lastSuccess) return fresh;
    return lastSuccess.marks ? afterEdit(lastSuccess.marks, lastSuccess.doc, doc) : freshness(lastSuccess.doc, doc);
  }, [doc, lastSuccess]);
  const start = async (preview?: ScopePreview): Promise<RunOutcome> => {
    if (!client || status.state !== "ready" || pending.current) return "discarded";
    const initial = latest.current;
    const boundary = preview?.plan;
    if (preview && (!boundary || initial.document !== preview.document || initial.revision !== preview.revision
      || nextId.current !== preview.attemptId || preview.issues.some(issue => issue.severity === "error"))) return "discarded";
    const release = reserve(client);
    if (!release) return "discarded";
    const previous = lastSuccess?.identity;
    const previousScope = previous?.scope;
    const sources = previousScope && previousScope !== "full" ? {
      units: { ...previousScope.sources?.units, ...Object.fromEntries(previousScope.units.map(id => [id, previous.id])) },
      streams: { ...previousScope.sources?.streams, ...Object.fromEntries(previousScope.streams.map(id => [id, previous.id])) },
    } : undefined;
    const identity: RunIdentity = {
      id: ++nextId.current, document: initial.document, revision: initial.revision,
      scope: boundary ? { ...boundary, runId: base?.runId, sources } : "full", method: initial.doc.thermo.package, basis: "SI",
      startedAt: new Date().toISOString(), state: "running",
    };
    const started = performance.now();
    let recorded = false;
    const active: Pending = { identity, release, record: (ended, results, version) => {
      if (!historyId || recorded) return;
      recorded = true;
      const metadata: RunSnapshot = {
        request: ended.id, session, revision: ended.revision,
        scope: boundary ?? "full", method: ended.method, basis: ended.basis,
        startedAt: ended.startedAt, durationMs: performance.now() - started,
        status: ended.state, engineVersion: version || status.version,
      };
      void import("./revisions").then(({ keepRun }) => {
        if (!keepRun(historyId, initial.doc, ended.finishedAt!, metadata, results)) historyError?.();
      }, historyError);
    } };
    pending.current = active;
    repeat.current = { document: initial.document, selection: preview?.selection, units: boundary?.units };
    checkId.current++;
    setInputCheck(null);
    setAttempt({ identity, run: { state: "running" } });
    const valid = () => pending.current === active && latest.current.document === identity.document
      && latest.current.revision === identity.revision;
    const finish = (run: Done | { state: "failed"; error: string }, captured?: RunResults, version?: string): RunOutcome => {
      if (!valid()) return "discarded";
      pending.current = null;
      const results = run.state === "done" && run.converged ? run.results : null;
      const record: RunIdentity = { ...identity, finishedAt: new Date().toISOString(), state: results ? "succeeded" : "failed" };
      active.record(record, results ? captured : undefined, version);
      setAttempt({ identity: record, run });
      if (results && run.state === "done") setSuccess({ ...run, base: boundary ? base : undefined,
        marks: boundary ? scopedMarks(marks, boundary, initial.doc) : undefined, results, doc: initial.doc, identity: record });
      return results ? "solved" : "failed";
    };
    let signal: ReturnType<typeof stopSignal> | undefined;
    let watchdog: ReturnType<typeof setTimeout> | undefined;
    const endWorker = () => {
      restartWorker(client);
      cancelled(active);
      release();
    };
    try {
      const issues = boundary ? [] : await preflight(client, initial.doc);
      if (!valid()) return "discarded";
      if (issues.some((issue) => issue.severity === "error")) {
        return finish({ state: "done", converged: false, results: null, issues, ms: 0, preflight: true });
      }
      if (globalThis.crossOriginIsolated && typeof SharedArrayBuffer !== "undefined"
        && typeof URL.createObjectURL === "function") signal = stopSignal();
      active.stop = () => {
        if (!signal) {
          endWorker();
          return;
        }
        setAttempt({ identity, run: { state: "running", stopping: true } });
        signal.stop();
        watchdog = setTimeout(endWorker, 2000);
      };
      const scope = preview ? request(preview.selection) : undefined;
      const { result, ms } = await (signal ? client.simulate(initial.doc, scope, signal.url)
        : scope ? client.simulate(initial.doc, scope) : client.simulate(initial.doc));
      if (!valid() || result.cancelled) {
        if (pending.current === active) pending.current = null;
        cancelled(active, result.diagnostics);
        return "discarded";
      }
      let results = result.converged ? result.document.results as RunResults | undefined : undefined;
      if (result.converged && !results) return finish({ state: "failed", error: "Missing results in simulation response" }, undefined, result.engine_version);
      if (!boundary && results && !results.engine_version) results = { ...results, engine_version: result.engine_version };
      if (!boundary && results?.balance && result.balance_limits) {
        balanceLimits.set(results.balance, result.balance_limits);
      }
      const captured = results;
      if (results && boundary) results = overlay(lastSuccess?.results, results, boundary, result);
      return finish({ state: "done", converged: !!results, results: results ?? null, issues: result.issues, ms, traces: result.traces,
        inletDetails: boundary ? undefined : result.inlet_details, diagnostics: result.diagnostics }, captured, captured?.engine_version || result.engine_version);
    } catch (error) {
      if (!valid()) {
        cancelled(active);
        return "discarded";
      }
      return finish({ state: "failed", error: String(error) });
    } finally {
      clearTimeout(watchdog);
      signal?.stop();
      release();
    }
  };

  const restart = async () => {
    const previous = repeat.current;
    if (previous?.document !== document || !client || status.state !== "ready" || pending.current) return "discarded";
    if (!previous.selection) return start();
    const release = reserve(client);
    if (!release) return "discarded";
    const id = ++checkId.current;
    setInputCheck({ state: "checking" });
    try {
      const preview = await inspectScope(previous.selection);
      if (!preview || id !== checkId.current) return "discarded";
      if (!preview.plan || preview.issues.some(issue => issue.severity === "error")) {
        setInputCheck(preview.issues.length ? { state: "checked", issues: preview.issues } : { state: "refused" });
        return "failed";
      }
      if (preview.plan.units.length !== previous.units?.length
        || preview.plan.units.some(id => !previous.units?.includes(id))) {
        setInputCheck({ state: "refused" });
        return "failed";
      }
      release();
      return start(preview);
    } catch (error) {
      if (id !== checkId.current) return "discarded";
      setInputCheck({ state: "failed", error: String(error) });
      return "failed";
    } finally {
      release();
    }
  };
  const clearResults = () => {
    if (pending.current || (attempt?.run.state === "running" && attempt.run.stopping)) return;
    nextId.current++;
    checkId.current++;
    setAttempt(null);
    setSuccess(null);
    setInputCheck(null);
  };

  const current = attempt?.identity.document === document ? attempt : null;
  const runStatus = current?.identity.state === "succeeded" ? marks.status : current?.identity.state ?? "idle";
  const source = useMemo(() => snapshot(doc, current?.identity ?? null, current?.run ?? idle, lastSuccess, marks),
    [doc, current, lastSuccess, marks]);
  return <RunContext.Provider value={{
    document, snapshot: source,
    run: current?.run ?? idle, identity: current?.identity ?? null, runStatus, stale: !!lastSuccess && runStatus !== "solved",
    freshness: marks, lastSuccess, inputCheck, checkInputs, start: () => start(), inspectScope, startScope: start, cancel,
    canRestart: repeat.current?.document === document, restart, clearResults,
  }}>{children}</RunContext.Provider>;
}

export function useRun() {
  const value = useContext(RunContext);
  if (!value) throw new Error("useRun must be used inside <RunProvider>");
  return value;
}
