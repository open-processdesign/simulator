import type { Flowsheet } from "@/opd/types";
import { parseDocument } from "./persistence";

const KEY = "opd.recent";
type Recent = { id: string; name: string; date: number };
export function recentDocuments(): Recent[] {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) ?? "[]") as Recent[];
    return list.filter(item => item && typeof item.id === "string" && typeof item.name === "string"
      && Number.isFinite(new Date(item.date).getTime())).slice(0, 8);
  } catch { return []; }
}

const copyKey = (id: string) => `${KEY}.${id}`;
export function rememberRecent(id: string, doc: Flowsheet) {
  const before = recentDocuments();
  const list = [{ id, name: doc.name, date: Date.now() }, ...before.filter(item => item.id !== id)].slice(0, 8);
  try {
    before.filter(item => !list.includes(item) && item.id !== id).forEach(item => localStorage.removeItem(copyKey(item.id)));
    localStorage.setItem(KEY, JSON.stringify(list));
    localStorage.removeItem(copyKey(id));
    const { results: _results, ...copy } = doc;
    localStorage.setItem(copyKey(id), JSON.stringify(copy));
  } catch { /* If the copy is unavailable, the recent entry opens the file picker. */ }
}

export function recentCopy(id: string) {
  try {
    const copy = parseDocument(localStorage.getItem(copyKey(id)) ?? "");
    return copy.ok ? copy.doc : null;
  } catch { return null; }
}
