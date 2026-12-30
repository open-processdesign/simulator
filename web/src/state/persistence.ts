import { plain } from "@/i18n/scripts";
import type { Flowsheet } from "@/opd/types";
import { isNewer, upgrade } from "@/opd/upgrade";

const DRAFT_KEY = "opd.draft";
/** The open processes of this browser: `{ docs, index }`. */
export const BOOK_KEY = "opd.documents.v1";
const ASIDE_KEY = "opd.documents.aside";

/** Flowsheets kept in this browser, read without the rest of the app (crash screen, T1019). */
export function storedDocuments(): Flowsheet[] {
  try {
    const docs = JSON.parse(window.localStorage.getItem(BOOK_KEY) ?? "null")?.docs;
    if (Array.isArray(docs)) return docs.filter((d) => d && typeof d === "object" && typeof d.name === "string" && (d.units?.length || d.components?.length));
  } catch { /* Storage may be blocked. */ }
  return [];
}

/** Start with an empty process next time. The last set is kept under another key, not deleted. */
export function setBookAside(): void {
  try {
    const book = window.localStorage.getItem(BOOK_KEY);
    if (book) window.localStorage.setItem(ASIDE_KEY, book);
    window.localStorage.removeItem(BOOK_KEY);
    window.localStorage.removeItem(DRAFT_KEY);
  } catch { /* Storage may be blocked. */ }
}

/** Last edited document, kept in this browser only (light convenience; may be unavailable). */
export function loadDraft(): Flowsheet | null {
  try {
    const text = window.localStorage.getItem(DRAFT_KEY);
    if (!text) return null;
    const parsed = parseDocument(text);
    return parsed.ok ? parsed.doc : null;
  } catch {
    return null;
  }
}

export function saveDraft(doc: Flowsheet): void {
  try {
    window.localStorage.setItem(DRAFT_KEY, JSON.stringify(doc));
  } catch {
    // Storage full or blocked: the draft simply is not kept.
  }
}

export type ParseResult = { ok: true; doc: Flowsheet } | { ok: false; reason: "json" | "format" | "newer" };

/** Accept an OPD flowsheet file; the engine checks the details when it validates or runs. */
export function parseDocument(text: string): ParseResult {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return { ok: false, reason: "json" };
  }
  if (isNewer(data)) return { ok: false, reason: "newer" };
  const d = upgrade(data) as Partial<Flowsheet> | null;
  if (!d || d.format !== "opd-flowsheet" || d.version !== "0.1" || !Array.isArray(d.components)
      || !Array.isArray(d.units) || !Array.isArray(d.streams) || !d.thermo) {
    return { ok: false, reason: "format" };
  }
  return { ok: true, doc: d as Flowsheet };
}

/** File name from the process name: "Benzene column" → "benzene-column.opd.json". */
export function fileName(doc: Pick<Flowsheet, "name">): string {
  const base = doc.name.replace(/ı/g, "i").replace(/İ/g, "I").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "flowsheet";
  return `${base}.opd.json`;
}

/** Save as a file the user can keep, share and open again (results are not saved). */
export function downloadDocument(doc: Flowsheet): void {
  downloadDocumentAs(doc);
}

export function downloadDocumentAs(doc: Flowsheet, name?: string): void {
  const { results: _results, ...rest } = doc;
  const blob = new Blob([plain(JSON.stringify(rest, null, 2)) + "\n"], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  const requested = name?.trim().replace(/[<>:"/\\|?*\u0000-\u001f]/g, "-");
  a.download = requested ? /\.json$/i.test(requested) ? requested : requested + ".opd.json" : fileName(doc);
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
