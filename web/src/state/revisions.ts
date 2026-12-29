import { useSyncExternalStore } from "react";
import type { Flowsheet } from "@/opd/types";
import { parseDocument } from "./persistence";
import { runInput } from "./RunProvider";

/** A kept version of a process (T316). It lives in this browser, under the name of the process. */
export interface Revision {
  id: string;
  /** ISO time. */
  time: string;
  /** Words of the user; without them the version was kept by a run or before a restore. */
  note?: string;
  reason: "user" | "run" | "restore";
  doc: Flowsheet;
}

export const REVISIONS_KEY = "opd.revisions.v1";
/** Versions kept without being asked, per process; the user's own stay until deleted. */
export const AUTOMATIC = 20;

let raw: string | null | undefined;
let list: Revision[] = [];
const listeners = new Set<() => void>();

/** All versions, newest first; read again only when the storage changed. */
export function revisions(): Revision[] {
  let text: string | null = null;
  try { text = window.localStorage.getItem(REVISIONS_KEY); } catch { /* Storage may be blocked. */ }
  if (text !== raw) {
    raw = text;
    try {
      const data = JSON.parse(text ?? "[]") as Revision[];
      list = Array.isArray(data) ? data.filter((r) => r && typeof r.id === "string" && typeof r.time === "string" && parseDocument(JSON.stringify(r.doc ?? null)).ok) : [];
    } catch {
      list = [];
    }
  }
  return list;
}

function write(next: Revision[]): boolean {
  let rest = next;
  for (;;) {
    try {
      window.localStorage.setItem(REVISIONS_KEY, JSON.stringify(rest));
      listeners.forEach((f) => f());
      return true;
    } catch {
      // Storage full: give up the oldest automatic version, never the newest or one the user kept.
      const last = rest.reduce((found, r, k) => (k > 0 && r.reason !== "user" ? k : found), -1);
      if (last < 0) return false;
      rest = rest.filter((_, k) => k !== last);
    }
  }
}

/** Keeps the process as it is now; false when the browser cannot store it. */
export function keepRevision(doc: Flowsheet, reason: Revision["reason"], note?: string): boolean {
  const { results: _results, ...kept } = doc;
  const all = revisions(), own = all.filter((r) => r.doc.name === doc.name);
  // A run of inputs that are already kept adds nothing; a restore must also bring back a moved symbol.
  if (reason === "run" && own.some((r) => r.doc.description === kept.description && runInput(r.doc) === runInput(kept))) return true;
  if (reason === "restore" && own.some((r) => JSON.stringify(r.doc) === JSON.stringify(kept))) return true;
  const entry: Revision = { id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`, time: new Date().toISOString(), reason, ...(note ? { note } : {}), doc: kept };
  let automatic = 0;
  return write([entry, ...all].filter((r) => r.doc.name !== doc.name || r.reason === "user" || ++automatic <= AUTOMATIC));
}

export const deleteRevision = (id: string): boolean => write(revisions().filter((r) => r.id !== id));

const subscribe = (f: () => void) => {
  listeners.add(f);
  window.addEventListener("storage", f);
  return () => { listeners.delete(f); window.removeEventListener("storage", f); };
};
export const useRevisions = () => useSyncExternalStore(subscribe, revisions);
