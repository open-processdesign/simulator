import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useUnits } from "@/units/UnitSetProvider";
import { formatNumber } from "@/lib/format";
import { TRACE_STEPS, traceKind } from "./traceCatalog";
/**
 * "Show the calculation" (T130): the steps the engine took for one unit, with the
 * equation, the numbers it used and the result. All numbers come from `results.traces`.
 */
export function TraceSection({ traces, doc }) {
    const { t } = useTranslation();
    const ids = Object.keys(traces);
    const [selected, setSelected] = useState(ids[0]);
    const active = traces[selected] ? selected : ids[0];
    const current = traces[active];
    const typeOf = (id) => doc.units.find((u) => u.id === id)?.type ?? "";
    return (_jsxs("section", { className: "flex flex-col gap-3", "aria-labelledby": "trace-heading", children: [_jsxs("div", { className: "flex flex-col gap-1", children: [_jsx("h2", { id: "trace-heading", className: "text-base font-semibold", children: t("trace.title") }), _jsx("p", { className: "text-sm text-muted", children: t("trace.intro") })] }), _jsx("div", { role: "tablist", "aria-label": t("trace.units"), className: "flex flex-wrap gap-1", children: ids.map((id) => (_jsxs("button", { role: "tab", "aria-selected": id === active, onClick: () => setSelected(id), className: `num rounded-md border px-2 py-1 text-sm ${id === active ? "border-accent bg-accent-soft text-text" : "border-border text-muted hover:text-text"}`, children: [id, " ", _jsx("span", { className: "font-sans text-xs text-subtle", children: t(`units.${typeOf(id)}`, { defaultValue: "" }) })] }, id))) }), current && _jsx(TraceView, { id: active, trace: current })] }));
}
export function TraceView({ id, trace }) {
    const { t } = useTranslation();
    return (_jsxs("div", { role: "tabpanel", "aria-label": t("trace.for_unit", { id }), className: "rounded-md border border-border bg-surface p-4", children: [_jsx("ol", { className: "flex flex-col gap-4", children: trace.steps.map((step, n) => (_jsx(TraceStepView, { step: step, n: n + 1 }, `${step.key}-${n}`))) }), trace.references && trace.references.length > 0 && (_jsxs("div", { className: "mt-4 border-t border-border pt-3", children: [_jsx("h3", { className: "text-xs font-semibold uppercase tracking-wide text-muted", children: t("trace.references") }), _jsx("ul", { className: "mt-1 list-disc pl-5 text-xs text-muted", children: trace.references.map((r) => _jsx("li", { children: t(`trace.refs.${r}`, { defaultValue: r }) }, r)) })] }))] }));
}
function TraceStepView({ step, n }) {
    const { t, i18n } = useTranslation();
    const lang = i18n.resolvedLanguage;
    const units = useUnits();
    const info = TRACE_STEPS[step.key];
    const show = (name, unit, value) => {
        const kind = traceKind(name, unit);
        const v = units.toDisplay(kind, value);
        const text = kind === "fraction" && v !== 0 && Math.abs(v) < 1e-3
            ? v.toExponential(3).replace(".", lang === "tr" ? "," : ".")
            : formatNumber(v, lang, units.digits(kind));
        return { text, unit: units.unit(kind) };
    };
    const label = (name) => t(`trace.values.${name}`, { defaultValue: name });
    return (_jsxs("li", { className: "flex flex-col gap-2", children: [_jsxs("h3", { className: "text-sm font-semibold", children: [_jsxs("span", { className: "num text-accent", children: [n, "."] }), " ", t(`trace.steps.${step.key}.title`, { defaultValue: step.key })] }), _jsx("p", { className: "text-sm text-muted", children: t(`trace.steps.${step.key}.text`, { defaultValue: "" }) }), info && _jsx("p", { className: "num rounded bg-surface-muted px-2 py-1 text-sm", "aria-label": t("trace.equation"), children: info.equation }), step.values && Object.keys(step.values).length > 0 && (_jsx("dl", { className: "grid grid-cols-[auto_auto_auto] justify-start gap-x-3 text-sm", children: Object.entries(step.values).map(([name, q]) => {
                    const shown = show(name, q.unit, q.value);
                    return (_jsxs("div", { className: "contents", children: [_jsx("dt", { className: "text-muted", children: label(name) }), _jsx("dd", { className: "num text-right", children: shown.text }), _jsx("dd", { className: "num text-xs leading-5 text-muted", children: shown.unit })] }, name));
                }) })), step.table && (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "text-sm", "aria-label": t(`trace.steps.${step.key}.title`, { defaultValue: step.key }), children: [_jsx("thead", { children: _jsxs("tr", { className: "text-left text-muted", children: [_jsx("th", { className: "pr-4 font-normal", children: t(`trace.rows.${info?.rows ?? "component"}`) }), step.table.columns.map((c) => (_jsxs("th", { className: "pr-4 text-right font-normal", children: [label(c.name), units.unit(traceKind(c.name, c.unit)) !== "–" ? ` [${units.unit(traceKind(c.name, c.unit))}]` : ""] }, c.name)))] }) }), _jsx("tbody", { children: step.table.rows.map((row) => (_jsxs("tr", { children: [_jsx("th", { scope: "row", className: "num pr-4 text-left font-normal", children: row.label }), row.values.map((v, k) => (_jsx("td", { className: "num pr-4 text-right", children: show(step.table.columns[k].name, step.table.columns[k].unit, v).text }, k)))] }, row.label))) })] }) }))] }));
}
