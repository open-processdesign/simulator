import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import { ChevronDown, ChevronUp, PanelTop, PanelBottom } from "lucide-react";
import { cn } from "@/lib/utils";
import { IssueList } from "@/results/IssueList";
import { StreamTable } from "@/results/StreamTable";
import { UnitResultCards } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { clampDock, DOCK_MAX, DOCK_MIN, DOCK_TABS, setWorkspace, useWorkspace } from "@/state/workspace";
/** Bottom panel (T163): streams, units and messages of the case, without leaving the flowsheet. */
export function Dock({ issues }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const { status } = useEngine();
    const { dockTab, dockOpen, dockHeight, dockTop } = useWorkspace();
    const done = run.state === "done" && !stale ? run : null;
    const results = done?.results ?? null;
    // Before a run (or after an edit) the messages are the input checks; after it, the run's own.
    const messages = done ? done.issues : (issues ?? []).filter((i) => i.severity === "error");
    const drag = (e) => {
        e.preventDefault();
        const start = e.clientY;
        const move = (m) => setWorkspace({ dockHeight: clampDock(dockHeight + (dockTop ? -1 : 1) * (start - m.clientY)) });
        const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
        window.addEventListener("pointermove", move);
        window.addEventListener("pointerup", stop);
    };
    const onKey = (e) => {
        const step = e.key === "ArrowUp" ? 24 : e.key === "ArrowDown" ? -24 : 0;
        if (!step)
            return;
        e.preventDefault();
        setWorkspace({ dockHeight: clampDock(dockHeight + (dockTop ? -step : step)) });
    };
    const empty = _jsx("p", { className: "p-4 text-sm text-muted", children: stale ? t("results.stale") : t("dock.empty") });
    return (_jsxs("section", { "aria-label": t("dock.label"), className: "relative flex shrink-0 flex-col border-t border-border-strong bg-surface", style: { height: dockOpen ? dockHeight : undefined, order: dockTop ? -1 : 0 }, children: [dockOpen && (_jsx("div", { role: "separator", "aria-orientation": "horizontal", "aria-label": t("dock.resize"), tabIndex: 0, "aria-valuenow": dockHeight, "aria-valuemin": DOCK_MIN, "aria-valuemax": DOCK_MAX, onPointerDown: drag, onKeyDown: onKey, className: cn("absolute inset-x-0 z-10 h-2 touch-none cursor-row-resize hover:bg-accent/30", dockTop ? "-bottom-1" : "-top-1") })), _jsxs("div", { className: "flex h-8 shrink-0 items-stretch border-b border-border bg-surface-muted pl-2", children: [_jsx("div", { role: "tablist", "aria-label": t("dock.label"), className: "flex min-w-0 overflow-x-auto whitespace-nowrap", children: DOCK_TABS.map((tab) => {
                            const active = dockOpen && tab === dockTab;
                            return (_jsxs("button", { type: "button", role: "tab", "aria-selected": active, onClick: () => setWorkspace({ dockTab: tab, dockOpen: true }), className: cn("flex items-center gap-1.5 border-b-2 px-3 text-xs", active ? "border-accent bg-surface font-medium text-text" : "border-transparent text-muted hover:text-text"), children: [tab === "diagnostics" ? t("studio.diagnostics") : t(`dock.${tab}`), tab === "messages" && messages.length > 0 && (_jsx("span", { className: "num rounded-sm border border-border bg-surface px-1 text-[11px]", children: messages.length }))] }, tab));
                        }) }), _jsx("button", { type: "button", className: "ml-auto shrink-0 px-2 text-muted hover:text-text", "aria-label": t(dockTop ? "studio.bottom" : "studio.top"), title: t(dockTop ? "studio.bottom" : "studio.top"), onClick: () => setWorkspace({ dockTop: !dockTop }), children: dockTop ? _jsx(PanelBottom, { size: 15 }) : _jsx(PanelTop, { size: 15 }) }), _jsx("button", { type: "button", "aria-expanded": dockOpen, "aria-label": dockOpen ? t("dock.close") : t("dock.open"), title: dockOpen ? t("dock.close") : t("dock.open"), onClick: () => setWorkspace({ dockOpen: !dockOpen }), className: "shrink-0 px-2 text-muted hover:text-text", children: dockOpen !== dockTop ? _jsx(ChevronDown, { "aria-hidden": true, className: "size-4" }) : _jsx(ChevronUp, { "aria-hidden": true, className: "size-4" }) })] }), dockOpen && (_jsx("div", { role: "tabpanel", className: "min-h-0 flex-1 overflow-auto", children: dockTab === "diagnostics" ? (_jsxs("div", { className: "space-y-2 p-3 font-mono text-xs", children: [_jsx("p", { children: status.state === "ready" ? t("engine.ready") + " · " + status.version
                                : status.state === "failed" ? t("engine.failed_detail", { error: status.error })
                                    : t("engine.loading") + " " + status.step }), _jsxs("p", { children: [doc.thermo.package, " \u00B7 ", t("status_bar.size", { units: doc.units.length, streams: doc.streams.length })] }), stale && _jsx("p", { children: t("results.stale") }), run.state === "failed" && _jsx("p", { className: "text-error", children: run.error }), done && _jsxs("p", { children: [done.results?.engine, " \u00B7 ", done.ms, " ms \u00B7 ", done.converged ? t("results.converged", {
                                    ms: done.ms, engine: done.results?.engine_version ?? "",
                                }) : t("results.not_converged")] }), messages.map((m, i) => _jsxs("p", { className: "break-words", children: [m.code, " \u00B7 ", m.target?.id, " ", m.message_key] }, i)), results?.traces && Object.entries(results.traces).map(([id, trace]) => _jsxs("details", { children: [_jsx("summary", { children: id }), _jsx("pre", { className: "whitespace-pre-wrap", children: JSON.stringify(trace, null, 2) })] }, id))] })) : dockTab === "streams" ? (results ? _jsx(StreamTable, { results: results, doc: doc, compact: true }) : empty)
                    : dockTab === "units" ? (results ? _jsx("div", { className: "p-3", children: _jsx(UnitResultCards, { results: results, doc: doc }) }) : empty)
                        : (_jsxs("div", { className: "p-3", children: [run.state === "failed" && _jsx("p", { role: "alert", className: "mb-2 text-sm text-error", children: t("results.engine_error", { error: run.error }) }), messages.length > 0 ? _jsx(IssueList, { issues: messages })
                                    : run.state !== "failed" && _jsx("p", { className: "text-sm text-muted", children: done ? t("dock.no_messages") : issues ? t("run.ready") : t("flowsheet.status.unknown") })] })) }))] }));
}
