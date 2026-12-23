import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { FilePlus2, Files, FolderOpen, X, Lock, RotateCcw, Check, Loader2, AlertCircle } from "lucide-react";
import { ExampleLibrary } from "@/components/ExampleLibrary";
import { emptyFlowsheet } from "@/opd/types";
import { FlowsheetProvider, useFlowsheet } from "./FlowsheetProvider";
import { RunProvider, useRun } from "./RunProvider";
import { SelectionProvider } from "./SelectionProvider";
import { loadDraft, parseDocument, downloadDocument } from "./persistence";
import { readShareHash, decodeShare } from "./share";
import { stepFromHash } from "@/steps";
import i18n from "@/i18n";
export const BOOK_KEY = "opd.documents.v1";
let opened = 0;
const sheet = (doc, readOnly = false) => ({
    id: `process-${++opened}`, doc, readOnly, status: "idle",
});
function restore() {
    try {
        const raw = JSON.parse(localStorage.getItem(BOOK_KEY) ?? "null");
        if (Array.isArray(raw?.docs) && raw.docs.length) {
            const sheets = [];
            for (const entry of raw.docs) {
                const parsed = parseDocument(JSON.stringify(entry));
                if (parsed.ok)
                    sheets.push(sheet(parsed.doc));
            }
            if (sheets.length)
                return { sheets, active: (sheets[raw.index] ?? sheets[0]).id };
        }
    }
    catch { /* Storage may be blocked. */ }
    const first = sheet(loadDraft() ?? emptyFlowsheet(i18n.t("file.untitled")));
    return { sheets: [first], active: first.id };
}
const isBlank = (s) => !s.readOnly && s.doc.units.length === 0 && s.doc.components.length === 0;
const Context = createContext(null);
export const useDocuments = () => useContext(Context);
// Keep each history, run and selection mounted. Only the visible editor owns keyboard listeners.
function Session({ id, visible, update, children }) {
    const { doc, readOnly } = useFlowsheet();
    const { run, stale } = useRun();
    const status = stale ? "stale" : run.state === "done" ? (run.converged ? "solved" : "failed") : run.state;
    useLayoutEffect(() => update({ id, doc, readOnly, status }), [id, doc, readOnly, status, update]);
    return visible ? children : null;
}
export function Documents({ children }) {
    const { t } = useTranslation();
    const [book, setBook] = useState(restore);
    const [last, setLast] = useState(null);
    const [storageError, setStorageError] = useState(false);
    const [notice, setNotice] = useState("");
    const views = useRef(new Map());
    const active = useRef(book.active);
    const update = useCallback((item) => {
        setBook(b => {
            const before = b.sheets.find(s => s.id === item.id);
            if (!before || (before.doc === item.doc && before.readOnly === item.readOnly && before.status === item.status))
                return b;
            return { ...b, sheets: b.sheets.map(s => s.id === item.id ? item : s) };
        });
    }, []);
    useEffect(() => {
        const saved = book.sheets.filter(s => !s.readOnly);
        const save = () => {
            try {
                localStorage.setItem(BOOK_KEY, JSON.stringify({
                    docs: saved.map(s => s.doc), index: Math.max(0, saved.findIndex(s => s.id === book.active)),
                }));
                setStorageError(false);
            }
            catch {
                setStorageError(true);
            }
        };
        const timer = setTimeout(save, 200);
        window.addEventListener("pagehide", save);
        return () => { clearTimeout(timer); window.removeEventListener("pagehide", save); };
    }, [book]);
    const navigate = useCallback((id) => {
        views.current.set(active.current, stepFromHash(location.hash));
        active.current = id;
        location.hash = "/" + (views.current.get(id) ?? "flowsheet");
    }, []);
    const append = useCallback((items) => {
        if (!items.length)
            return;
        const id = items[items.length - 1].id;
        navigate(id);
        // A process opened from an untouched blank tab takes its place; a blank one is opened beside it.
        const replaces = items.some(s => !isBlank(s));
        setBook(b => ({ active: id, sheets: [...b.sheets.filter(s => !(replaces && s.id === b.active && isBlank(s))), ...items] }));
    }, [navigate]);
    useEffect(() => {
        const share = readShareHash(location.hash);
        if (!share)
            return;
        let disposed = false;
        void decodeShare(share.payload).then(doc => {
            if (disposed)
                return;
            history.replaceState(null, "", location.pathname + location.search + "#/flowsheet");
            if (doc)
                append([sheet(doc, share.mode !== "copy")]);
            else
                setNotice(t("share.error"));
        });
        return () => { disposed = true; };
    }, [append, t]);
    const open = (docs) => append(docs.map(doc => sheet(doc)));
    const activate = (id) => {
        if (id === book.active)
            return;
        navigate(id);
        setBook(b => ({ ...b, active: id }));
    };
    const close = (target) => {
        if (!target.readOnly && !isBlank(target) && !window.confirm(t("documents.confirm", { name: target.doc.name })))
            return;
        if (!target.readOnly && !isBlank(target))
            setLast(target.doc);
        const index = book.sheets.indexOf(target);
        const sheets = book.sheets.filter(s => s.id !== target.id);
        if (!sheets.length)
            sheets.push(sheet(emptyFlowsheet(t("file.untitled"))));
        const id = target.id === book.active ? sheets[Math.min(index, sheets.length - 1)].id : book.active;
        if (id !== book.active)
            navigate(id);
        views.current.delete(target.id);
        setBook({ sheets, active: id });
    };
    const importFiles = async (files) => {
        const docs = [];
        const errors = [];
        for (const file of files) {
            try {
                const parsed = parseDocument(await file.text());
                if (parsed.ok)
                    docs.push(parsed.doc);
                else
                    errors.push(t(`file.error_${parsed.reason}`, { file: file.name }));
            }
            catch {
                errors.push(t("documents.readError", { file: file.name }));
            }
        }
        open(docs);
        setNotice(errors.join(" · "));
    };
    return _jsx(Context.Provider, { value: { book, open, activate, close, importFiles, notice, storageError, dismiss: () => setNotice(""),
            reopen: last ? () => { open([last]); setLast(null); } : undefined }, children: book.sheets.map(s => _jsx(FlowsheetProvider, { initial: s.doc, readOnly: s.readOnly, children: _jsx(RunProvider, { children: _jsx(SelectionProvider, { children: _jsx(Session, { id: s.id, visible: book.active === s.id, update: update, children: children }) }) }) }, s.id)) });
}
export function DocumentTabs() {
    const desk = useDocuments();
    const { t } = useTranslation();
    const list = useRef(null);
    const picker = useRef(null);
    const overview = useRef(null);
    const [dragging, setDragging] = useState(false);
    useLayoutEffect(() => {
        list.current?.querySelector("[aria-selected=true]")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    }, [desk?.book.active]);
    if (!desk)
        return null;
    const { book, open, activate, close, importFiles, reopen } = desk;
    const add = () => open([emptyFlowsheet(t("file.untitled"))]);
    const label = (s) => {
        const same = book.sheets.filter(other => other.doc.name === s.doc.name);
        return s.doc.name + (same.length > 1 ? " (" + (same.indexOf(s) + 1) + ")" : "");
    };
    return _jsxs(_Fragment, { children: [_jsxs("div", { className: "documents", "data-dragging": dragging, onDragOver: e => { if (e.dataTransfer.types.includes("Files")) {
                    e.preventDefault();
                    setDragging(true);
                } }, onDragLeave: () => setDragging(false), onDrop: e => { e.preventDefault(); setDragging(false); void importFiles([...e.dataTransfer.files]); }, children: [_jsx("button", { "aria-label": t("documents.overview"), title: t("documents.overview"), onClick: () => overview.current?.showModal(), children: _jsx(Files, { size: 16 }) }), _jsx("div", { ref: list, role: "tablist", "aria-label": t("documents.title"), children: book.sheets.map((s, i) => {
                            const Icon = s.readOnly ? Lock : s.status === "running" ? Loader2 : s.status === "solved" ? Check
                                : s.status === "failed" || s.status === "stale" ? AlertCircle : null;
                            return _jsxs("div", { className: "document-tab", "data-active": book.active === s.id, children: [_jsxs("button", { role: "tab", "aria-selected": book.active === s.id, "aria-controls": "process-editor", tabIndex: book.active === s.id ? 0 : -1, title: label(s) + " · " + t(`documents.${s.status}`), onClick: () => activate(s.id), onKeyDown: e => {
                                            if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key))
                                                return;
                                            e.preventDefault();
                                            const n = book.sheets.length;
                                            activate(book.sheets[e.key === "Home" ? 0 : e.key === "End" ? n - 1 : (i + (e.key === "ArrowLeft" ? -1 : 1) + n) % n].id);
                                            requestAnimationFrame(() => document.querySelector(".documents [aria-selected=true]")?.focus());
                                        }, children: [Icon && _jsx(Icon, { size: 14, "aria-hidden": true, className: s.status === "running" ? "animate-spin" : s.status === "solved" ? "text-ok" : "text-warn" }), _jsx("span", { children: label(s) })] }), _jsx("button", { "aria-label": t("documents.close", { name: label(s) }), onClick: () => close(s), children: _jsx(X, { size: 13 }) })] }, s.id);
                        }) }), _jsx("button", { "aria-label": t("documents.new"), title: t("documents.new"), onClick: add, children: _jsx(FilePlus2, { size: 16 }) }), _jsx("button", { "aria-label": t("documents.import"), title: t("documents.import"), onClick: () => picker.current?.click(), children: _jsx(FolderOpen, { size: 16 }) }), _jsx(ExampleLibrary, { open: open }), reopen && _jsx("button", { "aria-label": t("documents.reopen"), title: t("documents.reopen"), onClick: reopen, children: _jsx(RotateCcw, { size: 15 }) }), _jsx("input", { ref: picker, type: "file", hidden: true, multiple: true, accept: ".json,application/json", onChange: e => {
                            void importFiles(Array.from(e.target.files ?? []));
                            e.target.value = "";
                        } })] }), (desk.notice || desk.storageError) && _jsxs("div", { role: "alert", className: "flex max-h-20 items-center gap-2 overflow-auto bg-surface px-3 py-2 text-xs text-error", children: [desk.storageError && t("documents.storage"), " ", desk.notice, desk.notice && _jsx("button", { onClick: desk.dismiss, children: t("file.dismiss") })] }), _jsxs("dialog", { className: "quick-find", ref: overview, "aria-label": t("documents.overview"), children: [_jsxs("div", { className: "flex items-center justify-between border-b border-border px-4 py-3", children: [_jsx("h2", { className: "font-semibold", children: t("documents.overview") }), _jsx("button", { "aria-label": t("studio.close"), onClick: () => overview.current?.close(), children: _jsx(X, { size: 18 }) })] }), _jsx("div", { className: "max-h-[60dvh] overflow-auto p-3", children: book.sheets.map(s => _jsxs("div", { className: "flex items-center gap-2 border-b border-border p-2", children: [_jsxs("button", { className: "flex min-w-0 flex-1 flex-col text-left hover:text-accent-strong", onClick: () => { overview.current?.close(); activate(s.id); }, children: [_jsx("strong", { className: "max-w-full truncate", children: label(s) }), _jsxs("span", { className: "text-xs text-muted", children: [s.doc.thermo.package, " \u00B7 ", t("status_bar.size", { units: s.doc.units.length, streams: s.doc.streams.length }), " \u00B7 ", t(`documents.${s.status}`)] })] }), _jsx("button", { className: "text-xs text-accent-strong", onClick: () => downloadDocument(s.doc), children: t("file.save") })] }, s.id)) })] })] });
}
