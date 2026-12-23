import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, ClipboardPaste, Copy, CopyPlus, Expand, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft, PanelRight, Settings2, Shapes, TriangleAlert, Trash2, Droplets, Download, FileText, FileType, Gauge, Grid3x3, StepForward, Tag, Thermometer, Waves } from "lucide-react";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { useIssues } from "@/flowsheet/useIssues";
import { cn } from "@/lib/utils";
import { exportReport } from "@/report/export";
import { downloadCsv } from "@/results/csv";
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { OVERLAYS, setWorkspace, useWorkspace } from "@/state/workspace";
import { useCanvas } from "@/state/canvas";
import { useCompact } from "@/lib/useCompact";
import { FileMenu } from "./FileMenu";
import { WorkflowNav } from "./WorkflowNav";
import { useUnits } from "@/units/UnitSetProvider";
import { goToNextInput, nextInput } from "./nextInput";
const OVERLAY_ICON = {
    temperature: Thermometer, pressure: Gauge, molar_flow: Waves, vapor_fraction: Droplets,
};
function Group({ label, children }) {
    return (_jsxs("div", { role: "group", "aria-label": label, className: "flex h-full shrink-0 flex-col justify-between border-r border-border px-3 pb-0.5 pt-1.5", children: [_jsx("div", { className: "flex items-center gap-1", children: children }), _jsx("span", { "aria-hidden": true, className: "text-center text-[10px] leading-3 text-muted", children: label })] }));
}
function Tool({ icon: Icon, label, pressed, iconOnly, ...rest }) {
    return (_jsxs("button", { type: "button", "aria-label": label, title: label, "aria-pressed": pressed, ...rest, className: cn("flex h-7 items-center gap-1.5 whitespace-nowrap rounded-sm px-2 text-xs disabled:cursor-not-allowed disabled:opacity-45", pressed ? "bg-accent-soft text-text" : "text-text enabled:hover:bg-surface-muted"), children: [_jsx(Icon, { "aria-hidden": true, className: cn("size-4 shrink-0", pressed ? "text-accent" : "text-muted") }), !iconOnly && _jsx("span", { children: label })] }));
}
/**
 * Ribbon (T170): File, Home and View, and a tab for the selected unit or stream while there is one.
 * Run and the next missing input stay in place on every tab.
 */
export function CommandBar({ step, onStepChange }) {
    const { t, i18n } = useTranslation();
    const { doc, readOnly: shared } = useFlowsheet();
    const readOnly = shared || !!doc.assignment;
    const { run, stale } = useRun();
    const { selection, setSelection } = useSelection();
    const units = useUnits();
    const workspace = useWorkspace();
    const compact = useCompact();
    const { actions, focus } = useCanvas();
    const [wanted, setWanted] = useState("home");
    const ribbon = useRef(null);
    const [overflow, setOverflow] = useState(false);
    const [atEnd, setAtEnd] = useState(false);
    const canvas = step === "flowsheet" ? actions : null;
    const tabs = canvas ? ["home", "view", ...(selection ? ["context"] : [])] : ["home"];
    const tab = tabs.includes(wanted) ? wanted : "home";
    const lang = i18n.resolvedLanguage;
    useEffect(() => {
        const el = ribbon.current;
        if (!el)
            return;
        const measure = () => {
            setOverflow(el.scrollWidth > el.clientWidth + 2);
            setAtEnd(el.scrollWidth - el.clientWidth - el.scrollLeft < 3);
        };
        const observer = new ResizeObserver(measure);
        observer.observe(el);
        el.querySelectorAll(":scope > div").forEach((child) => observer.observe(child));
        el.addEventListener("scroll", measure);
        measure();
        return () => { observer.disconnect(); el.removeEventListener("scroll", measure); };
    }, [step, tab, lang, readOnly, focus]);
    const next = nextInput(doc, useIssues(doc));
    const results = run.state === "done" && !stale ? run.results : null;
    const dock = (dockTab) => setWorkspace({ dockTab, dockOpen: true });
    if (focus)
        return null;
    return (_jsxs(_Fragment, { children: [_jsxs("div", { className: "ribbon-tabs flex h-[30px] shrink-0 bg-chrome", children: [_jsx(FileMenu, {}), _jsxs("div", { className: "flex min-w-0 flex-1 items-stretch overflow-x-auto [scrollbar-width:none]", children: [compact && _jsx(WorkflowNav, { current: step, onChange: onStepChange, layout: "row" }), _jsx("div", { role: "tablist", "aria-label": t("command.label"), className: "flex", children: tabs.map((key) => (_jsx("button", { type: "button", role: "tab", "aria-selected": key === tab, onClick: () => setWanted(key), className: cn("whitespace-nowrap border-t-2 px-4 text-sm", key === tab ? "border-accent bg-surface font-medium text-text"
                                        : key === "context" ? "border-chrome-accent text-chrome-accent hover:bg-chrome-raised"
                                            : "border-transparent text-chrome-text hover:bg-chrome-raised"), children: key === "context" ? t(`ribbon.${selection.kind}`, { id: selection.id }) : t(`ribbon.${key}`) }, key))) })] })] }), _jsxs("div", { ref: ribbon, role: "toolbar", "aria-label": t("command.label"), className: "flex h-commandbar shrink-0 items-stretch overflow-x-auto border-b border-border bg-surface [scrollbar-width:none]", children: [_jsxs(Group, { label: t("command.solve"), children: [_jsx(RunButton, { size: "sm", tour: "run" }), _jsx(Tool, { icon: StepForward, label: t("command.next"), title: t("command.next_help"), disabled: !next, onClick: () => next && goToNextInput(next, setSelection) })] }), canvas && tab === "home" && (_jsxs(_Fragment, { children: [_jsxs(Group, { label: t("studio.edit"), children: [_jsx(Tool, { icon: Copy, label: t("menu.copy"), title: "Ctrl+C", disabled: readOnly || !canvas.selected.length, onClick: canvas.copy }), _jsx(Tool, { icon: ClipboardPaste, label: t("menu.paste"), title: "Ctrl+V", disabled: readOnly || !canvas.canPaste, onClick: canvas.paste }), _jsx(Tool, { icon: CopyPlus, label: t("menu.duplicate"), title: "Ctrl+D", disabled: readOnly || !canvas.selected.length, onClick: canvas.duplicate }), _jsx(Tool, { icon: Trash2, label: t("menu.delete"), title: "Delete", disabled: readOnly || (!canvas.selected.length && !selection), onClick: canvas.remove })] }), _jsxs(Group, { label: t("steps.results"), children: [_jsx(Tool, { icon: Waves, label: t("dock.streams"), onClick: () => dock("streams") }), _jsx(Tool, { icon: ListChecks, label: t("dock.units"), onClick: () => dock("units") }), _jsx(Tool, { icon: TriangleAlert, label: t("dock.messages"), onClick: () => dock("messages") })] })] })), canvas && tab === "view" && (_jsxs(_Fragment, { children: [_jsxs(Group, { label: t("command.show"), children: [OVERLAYS.map((o) => {
                                        const on = workspace.overlays.includes(o);
                                        return (_jsx(Tool, { icon: OVERLAY_ICON[o], label: t(`flowsheet.specs.${o}`), pressed: on, onClick: () => setWorkspace({ overlays: OVERLAYS.filter((x) => (x === o ? !on : workspace.overlays.includes(x))) }) }, o));
                                    }), _jsx(Tool, { icon: Tag, label: t("command.names"), pressed: workspace.names, onClick: () => setWorkspace({ names: !workspace.names }) }), _jsx(SymbolMenu, {})] }), _jsxs(Group, { label: t("ribbon.drawing"), children: [_jsx(Tool, { icon: Grid3x3, label: t("command.grid"), pressed: workspace.grid, onClick: () => setWorkspace({ grid: !workspace.grid }) }), _jsx(Tool, { icon: Magnet, iconOnly: true, label: t("studio.snap"), pressed: workspace.snap, onClick: () => setWorkspace({ snap: !workspace.snap }) }), _jsx(Tool, { icon: Map, iconOnly: true, label: t("studio.map"), pressed: workspace.map, onClick: () => setWorkspace({ map: !workspace.map }) }), _jsx(Tool, { icon: Network, iconOnly: true, label: t("studio.arrange"), disabled: readOnly || !doc.units.length, onClick: canvas.arrange }), _jsx(Tool, { icon: Expand, iconOnly: true, label: t("studio.fit"), onClick: canvas.fit })] }), _jsxs(Group, { label: t("ribbon.panels"), children: [!compact && _jsx(Tool, { icon: PanelLeft, iconOnly: true, label: t("explorer.title"), pressed: workspace.navOpen, onClick: () => setWorkspace({ navOpen: !workspace.navOpen }) }), _jsx(Tool, { icon: PanelBottom, iconOnly: true, label: t("dock.label"), pressed: workspace.dockOpen, onClick: () => setWorkspace({ dockOpen: !workspace.dockOpen }) }), _jsx(Tool, { icon: PanelRight, iconOnly: true, label: t("ribbon.right"), pressed: canvas.sideOpen, onClick: canvas.toggleSide }), _jsx(Tool, { icon: Maximize2, iconOnly: true, label: t("studio.focus"), onClick: canvas.toggleFocus })] })] })), canvas && tab === "context" && (_jsxs(_Fragment, { children: [_jsxs(Group, { label: t("ribbon.open"), children: [_jsx(Tool, { icon: Settings2, label: t("menu.settings"), onClick: canvas.settings }), _jsx(Tool, { icon: ListChecks, label: t("menu.results"), disabled: !results, onClick: canvas.results }), selection?.kind === "unit" && _jsx(Tool, { icon: Shapes, label: t("menu.drawing"), onClick: canvas.drawing })] }), _jsxs(Group, { label: t("studio.edit"), children: [selection?.kind === "unit" && _jsxs(_Fragment, { children: [_jsx(Tool, { icon: Copy, label: t("menu.copy"), title: "Ctrl+C", disabled: readOnly, onClick: canvas.copy }), _jsx(Tool, { icon: CopyPlus, label: t("menu.duplicate"), title: "Ctrl+D", disabled: readOnly, onClick: canvas.duplicate })] }), _jsx(Tool, { icon: Trash2, label: t("menu.delete"), title: "Delete", disabled: readOnly, onClick: canvas.remove })] })] })), tab === "home" && (_jsxs(Group, { label: t("command.report"), children: [_jsx(Tool, { icon: Download, label: "CSV", title: t("csv.export"), disabled: !results, onClick: () => results && downloadCsv(doc, results, t, units, lang) }), _jsx(Tool, { icon: FileText, label: "PDF", title: t("report.pdf"), disabled: !results, onClick: () => results && run.state === "done" && void exportReport("pdf", doc, results, run.issues, t, units, lang) }), _jsx(Tool, { icon: FileType, label: "Word", title: t("report.docx"), disabled: !results, onClick: () => results && run.state === "done" && void exportReport("docx", doc, results, run.issues, t, units, lang) })] })), overflow && _jsx("button", { type: "button", className: "ribbon-more", "aria-label": t("studio.scroll"), title: t("studio.scroll"), onClick: () => {
                            const el = ribbon.current;
                            el.scrollLeft = atEnd ? 0 : el.scrollLeft + el.clientWidth * 0.8;
                        }, children: atEnd ? _jsx(ChevronLeft, { size: 17 }) : _jsx(ChevronRight, { size: 17 }) })] })] }));
}
