import { useSyncExternalStore } from "react";
import type { ScopePlan } from "@/engine/protocol";
import type { Flowsheet } from "@/opd/types";
import { parseDocument } from "./persistence";
import type { RunResults } from "./RunProvider";
import type { RunIdentity } from "./runIdentity";

export interface RunSnapshot {
  request: number;
  session: string;
  revision: number;
  scope: "full" | ScopePlan;
  method: RunIdentity["method"];
  basis: RunIdentity["basis"];
  startedAt: string;
  durationMs: number;
  status: RunIdentity["state"];
  engineVersion: string;
}

/** A kept input revision, optionally with the original response from one attempt. */
export interface Revision {
  id: string;
  time: string;
  note?: string;
  reason: "user" | "run" | "restore";
  document?: string;
  pinned?: boolean;
  doc: Flowsheet;
  run?: RunSnapshot;
  results?: Pick<RunResults, "units" | "streams">;
}

export const REVISIONS_KEY = "opd.revisions.v1";
export const PER_DOCUMENT = 20;
export const TOTAL_REVISIONS = 60;
export const REVISION_MIB = 1;
const MAX_BYTES = REVISION_MIB * 1024 * 1024;

let raw: string | null | undefined;
let list: Revision[] = [];
let readable = true;
const listeners = new Set<() => void>();

export const isPinned = (r: Revision) => r.pinned ?? r.reason === "user";

/** The original v1 array remains readable. Old inputs have no document identity. */
export function revisions(): Revision[] {
  let text: string | null;
  try { text = localStorage.getItem(REVISIONS_KEY); } catch {
    readable = false;
    return list;
  }
  readable = true;
  if (text === raw) return list;
  raw = text;
  try {
    const data: unknown = JSON.parse(text ?? "[]");
    list = Array.isArray(data) ? data.flatMap((r: Revision) => {
      if (!r || typeof r.id !== "string" || typeof r.time !== "string" || !Number.isFinite(Date.parse(r.time))) return [];
      const parsed = parseDocument(JSON.stringify(r.doc ?? null));
      return parsed.ok ? [{ ...r, doc: parsed.doc }] : [];
    }) : [];
  } catch {
    list = [];
  }
  return list;
}

function write(next: Revision[], added?: Revision): boolean {
  if (!readable) return false;
  let rest = next;
  const evict = (ownOnly: boolean) => {
    let index = rest.length - 1;
    for (; index >= 0; index--) {
      const r = rest[index];
      if (r !== added && !isPinned(r) && (!ownOnly || r.document === added?.document)) break;
    }
    if (index < 0) return false;
    rest = rest.filter((_, i) => i !== index);
    return true;
  };
  for (;;) {
    if (added && rest.filter(r => r.document === added.document).length > PER_DOCUMENT) {
      if (!evict(true)) return false;
      continue;
    }
    const text = JSON.stringify(rest);
    if (!added && text.length * 2 > Math.max(MAX_BYTES, (raw?.length ?? 0) * 2)) return false;
    if (added && (rest.length > TOTAL_REVISIONS || text.length * 2 > MAX_BYTES)) {
      if (!evict(false)) return false;
      continue;
    }
    try {
      localStorage.setItem(REVISIONS_KEY, text);
    } catch (error) {
      if (!added || !(error instanceof DOMException) || error.name !== "QuotaExceededError" || !evict(false)) return false;
      continue;
    }
    raw = text;
    list = rest;
    listeners.forEach(f => f());
    return true;
  }
}

function append(doc: Flowsheet, fields: Omit<Revision, "id" | "doc">) {
  const { results: _results, ...inputs } = doc;
  const entry: Revision = { ...fields, id: crypto.getRandomValues(new Uint32Array(4)).join("-"), doc: inputs };
  return write([entry, ...revisions()].sort((a, b) => b.time.localeCompare(a.time)), entry);
}

export function keepRevision(doc: Flowsheet, reason: "user" | "restore", note?: string, document?: string) {
  return append(doc, { document, time: new Date().toISOString(), reason, note });
}

export function keepRun(document: string, doc: Flowsheet, time: string, run: RunSnapshot, results?: RunResults) {
  return append(doc, { document, reason: "run", time, run,
    results: run.status === "succeeded" && results ? { streams: results.streams, units: results.units } : undefined });
}

export const editRevision = (id: string, change: Pick<Partial<Revision>, "note" | "pinned">) =>
  write(revisions().map(r => r.id === id ? { ...r, ...change } : r));
export const deleteRevision = (id: string) => write(revisions().filter(r => r.id !== id));

const subscribe = (f: () => void) => {
  listeners.add(f);
  window.addEventListener("storage", f);
  return () => { listeners.delete(f); window.removeEventListener("storage", f); };
};
export const useRevisions = () => useSyncExternalStore(subscribe, revisions);
export const useRevisionStorage = () => useSyncExternalStore(subscribe, () => {
  revisions();
  return readable;
});
