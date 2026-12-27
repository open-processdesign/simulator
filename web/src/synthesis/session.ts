/**
 * The comparison of each open process. It lives outside the page, because opening an alternative leaves the page:
 * the calculation goes on meanwhile, and its answer is there when the user comes back (T1376).
 */
import { useSyncExternalStore } from "react";
import i18n from "@/i18n";
import type { EngineIssue } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import type { Comparison, ComparisonAnswer } from "./comparison";
import { STEPS, type Step } from "./steps";

export interface Session {
  state: "idle" | "running" | "done" | "failed";
  /** The step that runs. */
  step?: Step["key"];
  /** Steps with an answer. */
  finished: Step["key"][];
  comparison?: Comparison;
  /** Names of the components when it was calculated. */
  names: Record<string, string>;
  issues: EngineIssue[];
  error?: string;
  stopping: boolean;
}

const IDLE: Session = { state: "idle", finished: [], names: {}, issues: [], stopping: false };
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

/** Runs the steps that the engine has. */
export async function compare(id: string, client: EngineClient, doc: unknown, request: unknown, names: Record<string, string>, steps = STEPS) {
  if (sessions.get(id)?.state === "running") return;
  let session: Session = { ...IDLE, state: "running", names };
  const update = (part: Partial<Session>) => { session = { ...session, stopping: sessions.get(id)?.stopping ?? false, ...part }; set(id, session); };
  update({ stopping: false });
  try {
    for (const { key, call } of steps) {
      if (!call) continue;
      // After an azeotrope or a second liquid only the report is left, which says why.
      if (session.comparison?.halted.length && key !== "report") continue;
      if (session.stopping && key !== "report") continue;
      update({ step: key });
      const answer = (key === "sequences" ? await client.calculate(call, doc, request)
        : await client.calculate(call, null, session.comparison)) as unknown as ComparisonAnswer;
      const issues = [...session.issues, ...answer.issues];
      if (!answer.ok || !answer.comparison) return update({ state: "done", step: undefined, issues, stopping: false });
      if (answer.comparison.origin !== "calculated") return update({ state: "failed", step: undefined, error: i18n.t("analysis.sequences.test_data"), stopping: false });
      update({ comparison: answer.comparison, issues, finished: [...session.finished, key] });
    }
    update({ state: "done", step: undefined, stopping: false });
  } catch (error) {
    update({ state: "failed", step: undefined, error: String(error), stopping: false });
  }
}
