import type { Flowsheet } from "@/opd/types";
import type { RunResults, RunState, Success } from "./RunProvider";
import type { Freshness, RunIdentity } from "./runIdentity";

/** Retain history for dated tables. Only individually fresh objects can
 * reach an inspector. Only the exact full response can supply a report. */
export function snapshot(doc: Flowsheet, identity: RunIdentity | null, run: RunState,
  success: Success | null, marks: Freshness) {
  const matched = success && identity === success.identity && identity.state === "succeeded"
    && run.state === "done" && run.converged && run.results === success.results && success.results.converged;
  const full = matched && identity.scope === "full" && !success.base && marks.status === "solved"
    ? { doc, identity, results: success.results, issues: success.issues } : null;
  let objects: RunResults | null = full?.results ?? null;
  if (matched && !full && marks.status === "partial") {
    const { streams, units, engine, engine_version, traces, profiles } = success.results;
    const eligible = <T>(values: Record<string, T>, stale: ReadonlySet<string>) =>
      Object.fromEntries(Object.entries(values).filter(([id]) => !stale.has(id)));
    objects = {
      engine, engine_version, converged: true,
      units: eligible(units, marks.units), streams: eligible(streams, marks.streams),
      traces: traces && eligible(traces, marks.units), profiles: profiles && eligible(profiles, marks.units),
    };
  }
  return { full, objects, display: success?.results ?? null, displayDoc: full ? doc : success?.doc ?? doc };
}
