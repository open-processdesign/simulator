import type { DwsimResult } from "@/dwsim/read";
import { setCanvas } from "./canvas";
import { createContext, lazy, Suspense, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { FilePlus2, Files, FolderOpen, X, Lock, RotateCcw, Check, Loader2, AlertCircle } from "lucide-react";
import { ExampleLibrary } from "@/components/ExampleLibrary";
import { newFlowsheet, type Flowsheet } from "@/opd/types";
import { FlowsheetProvider, useFlowsheet } from "./FlowsheetProvider";
import { RunProvider, useRun } from "./RunProvider";
import type { RunStatus } from "./runIdentity";
import { SelectionProvider } from "./SelectionProvider";
import { BOOK_KEY, loadDraft, parseDocument, downloadDocument } from "./persistence";
import { parseDocuments } from "@/assignment/classroom";
import { readShareHash, decodeShare } from "./share";
import { stepFromHash } from "@/steps";
import i18n from "@/i18n";

export { BOOK_KEY };
type Sheet = { id: string; doc: Flowsheet; readOnly: boolean; status: RunStatus };
const statusKey = (s: RunStatus) => s === "solved" ? "run_identity.current"
  : s === "partial" || s === "cancelled" ? `run_identity.${s}` : `documents.${s}`;
type Book = { sheets: Sheet[]; active: string };
const sheet = (doc: Flowsheet, readOnly = false): Sheet => ({
  id: crypto.getRandomValues(new Uint32Array(4)).join("-"), doc, readOnly, status: "idle",
});
function restore(): Book {
  try {
    const raw = JSON.parse(localStorage.getItem(BOOK_KEY) ?? "null");
    if (Array.isArray(raw?.docs) && raw.docs.length) {
      const sheets: Sheet[] = [];
      for (const [index, entry] of raw.docs.entries()) {
        const parsed = parseDocument(JSON.stringify(entry));
        if (!parsed.ok) continue;
        const item = sheet(parsed.doc);
        const id = raw.ids?.[index];
        if (typeof id === "string" && id && !sheets.some(s => s.id === id)) item.id = id;
        sheets.push(item);
      }
      if (sheets.length) return { sheets, active: (sheets[raw.index] ?? sheets[0]).id };
    }
  } catch { /* Storage may be blocked. */ }
  const first = sheet(loadDraft() ?? newFlowsheet(i18n.t("file.untitled")));
  return { sheets: [first], active: first.id };
}

const isBlank = (s: Sheet) => !s.readOnly && s.doc.units.length === 0 && s.doc.components.length === 0;

interface Desk {
  book: Book;
  open: (docs: Flowsheet[]) => void;
  importFiles: (files: File[]) => Promise<void>;
  activate: (id: string) => void;
  close: (s: Sheet) => void;
  reopen?: () => void;
  storageError: boolean;
  notice: string;
  dismiss: () => void;
}
/** Files the program opens as a process: its own, and flowsheets saved by DWSIM (T1026). */
export const OPEN_TYPES = ".json,application/json,.dwxmz,.dwxml";
const DWSIM_FILE = /\.dwxm[lz]$/i;
interface Converted { file: string; result: DwsimResult }
const DwsimSummary = lazy(() => import("@/dwsim/DwsimSummary").then(m => ({ default: m.DwsimSummary })));

const Context = createContext<Desk | null>(null);
export const useDocuments = () => useContext(Context);

// Keep each history, run and selection mounted. Only the visible editor owns keyboard listeners.
function Session({ id, visible, update, children }: {
  id: string; visible: boolean; update: (item: Sheet) => void; children: ReactNode;
}) {
  const { doc, readOnly } = useFlowsheet();
  const { runStatus: status } = useRun();
  useLayoutEffect(() => update({ id, doc, readOnly, status }), [id, doc, readOnly, status, update]);
  return visible ? children : null;
}

export function Documents({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [book, setBook] = useState(restore);
  const [last, setLast] = useState<Sheet | null>(null);
  const [storageError, setStorageError] = useState(false);
  const [notice, setNotice] = useState("");
  const [converted, setConverted] = useState<Converted[]>([]);
  const views = useRef(new Map<string, string>());
  const active = useRef(book.active);
  const update = useCallback((item: Sheet) => {
    setBook(b => {
      const before = b.sheets.find(s => s.id === item.id);
      if (!before || (before.doc === item.doc && before.readOnly === item.readOnly && before.status === item.status)) return b;
      return { ...b, sheets: b.sheets.map(s => s.id === item.id ? item : s) };
    });
  }, []);
  useEffect(() => {
    const saved = book.sheets.filter(s => !s.readOnly);
    const save = () => {
      try {
        localStorage.setItem(BOOK_KEY, JSON.stringify({
          docs: saved.map(s => s.doc), ids: saved.map(s => s.id), index: Math.max(0, saved.findIndex(s => s.id === book.active)),
        }));
        setStorageError(false);
      } catch { setStorageError(true); }
    };
    const timer = setTimeout(save, 200);
    window.addEventListener("pagehide", save);
    return () => { clearTimeout(timer); window.removeEventListener("pagehide", save); };
  }, [book]);

  const navigate = useCallback((id: string) => {
    const hash = location.hash;
    views.current.set(active.current, hash === "#/analysis/revisions" || hash === "#/analysis/runs" ? hash : "#/" + stepFromHash(hash));
    active.current = id;
    setCanvas({ sheet: null }); // the other process has subflowsheets of its own
    location.hash = views.current.get(id) ?? "#/flowsheet";
  }, []);
  const append = useCallback((items: Sheet[]) => {
    if (!items.length) return;
    const id = items[items.length - 1].id;
    navigate(id);
    // A process opened from an untouched blank tab takes its place; a blank one is opened beside it.
    const replaces = items.some(s => !isBlank(s));
    setBook(b => ({ active: id, sheets: [...b.sheets.filter(s => !(replaces && s.id === b.active && isBlank(s))), ...items] }));
  }, [navigate]);
  useEffect(() => {
    const share = readShareHash(location.hash);
    if (!share) return;
    let disposed = false;
    void decodeShare(share.payload).then(doc => {
      if (disposed) return;
      history.replaceState(null, "", location.pathname + location.search + "#/flowsheet");
      if (doc) append([sheet(doc, share.mode !== "copy")]);
      else setNotice(t("share.error"));
    });
    return () => { disposed = true; };
  }, [append, t]);
  const open = (docs: Flowsheet[]) => append(docs.map(doc => sheet(doc)));
  const activate = (id: string) => {
    if (id === book.active) return;
    navigate(id);
    setBook(b => ({ ...b, active: id }));
  };
  const close = (target: Sheet) => {
    if (!target.readOnly && !isBlank(target) && !window.confirm(t("documents.confirm", { name: target.doc.name }))) return;
    if (!target.readOnly && !isBlank(target)) setLast({ ...target, status: "idle" });
    const index = book.sheets.indexOf(target);
    const sheets = book.sheets.filter(s => s.id !== target.id);
    if (!sheets.length) sheets.push(sheet(newFlowsheet(t("file.untitled"))));
    const id = target.id === book.active ? sheets[Math.min(index, sheets.length - 1)].id : book.active;
    if (id !== book.active) navigate(id);
    views.current.delete(target.id);
    setBook({ sheets, active: id });
  };
  const importFiles = async (files: File[]) => {
    const docs: Flowsheet[] = [];
    const errors: string[] = [];
    const converted: Converted[] = [];
    for (const file of files) {
      try {
        if (DWSIM_FILE.test(file.name)) {
          // Its reader is loaded only for such a file.
          const { readDwsim } = await import("@/dwsim/read");
          const result = await readDwsim(new Uint8Array(await file.arrayBuffer()), file.name).catch(() => null);
          if (result) { docs.push(result.doc); converted.push({ file: file.name, result }); }
          else errors.push(t("file.error_dwsim", { file: file.name }));
          continue;
        }
        const parsed = parseDocuments(await file.text());
        if (parsed.ok) docs.push(...parsed.docs);
        else errors.push(t(`file.error_${parsed.reason}`, { file: file.name }));
      } catch { errors.push(t("documents.readError", { file: file.name })); }
    }
    open(docs);
    setConverted(converted);
    setNotice(errors.join(" · "));
  };
  return <Context.Provider value={{ book, open, activate, close, importFiles, notice, storageError, dismiss: () => setNotice(""),
    reopen: last ? () => { append([last]); setLast(null); } : undefined }}>
    {book.sheets.map(s => <FlowsheetProvider key={s.id} initial={s.doc} readOnly={s.readOnly}>
      <RunProvider historyId={s.id} historyError={() => setNotice(t("run_history.storage"))}><SelectionProvider>
        <Session id={s.id} visible={book.active === s.id} update={update}>{children}</Session>
      </SelectionProvider></RunProvider>
    </FlowsheetProvider>)}
    {converted[0] && <Suspense fallback={null}>
      <DwsimSummary key={converted[0].file + converted.length} {...converted[0]} onClose={() => setConverted(c => c.slice(1))} />
    </Suspense>}
  </Context.Provider>;
}

export function DocumentTabs() {
  const desk = useDocuments();
  const { t } = useTranslation();
  const list = useRef<HTMLDivElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const overview = useRef<HTMLDialogElement>(null);
  const [dragging, setDragging] = useState(false);
  useLayoutEffect(() => {
    list.current?.querySelector<HTMLElement>("[aria-selected=true]")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [desk?.book.active]);
  if (!desk) return null;
  const { book, open, activate, close, importFiles, reopen } = desk;
  const add = () => open([newFlowsheet(t("file.untitled"))]);
  const label = (s: Sheet) => {
    const same = book.sheets.filter(other => other.doc.name === s.doc.name);
    return s.doc.name + (same.length > 1 ? " (" + (same.indexOf(s) + 1) + ")" : "");
  };
  return <>
    <div className="documents" data-dragging={dragging} data-single={book.sheets.length === 1 && !reopen}
      onDragOver={e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setDragging(true); } }}
      onDragLeave={() => setDragging(false)}
      onDrop={e => { e.preventDefault(); setDragging(false); void importFiles([...e.dataTransfer.files]); }}>
      <button aria-label={t("documents.overview")} title={t("documents.overview")} onClick={() => overview.current?.showModal()}><Files size={16} /></button>
      <div ref={list} role="tablist" aria-label={t("documents.title")}>
        {book.sheets.map((s, i) => {
          const Icon = s.readOnly ? Lock : s.status === "running" ? Loader2 : s.status === "solved" ? Check
            : s.status !== "idle" ? AlertCircle : null;
          return <div key={s.id} className="document-tab" data-active={book.active === s.id}>
            <button role="tab" aria-selected={book.active === s.id} aria-controls="process-editor"
              tabIndex={book.active === s.id ? 0 : -1} title={label(s) + " · " + t(statusKey(s.status))}
              onClick={() => activate(s.id)} aria-keyshortcuts="Delete" onKeyDown={e => {
                if (e.key === "Delete") { e.preventDefault(); close(s); return; }
                if (!["ArrowLeft","ArrowRight","Home","End"].includes(e.key)) return;
                e.preventDefault();
                const n = book.sheets.length;
                activate(book.sheets[e.key === "Home" ? 0 : e.key === "End" ? n - 1 : (i + (e.key === "ArrowLeft" ? -1 : 1) + n) % n].id);
                requestAnimationFrame(() => document.querySelector<HTMLElement>(".documents [aria-selected=true]")?.focus());
              }}>
              {Icon && <Icon size={14} aria-hidden className={s.status === "running" ? "animate-spin" : s.status === "solved" ? "text-ok" : "text-warn-text"} />}
              <span dir="auto">{label(s)}</span>
            </button>
            {/* For the pointer; the keyboard has Delete, and the list of open processes has a button (T1022). */}
            <button aria-hidden tabIndex={-1} aria-label={t("documents.close", { name: label(s) })} onClick={() => close(s)}><X size={13} /></button>
          </div>;
        })}
      </div>
      <button aria-label={t("documents.new")} title={t("documents.new")} onClick={add}><FilePlus2 size={16} /></button>
      <button aria-label={t("documents.import")} title={t("documents.import")} onClick={() => picker.current?.click()}><FolderOpen size={16} /></button>
      <ExampleLibrary open={open} />
      {reopen && <button aria-label={t("documents.reopen")} title={t("documents.reopen")} onClick={reopen}><RotateCcw size={15} /></button>}
      <input ref={picker} type="file" hidden multiple accept={OPEN_TYPES} onChange={e => {
        void importFiles(Array.from(e.target.files ?? [])); e.target.value = "";
      }} />
    </div>
    {(desk.notice || desk.storageError) && <div role="alert" className="flex max-h-20 items-center gap-2 overflow-auto bg-surface px-3 py-2 text-xs text-error">
      {desk.storageError && t("documents.storage")} {desk.notice}
      {desk.notice && <button onClick={desk.dismiss}>{t("file.dismiss")}</button>}
    </div>}
    <dialog className="quick-find" ref={overview} aria-label={t("documents.overview")}>
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <h2 className="font-semibold">{t("documents.overview")}</h2>
        <button aria-label={t("studio.close")} onClick={() => overview.current?.close()}><X size={18} /></button>
      </div>
      <div className="max-h-[60dvh] overflow-auto p-3">
        {book.sheets.map(s => <div key={s.id} className="flex items-center gap-2 border-b border-border p-2">
          <button className="flex min-w-0 flex-1 flex-col text-left hover:text-accent-strong" onClick={() => { overview.current?.close(); activate(s.id); }}>
            <strong dir="auto" className="max-w-full truncate">{label(s)}</strong>
            <span className="text-xs text-muted">{s.doc.thermo.package} · {t("status_bar.size", { units: s.doc.units.length, streams: s.doc.streams.length })} · {t(statusKey(s.status))}</span>
          </button>
          <button className="text-xs text-accent-strong" onClick={() => downloadDocument(s.doc)}>{t("file.save")}</button>
          <button className="text-xs text-muted hover:text-text" aria-label={t("documents.close", { name: label(s) })} onClick={() => close(s)}><X size={16} aria-hidden /></button>
        </div>)}
      </div>
    </dialog>
  </>;
}
