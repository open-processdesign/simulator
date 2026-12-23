import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { STATUS_DOT } from "./UnitNode";
import { unitStatus } from "./useIssues";
/** A branch is ticked once its part of the case is complete. */
function Branch({ title, count, done, children }) {
    const { t } = useTranslation();
    return (_jsxs("details", { open: true, className: "group", children: [_jsxs("summary", { className: "flex cursor-pointer items-center gap-1.5 rounded-sm px-2 py-1 text-sm font-medium hover:bg-surface-muted", children: [title, count !== undefined && _jsx("span", { className: "num text-xs font-normal text-muted", children: count }), done !== undefined && (_jsx("span", { role: "img", "aria-label": t(done ? "explorer.complete" : "explorer.incomplete"), title: t(done ? "explorer.complete" : "explorer.incomplete"), className: cn("ml-auto flex size-4 items-center justify-center rounded-full border", done ? "border-ok text-ok" : "border-border-strong"), children: done && _jsx(Check, { "aria-hidden": true, className: "size-3" }) }))] }), _jsx("ul", { className: "ml-3 border-l border-border pl-1", children: children })] }));
}
/** Everything in the case as a tree (T162): components, property method, units and streams. */
export function Explorer({ issues }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const { run, stale } = useRun();
    const { selection, setSelection, setSettings } = useSelection();
    const solved = run.state === "done" && !stale && run.converged;
    const row = "flex w-full items-center gap-2 rounded-sm px-2 py-0.5 text-left text-xs leading-5 hover:bg-surface-muted";
    const item = (target, detail, lead) => {
        const active = selection?.kind === target.kind && selection.id === target.id;
        return (_jsx("li", { children: _jsxs("button", { type: "button", "aria-current": active || undefined, onClick: () => showOnCanvas(setSelection, target), onDoubleClick: () => setSettings(target), className: cn(row, active && "bg-accent-soft"), children: [lead, _jsx("span", { className: "num shrink-0 font-medium", children: target.id }), _jsx("span", { className: "truncate text-muted", children: detail })] }) }, target.id));
    };
    return (_jsxs("div", { className: "flex flex-col gap-1 overflow-y-auto p-2", children: [_jsx(Branch, { title: t("steps.components"), count: doc.components.length, done: doc.components.length > 0, children: doc.components.map((c) => _jsx("li", { children: _jsx("a", { href: "#/components", className: cn(row, "no-underline"), children: c.name }) }, c.id)) }), _jsx(Branch, { title: t("steps.thermo"), done: doc.components.length > 0, children: _jsx("li", { children: _jsx("a", { href: "#/thermo", className: cn(row, "num no-underline"), children: doc.thermo.package }) }) }), _jsx(Branch, { title: t("run.units"), count: doc.units.length, done: doc.units.length > 0 && !!issues && !issues.some((i) => i.severity === "error"), children: doc.units.map((u) => {
                    const input = unitStatus(u.id, doc, issues);
                    const status = solved && input === "ok" ? "solved" : input;
                    return item({ kind: "unit", id: u.id }, u.label || t(`units.${u.type}`), _jsx("span", { role: "img", "aria-label": t(`flowsheet.status.${status}`), title: t(`flowsheet.status.${status}`), className: cn("size-2 shrink-0 rounded-full", STATUS_DOT[status]) }));
                }) }), _jsx(Branch, { title: t("run.streams"), count: doc.streams.length, children: doc.streams.map((s) => item({ kind: "stream", id: s.id }, `${s.from.unit} → ${s.to.unit}`)) }), _jsxs(Branch, { title: t("steps.results"), done: solved, children: [_jsx("li", { children: _jsx("a", { href: "#/results", className: cn(row, "no-underline"), children: t("results.stream_table") }) }), _jsx("li", { children: _jsx("a", { href: "#/results", className: cn(row, "no-underline"), children: t("results.unit_results") }) })] })] }));
}
