import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import { DataTables } from "./DataTable";
import { IssueList } from "@/results/IssueList";
import { useUnits } from "@/units/UnitSetProvider";
/** Runs one calculation in the engine; a later answer never replaces a newer one. */
export function useCalculation(name) {
    const { client, status } = useEngine();
    const [outcome, setOutcome] = useState({ state: "idle" });
    const run = async (doc, request) => {
        if (!client)
            return;
        setOutcome({ state: "running" });
        try {
            const result = await client.calculate(name, doc, request);
            setOutcome({ state: "done", result });
            return result;
        }
        catch (error) {
            setOutcome({ state: "failed", error: String(error) });
        }
    };
    return { outcome, run, ready: status.state === "ready" && outcome.state !== "running" };
}
const same = (v) => v;
/** The rows of two columns where both have a value. */
export function pointsOf(x, y, showX = same, showY = same) {
    return x.values.flatMap((v, k) => {
        const w = y.values[k];
        return v == null || w == null ? [] : [[showX(v), showY(w)]];
    });
}
/** Compositions, one row per point, from the named columns. */
export const rowsOf = (columns, names) => columns[names[0]].values.map((_, k) => names.map((n) => columns[n].values[k] ?? 0));
/** Inputs on the left, the answer on the right. */
export function ToolLayout({ inputs, outcome, ready, onRun, blocked, idle, action, children }) {
    const { t } = useTranslation();
    return (_jsxs("div", { className: "flex flex-col items-start gap-5 xl:flex-row", children: [_jsxs("form", { className: "flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[23rem]", onSubmit: (e) => { e.preventDefault(); onRun(); }, children: [inputs, blocked && _jsx("p", { className: "text-sm text-muted", children: blocked }), _jsx(Button, { type: "submit", className: "mt-1 self-end", disabled: !ready || !!blocked, children: action ?? t("analysis.calculate") })] }), _jsxs("section", { "aria-live": "polite", className: "flex w-full min-w-0 flex-1 flex-col gap-4", children: [outcome.state === "idle" && _jsx("p", { className: "text-sm text-muted", children: idle ?? t("analysis.idle") }), outcome.state === "running" && _jsx("p", { className: "text-sm text-muted", children: t("run.running") }), outcome.state === "failed" && _jsx("p", { role: "alert", className: "text-sm text-error", children: t("results.engine_error", { error: outcome.error }) }), outcome.state === "done" && (_jsxs(_Fragment, { children: [outcome.result.issues.length > 0 && _jsx(IssueList, { issues: outcome.result.issues }), outcome.result.ok && children(outcome.result), outcome.result.ok && _jsx(DataTables, { result: outcome.result })] }))] })] }));
}
export function Card({ title, children }) {
    return (_jsxs("section", { "aria-label": title, className: "flex flex-col gap-3 rounded-md border border-border bg-surface p-4", children: [title && _jsx("h2", { className: "text-sm font-semibold", children: title }), children] }));
}
export function Choice({ label, value, options, onChange }) {
    return (_jsxs("label", { className: "flex items-center justify-between gap-2 text-sm text-muted", children: [label, _jsx("select", { value: value, onChange: (e) => onChange(e.target.value), className: "h-7 w-44 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text", children: options.map((o) => _jsx("option", { value: o.value, children: o.label }, o.value)) })] }));
}
/** The main numbers of an answer; `kind` is a unit kind or OPD name. */
export function KeyFigures({ items }) {
    const { i18n } = useTranslation();
    const units = useUnits();
    return (_jsx("dl", { className: "grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-surface lg:grid-cols-4", children: items.map((f) => (_jsxs("div", { className: "px-4 py-3 shadow-[0_0_0_1px_var(--opd-border)]", children: [_jsx("dt", { className: "text-xs text-muted", children: f.label }), _jsxs("dd", { className: "num mt-0.5 text-lg", children: [f.value === null ? "–" : formatNumber(units.toDisplay(f.kind, f.value), i18n.resolvedLanguage, f.digits ?? units.digits(f.kind)), f.value !== null && units.unit(f.kind) !== "–" && _jsx("span", { className: "ml-1 text-xs text-muted", children: units.unit(f.kind) })] })] }, f.label))) }));
}
export function ValueTable({ columns, rows }) {
    const { i18n } = useTranslation();
    const units = useUnits();
    return (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "border-b border-border text-xs text-muted", children: _jsx("tr", { children: columns.map((c) => (_jsxs("th", { className: "px-2 py-1.5 text-right font-medium", children: [c.label, units.unit(c.kind) !== "–" && ` [${units.unit(c.kind)}]`] }, c.label))) }) }), _jsx("tbody", { children: rows.map((row, k) => (_jsx("tr", { className: "border-b border-border last:border-b-0", children: row.map((v, j) => (_jsx("td", { className: "num px-2 py-1 text-right", children: v === null ? "–" : formatNumber(units.toDisplay(columns[j].kind, v), i18n.resolvedLanguage, columns[j].digits ?? units.digits(columns[j].kind)) }, j))) }, k))) })] }) }));
}
