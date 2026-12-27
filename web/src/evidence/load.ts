import { useEffect, useState } from "react";
import type { EngineClient } from "@/engine/client";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import type { Evidences, MatchAnswer, OriginsAnswer } from "./types";

const indexes = new WeakMap<EngineClient, Promise<unknown>>();
const answers = new WeakMap<RunResults, Promise<Evidences>>();

/** What the published cases cover; built once per engine, because the cases do not change while the app is open. */
function caseIndex(client: EngineClient) {
  let index = indexes.get(client);
  if (!index) {
    index = import("@/analysis/validationCases").then(({ CASES, exampleOf }) => client.calculate("evidence_index", null,
      { cases: CASES, examples: Object.fromEntries(CASES.filter((c) => c.example).map((c) => [c.example, exampleOf(c)])) }));
    index.catch(() => indexes.delete(client));
    indexes.set(client, index);
  }
  return index;
}

/** The evidence for one solution; the screen and the report ask for the same and get the same. */
export function loadEvidence(client: EngineClient, doc: Flowsheet, results: RunResults): Promise<Evidences> {
  let answer = answers.get(results);
  if (!answer) {
    const solved = { ...doc, results };
    answer = (async () => {
      const match = (await client.calculate("evidence_match", solved, await caseIndex(client))) as unknown as MatchAnswer;
      const origins = (await client.calculate("evidence_origins", solved, {})) as unknown as OriginsAnswer;
      if (!match.ok || !match.counts || !origins.ok) throw new Error("evidence_need_results");
      return { items: match.items, counts: match.counts, lines: origins.lines };
    })();
    answer.catch(() => answers.delete(results));
    answers.set(results, answer);
  }
  return answer;
}

export function useEvidence(doc: Flowsheet, results: RunResults) {
  const { client, status } = useEngine();
  const [state, setState] = useState<{ results: RunResults; evidence?: Evidences; error?: string } | null>(null);
  const ready = status.state === "ready";
  useEffect(() => {
    if (!client || !ready) return;
    let current = true;
    loadEvidence(client, doc, results).then((evidence) => { if (current) setState({ results, evidence }); },
      (error: unknown) => { if (current) setState({ results, error: String(error) }); });
    return () => { current = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `results` belongs to one state of the flowsheet
  }, [client, ready, results]);
  return state?.results === results ? state : null;
}
