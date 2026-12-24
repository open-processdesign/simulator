import { useEffect, useState } from "react";
import type { EngineIssue } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { RunResults } from "@/state/RunProvider";

export interface Finding { key: string; step: number; quantity: string }
export interface Explanation {
  diagnostics: { issue: EngineIssue; checks: string[] }[];
  units: Record<string, { findings: Finding[] }>;
}

/** What the engine says about a run: checks for each message and findings in the steps (T318). Null until it answers. */
export function useExplanation(issues: EngineIssue[], results: RunResults | null): Explanation | null {
  const { client, status } = useEngine();
  const [answer, setAnswer] = useState<{ of: unknown[]; value: Explanation } | null>(null);
  const ready = status.state === "ready";
  const nothing = issues.length === 0 && !results?.traces;
  useEffect(() => {
    if (!client || !ready || nothing) return;
    let current = true;
    const run = { converged: results !== null, issues, document: { results: results ? { traces: results.traces ?? {} } : {} } };
    client.calculate("explain", null, run)
      .then((value) => { if (current) setAnswer({ of: [issues, results], value: value as unknown as Explanation }); })
      .catch(() => { /* The messages and steps stand without it. */ });
    return () => { current = false; };
  }, [client, ready, nothing, issues, results]);
  return answer && answer.of[0] === issues && answer.of[1] === results ? answer.value : null;
}
