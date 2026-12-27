/**
 * The comparison of each open process. It lives outside the page, because opening an alternative leaves the page:
 * the calculation goes on meanwhile, and its answer is there when the user comes back (T1376).
 */
import { useSyncExternalStore } from "react";
import i18n from "@/i18n";
import type { EngineIssue } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { stopSignal } from "@/engine/stopSignal";
import type { SequenceReport } from "@/report/sequences";
import type { Comparison, ComparisonAnswer } from "./comparison";
import { REPORT, STEPS, type CostSettings, type Step } from "./steps";

export interface Session {
  state: "idle" | "running" | "done" | "failed";
  /** What runs: a step, or the search for better designs after them. */
  step?: Step["key"] | "search";
  /** Steps with an answer. */
  finished: Step["key"][];
  /** Sequences solved so far by the rigorous step, or flowsheets by the search. */
  progress?: { done: number; budget: number };
  comparison?: Comparison;
  /** Reasons and figures of `comparison`, for the texts. */
  report?: SequenceReport;
  /** With what its costs were calculated; a search goes on with the same. */
  settings?: CostSettings;
  issues: EngineIssue[];
  error?: string;
  stopping: boolean;
}

const IDLE: Session = { state: "idle", finished: [], issues: [], stopping: false };
const sessions = new Map<string, Session>();
const listeners = new Set<() => void>();
/** Reaches the search that runs. */
const signals = new Map<string, () => void>();

const get = (id: string) => sessions.get(id) ?? IDLE;
const set = (id: string, part: Partial<Session>) => { sessions.set(id, { ...get(id), ...part }); listeners.forEach((l) => l()); };
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };

export const useSession = (id: string) => useSyncExternalStore(subscribe, () => get(id));
export const clearSessions = () => { sessions.clear(); listeners.forEach((l) => l()); };

/** Ends a search after the flowsheet that it solves, and the comparison after the step that runs; what is known by then stays. */
export function stop(id: string) {
  if (get(id).state !== "running") return;
  set(id, { stopping: true });
  signals.get(id)?.();
}

class TestData extends Error {}

/** One call; undefined if the engine refused it. */
async function ask(id: string, call: Promise<unknown>) {
  const answer = await call as ComparisonAnswer;
  if (answer.issues.length) set(id, { issues: [...get(id).issues, ...answer.issues] });
  if (!answer.ok || !answer.comparison) return undefined;
  if (answer.comparison.origin !== "calculated") throw new TestData();
  return answer as ComparisonAnswer & { comparison: Comparison };
}

/** Runs `work` as the calculation of this process; whatever happens, it ends in a state that can be shown. */
async function working(id: string, start: Partial<Session>, work: () => Promise<void>) {
  set(id, { ...start, state: "running", stopping: false, issues: [], error: undefined, progress: undefined });
  try {
    await work();
    set(id, { state: "done" });
  } catch (error) {
    set(id, { state: "failed", error: error instanceof TestData ? i18n.t("analysis.sequences.test_data") : String(error) });
  }
  set(id, { step: undefined, stopping: false, progress: undefined });
}

/** Calculates one step and the report on what is known by then. False if there is nothing to go on with. */
async function calculate(id: string, client: EngineClient, call: Promise<unknown>): Promise<boolean> {
  const answer = await ask(id, call);
  const judged = answer && await ask(id, client.calculate(REPORT, null, answer.comparison));
  if (judged) set(id, { comparison: judged.comparison, report: judged.report });
  return !!judged;
}

export async function compare(id: string, client: EngineClient, doc: unknown, request: unknown, settings: CostSettings) {
  if (get(id).state === "running") return;
  await working(id, { comparison: undefined, report: undefined, finished: [], settings }, async () => {
    for (const { key, call } of STEPS) {
      const { comparison, stopping, finished } = get(id);
      // Nothing is calculated after an azeotrope or a second liquid; the report already says why.
      if (stopping || comparison?.halted.length) return;
      set(id, { step: key });
      if (key === "rigorous") {
        // One sequence takes up to minutes, so each is shown as soon as it is solved, and Stop acts between them.
        const solvable = comparison!.candidates.filter((c) => c.validation === "ternary").map((c) => c.id);
        for (const [done, candidate] of (solvable.length ? solvable : [undefined]).entries()) {
          if (get(id).stopping) return;
          if (candidate) set(id, { progress: { done, budget: solvable.length } });
          if (!await calculate(id, client, client.calculate(call, get(id).comparison, { candidate }))) return;
        }
      } else {
        const answer = key === "sequences" ? client.calculate(call, doc, request)
          : key === "cost" ? client.calculate(call, comparison, { ...settings, budget: 0 }) : client.calculate(call, null, comparison);
        if (!await calculate(id, client, answer)) return;
      }
      set(id, { finished: [...finished, key], progress: undefined });
    }
  });
}

/** Looks for cheaper designs around the present ones with at most `budget` further solutions of a flowsheet. Again, it goes on from the best so far. */
export async function improve(id: string, client: EngineClient, budget: number) {
  const { state, comparison, settings } = get(id);
  if (state === "running" || !comparison || !settings) return;
  const signal = stopSignal();
  signals.set(id, signal.stop);
  await working(id, { step: "search" }, async () => {
    set(id, { progress: { done: 0, budget } });
    await calculate(id, client, client.calculate("cost_sequences", comparison, { ...settings, budget },
      ({ step }) => set(id, { progress: { done: step + 1, budget } }), signal.url));
  });
  signals.delete(id);
  signal.stop();
}
