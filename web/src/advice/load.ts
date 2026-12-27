import { useEffect, useSyncExternalStore } from "react";
import type { EngineClient } from "@/engine/client";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import type { Advice, Found, Tried } from "./types";

/** What is known about one solution. It belongs to the results, not to the page, so that leaving the page loses nothing and the report shows the same. */
export interface Book { found?: Found; error?: string; running?: string; tried: Record<string, Tried>; failed: Record<string, string> }

const EMPTY: Book = { tried: {}, failed: {} };
const books = new WeakMap<RunResults, Book>();
const asked = new WeakMap<RunResults, Promise<Found>>();
const listeners = new Set<() => void>();
const subscribe = (listener: () => void) => { listeners.add(listener); return () => void listeners.delete(listener); };
const write = (results: RunResults, change: Partial<Book>) => {
  books.set(results, { ...bookOf(results), ...change });
  listeners.forEach((l) => l());
};
export const bookOf = (results: RunResults) => books.get(results) ?? EMPTY;

export function loadAdvice(client: EngineClient, doc: Flowsheet, results: RunResults): Promise<Found> {
  let answer = asked.get(results);
  if (!answer) {
    answer = (async () => {
      const { rules } = (await client.calculate("advice_rules", null, {})) as unknown as Found;
      const { advice } = (await client.calculate("advise", { ...doc, results }, {})) as unknown as Found;
      return { advice, rules };
    })();
    answer.then((found) => write(results, { found, error: undefined }), (error: unknown) => { asked.delete(results); write(results, { error: String(error) }); });
    asked.set(results, answer);
  }
  return answer;
}

/** Solves the changed copy of one advice; one at a time, because the engine does one thing at a time. */
export async function tryAdvice(client: EngineClient, doc: Flowsheet, results: RunResults, advice: Advice) {
  if (bookOf(results).running) return;
  const { [advice.id]: _old, ...failed } = bookOf(results).failed;
  write(results, { running: advice.id, failed });
  try {
    const answer = (await client.calculate("try_advice", { ...doc, results }, { change: advice.change, check: advice.check })) as unknown as Tried;
    write(results, { running: undefined, tried: { ...bookOf(results).tried, [advice.id]: answer } });
  } catch (error) {
    write(results, { running: undefined, failed: { ...bookOf(results).failed, [advice.id]: String(error) } });
  }
}

export function useAdvice(doc: Flowsheet, results: RunResults) {
  const { client, status } = useEngine();
  const book = useSyncExternalStore(subscribe, () => bookOf(results));
  const ready = !!client && status.state === "ready";
  useEffect(() => {
    if (ready) loadAdvice(client!, doc, results).catch(() => { /* the book has the error */ });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `results` belongs to one state of the flowsheet
  }, [client, ready, results]);
  return { book, ready, calculate: (advice: Advice) => { if (client) void tryAdvice(client, doc, results, advice); } };
}
