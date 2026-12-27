/**
 * The comparison of each open process. It lives outside the page, because opening an alternative leaves the page:
 * the calculation goes on meanwhile, and its answer is there when the user comes back (T1376).
 */
import { useSyncExternalStore } from "react";
import i18n from "@/i18n";
import type { Calculation, EngineIssue } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import type { Comparison, ComparisonAnswer } from "./comparison";
import type { SequenceReport } from "@/report/sequences";
import { REPORT, STEPS, type Step } from "./steps";

export interface Session {
  state: "idle" | "running" | "done" | "failed";
  /** The step that runs. */
  step?: Step["key"];
  /** Steps with an answer. */
  finished: Step["key"][];
  comparison?: Comparison;
  /** Reasons and figures of `comparison`, for the texts. */
  report?: SequenceReport;
  issues: EngineIssue[];
  error?: string;
  stopping: boolean;
}

const IDLE: Session = { state: "idle", finished: [], issues: [], stopping: false };
const sessions = new Map<string, Session>();
const listeners = new Set<() => void>();

const set = (id: string, session: Session) => { sessions.set(id, session); listeners.forEach((l) => l()); };
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };

export const useSession = (id: string) => useSyncExternalStore(subscribe, () => sessions.get(id) ?? IDLE);
export const clearSessions = () => { sessions.clear(); listeners.forEach((l) => l()); };

/** Ends after the step that runs; what is known by then stays. */
export function stop(id: string) {
  const session = sessions.get(id);
  if (session?.state === "running") set(id, { ...session, stopping: true });
}

/** Runs the steps that the engine has, each followed by the report on what is known by then. */
export async function compare(id: string, client: EngineClient, doc: unknown, request: unknown, steps = STEPS) {
  if (sessions.get(id)?.state === "running") return;
  let session: Session = { ...IDLE, state: "running" };
  const update = (part: Partial<Session>) => { session = { ...session, stopping: sessions.get(id)?.stopping ?? false, ...part }; set(id, session); };
  /** One call; undefined if the engine refused it, which ends the comparison. */
  const ask = async (call: Calculation, ...input: [unknown, unknown]) => {
    const answer = await client.calculate(call, ...input) as unknown as ComparisonAnswer;
    update({ issues: [...session.issues, ...answer.issues] });
    if (!answer.ok || !answer.comparison) return undefined;
    if (answer.comparison.origin !== "calculated") throw new TestData();
    return answer as ComparisonAnswer & { comparison: Comparison };
  };
  update({ stopping: false });
  try {
    for (const { key, call } of steps) {
      if (!call) continue;
      // Nothing is calculated after an azeotrope or a second liquid; the report already says why.
      if (session.comparison?.halted.length || session.stopping) break;
      update({ step: key });
      const answer = key === "sequences" ? await ask(call, doc, request) : await ask(call, null, session.comparison);
      const judged = answer && await ask(REPORT, null, answer.comparison);
      if (!judged) break;
      update({ comparison: judged.comparison, report: judged.report, finished: [...session.finished, key] });
    }
    update({ state: "done", step: undefined, stopping: false });
  } catch (error) {
    update({ state: "failed", step: undefined, stopping: false, error: error instanceof TestData ? i18n.t("analysis.sequences.test_data") : String(error) });
  }
}

class TestData extends Error {}
