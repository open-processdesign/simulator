import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { useDocuments } from "@/state/Documents";
import { EXAMPLES } from "@/examples";
import { emptyFlowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { downloadDocument, parseDocument } from "@/state/persistence";
import { useSelection } from "@/state/SelectionProvider";
import { cn } from "@/lib/utils";
import { SharePanel } from "./SharePanel";
import { START_TOUR } from "@/tour/Tour";
/** File menu: new, open, save, and the example gallery. Files are OPD JSON (`.opd.json`). */
export function FileMenu() {
    const { t } = useTranslation();
    const documents = useDocuments();
    const { doc, dispatch } = useFlowsheet();
    const { setSelection } = useSelection();
    const [open, setOpen] = useState(false);
    const [sharing, setSharing] = useState(false);
    const [error, setError] = useState(null);
    const fileInput = useRef(null);
    const root = useRef(null);
    useEffect(() => {
        if (!open)
            return;
        const close = (e) => {
            if (e instanceof KeyboardEvent ? e.key === "Escape" : !root.current?.contains(e.target))
                setOpen(false);
        };
        document.addEventListener("mousedown", close);
        document.addEventListener("keydown", close);
        return () => {
            document.removeEventListener("mousedown", close);
            document.removeEventListener("keydown", close);
        };
    }, [open]);
    const replace = (next) => {
        if (documents) {
            documents.open([next]);
            setOpen(false);
            return;
        }
        const hasWork = doc.components.length > 0 || doc.units.length > 0;
        if (hasWork && !window.confirm(t("file.confirm_replace", { name: doc.name })))
            return;
        dispatch({ type: "replace", doc: next });
        setSelection(null);
        setOpen(false);
        setError(null);
    };
    const onFile = async (e) => {
        if (documents) {
            const files = Array.from(e.target.files ?? []);
            e.target.value = "";
            setOpen(false);
            await documents.importFiles(files);
            return;
        }
        const file = e.target.files?.[0];
        e.target.value = "";
        if (!file)
            return;
        const parsed = parseDocument(await file.text());
        if (!parsed.ok) {
            setError(t(`file.error_${parsed.reason}`, { file: file.name }));
            setOpen(false);
            return;
        }
        replace(parsed.doc);
        window.location.hash = "#/flowsheet";
    };
    const item = "w-full rounded-sm px-3 py-1.5 text-left text-sm hover:bg-surface-muted";
    return (_jsxs("div", { ref: root, className: "relative shrink-0", children: [_jsxs("button", { type: "button", "aria-haspopup": "menu", "aria-expanded": open, onClick: () => setOpen((o) => !o), className: "flex h-full items-center gap-1 bg-accent px-4 text-sm font-medium text-on-accent hover:bg-accent-hover", children: [t("file.menu"), _jsx(ChevronDown, { "aria-hidden": true, className: "size-3.5" })] }), open && (_jsxs("div", { role: "menu", "aria-label": t("file.menu"), className: "absolute left-0 top-full z-50 max-h-[80vh] w-72 overflow-y-auto rounded-md border border-border bg-surface p-1 text-text shadow-[var(--opd-shadow)]", children: [_jsx("button", { role: "menuitem", type: "button", className: item, onClick: () => replace(emptyFlowsheet(t("file.untitled"))), children: t("file.new") }), _jsx("button", { role: "menuitem", type: "button", className: item, onClick: () => fileInput.current?.click(), children: t("file.open") }), _jsx("button", { role: "menuitem", type: "button", className: item, onClick: () => { downloadDocument(doc); setOpen(false); }, children: t("file.save") }), _jsx("button", { role: "menuitem", type: "button", className: item, onClick: () => { setOpen(false); setSharing(true); }, children: t("share.menu") }), _jsx("button", { role: "menuitem", type: "button", className: item, onClick: () => { setOpen(false); window.dispatchEvent(new Event(START_TOUR)); }, children: t("tour.menu") }), _jsx("div", { className: "my-1 border-t border-border" }), _jsx("p", { className: "px-3 py-1 text-xs font-semibold uppercase tracking-wide text-subtle", children: t("file.examples") }), EXAMPLES.map((ex) => (_jsx("button", { role: "menuitem", type: "button", title: ex.doc.description, className: cn(item, "flex flex-col"), onClick: () => { replace(structuredClone(ex.doc)); window.location.hash = "#/flowsheet"; }, children: _jsx("span", { children: ex.doc.name }) }, ex.file)))] })), sharing && _jsx(SharePanel, { onClose: () => setSharing(false) }), _jsx("input", { ref: fileInput, multiple: !!documents, type: "file", accept: ".json,application/json", className: "hidden", "aria-label": t("file.open"), onChange: onFile }), error && (_jsxs("p", { role: "alert", className: "absolute left-0 top-9 z-50 w-72 rounded-md border border-error bg-surface p-2 text-xs text-error", children: [error, _jsx("button", { type: "button", className: "ml-2 underline", onClick: () => setError(null), children: t("file.dismiss") })] }))] }));
}
/** Process name, editable in place (top bar). */
export function ProcessName() {
    const { t } = useTranslation();
    const { doc, dispatch, readOnly } = useFlowsheet();
    return (_jsx("input", { readOnly: readOnly, "aria-label": t("file.process_name"), defaultValue: doc.name, onBlur: (e) => dispatch({ type: "set_name", name: e.target.value }), onKeyDown: (e) => e.key === "Enter" && e.target.blur(), className: "w-full min-w-0 max-w-sm truncate rounded-sm text-center border border-transparent bg-transparent px-1.5 py-0.5 text-sm text-chrome-muted hover:border-chrome-raised focus:border-chrome-muted focus:text-chrome-text" }, doc.name));
}
