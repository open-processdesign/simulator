import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { UnitResultList } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { UnitSymbol, symbolKey } from "./icons";
import { StreamInputs, StreamResults, UnitInputs, UnitIssues, UnitSpecific, hasSpecific } from "./SidePanel";
import { SymbolChoice } from "./SymbolPicker";
const WIDTH = 460;
/**
 * Settings of one unit or stream in a window over the flowsheet (T169), opened with a double click
 * or from the right-click menu. It does not block the flowsheet and can be moved by its title.
 * Changes apply at once, as in the side panel, and can be undone.
 */
export function SettingsWindow({ target, issues, onClose, onTab }) {
    const { t } = useTranslation();
    const { doc, readOnly } = useFlowsheet();
    const { run, stale } = useRun();
    const root = useRef(null);
    const [at, setAt] = useState(() => ({ left: Math.max(8, (window.innerWidth - WIDTH) / 2), top: Math.max(8, window.innerHeight * 0.14) }));
    const results = run.state === "done" && !stale ? run.results : null;
    const unit = target.kind === "unit" ? doc.units.find((u) => u.id === target.id) : undefined;
    const stream = target.kind === "stream" ? doc.streams.find((s) => s.id === target.id) : undefined;
    const item = unit ?? stream;
    useEffect(() => { root.current?.focus(); }, [target.kind, target.id]);
    // The unit was deleted, or undone, while its window was open.
    useEffect(() => { if (!item)
        onClose(); }, [item, onClose]);
    if (!item)
        return null;
    const isFeed = !!stream && doc.units.find((u) => u.id === stream.from.unit)?.type === "feed";
    const unitValues = unit && results?.units[unit.id];
    const state = stream && results?.streams[stream.id];
    const tabs = unit
        ? ["inputs", ...(hasSpecific(unit.type) ? ["specific"] : []), "results", "drawing"]
        : [...(isFeed ? ["inputs"] : []), "results"];
    const wanted = target.tab ?? (unit && hasSpecific(unit.type) ? "specific" : tabs[0]);
    const tab = tabs.includes(wanted) ? wanted : tabs[0];
    const none = _jsx("p", { className: "text-sm text-muted", children: stale ? t("results.stale") : t("dock.empty") });
    const drag = (e) => {
        if (e.target.closest("button"))
            return;
        e.preventDefault();
        const from = { x: e.clientX - at.left, y: e.clientY - at.top };
        const move = (m) => setAt({
            left: Math.min(window.innerWidth - 80, Math.max(80 - WIDTH, m.clientX - from.x)),
            top: Math.min(window.innerHeight - 40, Math.max(0, m.clientY - from.y)),
        });
        const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
        window.addEventListener("pointermove", move);
        window.addEventListener("pointerup", stop);
    };
    return createPortal(_jsxs("div", { ref: root, role: "dialog", "aria-label": t("settings.title", { id: item.id }), tabIndex: -1, style: { ...at, width: `min(${WIDTH}px, calc(100vw - 16px))` }, onKeyDown: (e) => e.key === "Escape" && onClose(), className: "nokey fixed z-40 flex max-h-[72vh] flex-col overflow-hidden rounded-md border border-border-strong bg-surface-muted text-text shadow-[var(--opd-shadow)] outline-none", children: [_jsxs("header", { onPointerDown: drag, className: "flex shrink-0 cursor-move touch-none select-none items-center gap-3 bg-chrome px-3 py-2 text-chrome-text", children: [unit && _jsx("span", { className: "flex size-11 shrink-0 items-center justify-center rounded-sm bg-surface p-0.5 text-text", children: _jsx(UnitSymbol, { type: symbolKey(unit, unitValues ?? undefined, doc.layout?.[unit.id]?.symbol), color: doc.layout?.[unit.id]?.color, className: "size-full" }) }), _jsxs("div", { className: "min-w-0 flex-1", children: [_jsx("h2", { className: "num text-base font-semibold leading-5", children: item.id }), _jsx("p", { className: "truncate text-xs text-chrome-muted", children: unit ? [t(`units.${unit.type}`), unit.label].filter(Boolean).join(" · ")
                                    : t("flowsheet.from_to", { from: stream.from.unit, to: stream.to.unit }) })] }), _jsx("button", { type: "button", "aria-label": t("settings.close"), title: t("settings.close"), onClick: onClose, className: "rounded-sm p-1 text-chrome-muted hover:bg-chrome-raised hover:text-chrome-text", children: _jsx(X, { "aria-hidden": true, className: "size-4" }) })] }), _jsx("div", { role: "tablist", "aria-label": t("settings.tabs"), className: "flex shrink-0 border-b border-border-strong bg-surface px-2", children: tabs.map((key) => (_jsx("button", { type: "button", role: "tab", "aria-selected": key === tab, onClick: () => onTab(key), className: cn("-mb-px border-b-2 px-3 py-1.5 text-sm", key === tab ? "border-accent font-medium" : "border-transparent text-muted hover:text-text"), children: key === "inputs" || key === "results" ? t(`panel.${key}`) : key === "drawing" ? t("symbols.title") : t("settings.specific") }, key))) }), _jsx("div", { role: "tabpanel", className: "min-h-0 flex-1 overflow-y-auto p-4", children: tab === "results"
                    ? unit ? (unitValues && Object.keys(unitValues).length > 0 ? _jsx("div", { className: "rounded-md border border-border bg-surface p-3", children: _jsx(UnitResultList, { values: unitValues }) }) : none)
                        : state ? _jsx(StreamResults, { state: state, doc: doc }) : none
                    : (_jsx("fieldset", { disabled: readOnly, className: "m-0 flex min-w-0 flex-col gap-4 border-0 p-0", children: stream ? _jsx(StreamInputs, { stream: stream })
                            : tab === "drawing" ? _jsx("div", { className: "rounded-md border border-border bg-surface", children: _jsx(SymbolChoice, { unit: unit }) })
                                : tab === "specific" ? _jsx(UnitSpecific, { unit: unit })
                                    : _jsxs(_Fragment, { children: [_jsx(UnitInputs, { unit: unit }), _jsx(UnitIssues, { unit: unit, issues: issues })] }) }, `${item.id}-${tab}`)) }), _jsxs("footer", { className: "flex shrink-0 items-center justify-between gap-2 border-t border-border bg-surface px-3 py-2", children: [_jsx("span", { className: "text-xs text-muted", children: readOnly ? "" : t("settings.applied") }), _jsx("button", { type: "button", onClick: onClose, className: "h-7 rounded-sm border border-border-strong bg-surface px-3 text-sm hover:bg-surface-muted", children: t("settings.close") })] })] }), document.body);
}
