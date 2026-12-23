import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Download } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { downloadText, tableCsv } from "@/results/csv";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
/** Display kind of an SI unit; other units are shown as they are. */
const KIND = { K: "temperature", Pa: "pressure", "1": "number", s: "time", m3: "volume", J: "energy", mol: "amount",
    W: "power", "J/mol": "molar_energy", "J/(mol*K)": "molar_heat_capacity", "mol/m3": "molar_density", "Pa*s": "viscosity", "W/(m*K)": "conductivity", "N/m": "surface_tension",
    "kg/s": "mass_flow", "kg/mol": "molar_mass", "kg/m3": "density", m: "length",
    "W/(m2*K)": "htc", USD: "money", kg: "emission" };
const DIFFERENCE = { driving_force: "temperature_difference", pressure_drop: "pressure_difference" };
/** Columns below each other: one block per curve, with its number in front. */
function stack(blocks, key) {
    const names = Object.keys(blocks[0]);
    const sizes = blocks.map((b) => b[names[0]].values.length);
    return [{ key, column: { unit: "1", values: sizes.flatMap((n, k) => Array(n).fill(k + 1)) } },
        ...names.map((name) => ({ key: name, column: { unit: blocks[0][name].unit, values: blocks.flatMap((b) => b[name].values) } }))];
}
/** Records with the same fields as columns; quantities give their unit. */
function turn(rows) {
    const isQuantity = (v) => typeof v === "object" && v !== null && "value" in v;
    const keys = [...new Set(rows.flatMap((row) => Object.keys(row)))].filter((key) => key !== "id" && rows.every((row) => typeof row[key] !== "boolean"));
    return keys.flatMap((key) => {
        const cells = rows.map((row) => row[key]);
        const units = cells.map((v) => (isQuantity(v) ? v.unit : null));
        const mixed = new Set(units.filter(Boolean)).size > 1; // sizes in kW, m² and m³: the unit goes in a column of its own
        const values = cells.map((v) => (isQuantity(v) ? v.value : typeof v === "number" || typeof v === "string" ? v : null));
        return [{ key, column: { unit: mixed ? "1" : units.find(Boolean) ?? "1", values } }, ...(mixed ? [{ key: `${key}_unit`, column: { unit: "1", values: units } }] : [])];
    });
}
/** Every series of an answer as tables. */
export function tablesOf(result) {
    const tables = [];
    const add = (columns) => {
        if (columns && Object.keys(columns).length)
            tables.push(Object.entries(columns).map(([key, column]) => ({ key, column })));
    };
    add(result.columns);
    add(result.extraction?.columns);
    if (result.curves?.length)
        tables.push(stack(result.curves.map((c) => c.columns), "curve"));
    if (result.boiling_tie_lines?.length)
        tables.push(stack(result.boiling_tie_lines, "region"));
    for (const rows of [result.effects, result.loads, result.equipment])
        if (rows?.length)
            tables.push(turn(rows));
    return tables;
}
/** The numbers behind the charts, closed until asked for, with a CSV download. */
export function DataTables({ result }) {
    const { t, i18n } = useTranslation();
    const { doc } = useFlowsheet();
    const units = useUnits();
    const [open, setOpen] = useState(false);
    const lang = i18n.resolvedLanguage;
    const tables = tablesOf(result);
    if (!tables.length)
        return null;
    const label = (key) => {
        const component = doc.components.filter((c) => key.endsWith(`_${c.id}`)).sort((a, b) => b.id.length - a.id.length)[0];
        return component ? `${t(`analysis.columns.${key.slice(0, -component.id.length - 1)}`)} ${component.name}` : t(`analysis.columns.${key}`);
    };
    /** Names the engine gives as codes. */
    const word = (key, v) => ({ result: () => t(`flowsheet.specs.${v}`), utility: () => t(`analysis.utilities.names.${v}`), kind: () => t(`analysis.utilities.${v}`),
        equipment: () => t(`analysis.costs.names.${v}`), material: () => t(`analysis.costs.${v}`) }[key]?.() ?? v);
    const shown = tables.map((table) => {
        const parts = table.map(({ key, column }) => {
            const kind = DIFFERENCE[key] ?? KIND[column.unit];
            const unit = kind ? units.unit(kind) : column.unit;
            return { header: (column.label ?? label(key)) + (unit === "–" ? "" : ` [${unit}]`), values: column.values.map((v) => (typeof v === "string" ? word(key, v) : v === null || !kind ? v : units.toDisplay(kind, v))) };
        });
        // Series of different length stand side by side; the shorter ones end earlier.
        const rows = Array.from({ length: Math.max(...parts.map((p) => p.values.length)) }, (_, k) => parts.map((p) => p.values[k] ?? null));
        return { headers: parts.map((p) => p.header), rows };
    });
    return (_jsxs("details", { className: "rounded-md border border-border bg-surface p-4", onToggle: (e) => setOpen(e.currentTarget.open), children: [_jsx("summary", { className: "cursor-pointer text-sm font-semibold", children: t("analysis.table") }), open && (_jsxs("div", { className: "mt-3 flex flex-col gap-4", children: [_jsxs(Button, { type: "button", variant: "secondary", size: "sm", className: "self-start", onClick: () => downloadText(tableCsv(shown, lang), "analysis.csv"), children: [_jsx(Download, { "aria-hidden": true }), t("analysis.csv")] }), shown.map(({ headers, rows }, k) => (_jsx("div", { className: "max-h-96 overflow-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "sticky top-0 bg-surface text-xs text-muted", children: _jsx("tr", { children: headers.map((h) => _jsx("th", { className: "px-2 py-1.5 text-right font-medium", children: h }, h)) }) }), _jsx("tbody", { children: rows.map((row, r) => (_jsx("tr", { className: "border-t border-border", children: row.map((v, j) => _jsx("td", { className: "num px-2 py-1 text-right", children: typeof v === "number" ? v.toLocaleString(lang, { maximumSignificantDigits: 5 }) : v ?? "–" }, j)) }, r))) })] }) }, k)))] }))] }));
}
