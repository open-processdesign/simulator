import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { propertyRows } from "./streamProperties";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";
/** Rows the user can leave out, in table order: state, mole fractions, then the properties the results have. */
export const STATE_ROWS = ["temperature", "pressure", "molar_flow", "vapor_fraction", "mole_fractions"];
export const rowKeys = (results, doc) => [...STATE_ROWS, ...new Set(propertyRows(results.streams, doc.components).map((r) => r.key))];
/**
 * CHEMCAD-style stream table: one column per stream, rows for state and composition.
 * Numbers are monospaced, right-aligned, with units (DESIGN_SYSTEM.md → Numbers).
 */
export function StreamTable({ results, doc, compact = false }) {
    const { t, i18n } = useTranslation();
    const { selection, setSelection } = useSelection();
    const lang = i18n.resolvedLanguage;
    const ids = doc.streams.map((s) => s.id).filter((id) => results.streams[id]);
    const units = useUnits();
    const fmt = (v, digits) => (v === undefined ? "–" : formatNumber(v, lang, digits));
    const q = (name, v) => (v === undefined ? "–" : formatNumber(units.toDisplay(name, v), lang, units.digits(name)));
    const { hiddenRows } = useWorkspace();
    const all = [
        { label: t("results.from_to"), cell: (id) => { const s = doc.streams.find((x) => x.id === id); return `${s.from.unit} → ${s.to.unit}`; } },
        { key: "temperature", label: t("flowsheet.specs.temperature"), unit: units.unit("temperature"), cell: (id) => q("temperature", results.streams[id].temperature?.value) },
        { key: "pressure", label: t("flowsheet.specs.pressure"), unit: units.unit("pressure"), cell: (id) => q("pressure", results.streams[id].pressure?.value) },
        { key: "molar_flow", label: t("flowsheet.specs.molar_flow"), unit: units.unit("molar_flow"), cell: (id) => q("molar_flow", results.streams[id].molar_flow?.value) },
        { key: "vapor_fraction", label: t("flowsheet.specs.vapor_fraction"), unit: "–", cell: (id) => fmt(results.streams[id].vapor_fraction?.value, 4) },
        ...doc.components.map((c) => ({
            key: "mole_fractions",
            label: `x ${c.name}`,
            unit: "–",
            cell: (id) => fmt(results.streams[id].mole_fractions?.[c.id], 4),
        })),
        // The strip under the canvas stays short; the Results view has every property.
        ...(compact ? [] : propertyRows(results.streams, doc.components).map((r) => ({
            key: r.key,
            label: t(`properties.${r.key}`, { name: r.component?.name }),
            unit: r.quantity ? units.unit(r.quantity) : "–",
            cell: (id) => (r.quantity ? q(r.quantity, r.value(id)) : fmt(r.value(id), 4)),
        }))),
    ];
    const rows = compact ? all : all.filter((r) => !r.key || !hiddenRows.includes(r.key));
    return (_jsxs("table", { "aria-label": t("results.stream_table"), className: cn("w-full text-sm", compact && "text-xs"), children: [_jsx("thead", { className: "sticky top-0 bg-surface-muted text-muted", children: _jsxs("tr", { children: [_jsx("th", { scope: "col", className: "px-3 py-1.5 text-left font-medium", children: t("flowsheet.stream") }), _jsx("th", { scope: "col", className: "px-2 py-1.5 text-left font-medium", children: t("results.unit_col") }), ids.map((id) => (_jsx("th", { scope: "col", className: "num px-3 py-1.5 text-right font-medium", children: _jsx("button", { type: "button", onClick: () => showOnCanvas(setSelection, { kind: "stream", id }), className: cn("rounded-sm px-1 hover:text-accent", selection?.kind === "stream" && selection.id === id && "bg-accent-soft text-accent"), children: id }) }, id)))] }) }), _jsx("tbody", { children: rows.map((r) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("th", { scope: "row", className: "whitespace-nowrap px-3 py-1 text-left font-normal", children: r.label }), _jsx("td", { className: "num px-2 py-1 text-muted", children: r.unit ?? "" }), ids.map((id) => (_jsx("td", { className: "num whitespace-nowrap px-3 py-1 text-right", children: r.cell(id) }, id)))] }, r.label))) })] }));
}
