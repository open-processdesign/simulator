import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDraftText } from "@/components/useDraftText";
import { cn } from "@/lib/utils";
import { parseNumber } from "@/lib/format";
import { useEngine } from "@/engine/EngineProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { suggestPackage, maxPressure } from "@/thermo/suggest";
import { HENRY_PACKAGES, HenryGases } from "@/thermo/HenryGases";
import { ThermoSuggestion } from "@/thermo/ThermoSuggestion";
/** Property methods offered in the demo; must match the reference engine's capabilities. */
const PACKAGES = [
    { id: "IDEAL", available: true },
    { id: "PR", available: true },
    { id: "SRK", available: true },
    { id: "PCSAFT", available: true },
    { id: "CPA", available: true },
    { id: "NRTL", available: true },
    { id: "WILSON", available: true },
    { id: "UNIQUAC", available: true },
    { id: "UNIFAC", available: true },
    { id: "UNIFAC_DORTMUND", available: true },
    { id: "IAPWS97", available: true },
];
const SOURCE_STYLE = {
    database: "bg-surface-muted text-muted",
    estimated: "bg-surface-muted text-muted",
    user: "bg-accent-soft text-accent",
    missing: "bg-surface-muted text-warn",
};
/** Step 2: property method and binary interaction parameters. */
export function ThermoPage() {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const pkg = doc.thermo.package;
    const rows = useBinaryRows();
    const suggestion = suggestPackage(doc.components, maxPressure(doc));
    const columns = COLUMNS[pkg];
    const missingPairs = rows && columns ? pairs(rows, columns).filter((p) => p.source === "missing").length : 0;
    return (_jsxs("div", { className: "mx-auto flex max-w-4xl flex-col gap-6 px-6 py-8", children: [_jsx("h1", { className: "font-display text-2xl font-medium", children: t("pages.thermo.title") }), suggestion && _jsx(ThermoSuggestion, { suggestion: suggestion, current: pkg, henry: doc.thermo.henry_components ?? [], missingPairs: missingPairs, onUse: (id, henry) => dispatch({ type: "set_package", package: id, ...(henry ? { henry } : {}) }) }), _jsxs("fieldset", { className: "flex flex-col gap-2", children: [_jsx("legend", { className: "mb-2 text-sm font-medium", children: t("thermo.package_label") }), _jsx("div", { className: "grid grid-cols-1 gap-2 sm:grid-cols-2", children: PACKAGES.map(({ id, available }) => (_jsxs("label", { className: cn("flex cursor-pointer gap-3 rounded-md border bg-surface p-3", pkg === id ? "border-accent bg-accent-soft" : "border-border", !available && "cursor-not-allowed opacity-60"), children: [_jsx("input", { type: "radio", name: "thermo-package", value: id, checked: pkg === id, disabled: !available, onChange: () => dispatch({ type: "set_package", package: id }), className: "mt-1 accent-[var(--opd-accent)]" }), _jsxs("span", { className: "flex flex-col gap-0.5", children: [_jsxs("span", { className: "text-sm font-medium", children: [t(`thermo.packages.${id}.name`), !available && _jsx("span", { className: "ml-2 text-xs font-normal text-muted", children: t("thermo.coming_later") }), suggestion?.package === id && (_jsx("span", { className: "ml-2 rounded-sm bg-accent-soft px-1.5 py-0.5 text-xs font-normal text-accent", children: t("thermo.suggest.badge") }))] }), _jsx("span", { className: "text-xs text-muted", children: t(`thermo.packages.${id}.hint`) })] })] }, id))) })] }), HENRY_PACKAGES.includes(pkg) && doc.components.length > 1 && _jsx(HenryGases, { rows: rows }), _jsx(BinaryParameters, { rows: rows })] }));
}
const COLUMNS = {
    PR: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
    SRK: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
    PCSAFT: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
    CPA: [{ name: "kij", direction: "pair", label: "k_ij", digits: 4 }],
    NRTL: [
        { name: "nrtl_b", direction: "ij", label: "b_ij [K]", digits: 2 },
        { name: "nrtl_b", direction: "ji", label: "b_ji [K]", digits: 2 },
        { name: "nrtl_alpha", direction: "pair", label: "α_ij", digits: 4 },
    ],
    WILSON: [
        { name: "wilson_a", direction: "ij", label: "a_ij", digits: 4 },
        { name: "wilson_a", direction: "ji", label: "a_ji", digits: 4 },
        { name: "wilson_b", direction: "ij", label: "b_ij [K]", digits: 2 },
        { name: "wilson_b", direction: "ji", label: "b_ji [K]", digits: 2 },
    ],
    UNIQUAC: [
        { name: "uniquac_b", direction: "ij", label: "b_ij [K]", digits: 2 },
        { name: "uniquac_b", direction: "ji", label: "b_ji [K]", digits: 2 },
    ],
};
/** Locale key with the package suffix for activity-coefficient methods (e.g. `_nrtl`). */
function keyFor(base, pkg) {
    return pkg === "NRTL" || pkg === "WILSON" || pkg === "UNIQUAC" ? `${base}_${pkg.toLowerCase()}` : base;
}
/** Group engine rows by component pair; the pair's source is user > missing > database. */
function pairs(rows, columns) {
    const out = [];
    for (const row of rows) {
        if (row.name.startsWith("henry_"))
            continue; // shown with the dissolved gases
        if (out.some((p) => (p.a === row.i && p.b === row.j) || (p.a === row.j && p.b === row.i)))
            continue;
        const [a, b] = [row.i, row.j];
        const cells = columns.map((c) => rows.find((r) => r.name === c.name && (c.direction === "pair" ? (r.i === a && r.j === b) || (r.i === b && r.j === a)
            : c.direction === "ij" ? r.i === a && r.j === b : r.i === b && r.j === a)));
        const sources = cells.map((c) => c?.source);
        const source = sources.includes("user") ? "user" : sources.includes("missing") ? "missing" : (sources[0] ?? "missing");
        out.push({ a, b, cells, source, reference: cells.find((c) => c?.reference)?.reference });
    }
    return out;
}
/** Binary-parameter rows of the current property method from the engine (null while loading). */
function useBinaryRows() {
    const { doc } = useFlowsheet();
    const { status, client } = useEngine();
    const [rows, setRows] = useState(null);
    const n = doc.components.length;
    const columns = COLUMNS[doc.thermo.package];
    useEffect(() => {
        if (!columns || n < 2 || status.state !== "ready" || !client) {
            setRows(null);
            return;
        }
        let alive = true;
        client
            .binaryParameters({ components: doc.components, thermo: doc.thermo })
            .then((r) => alive && setRows(r))
            .catch(() => alive && setRows(null));
        return () => {
            alive = false;
        };
    }, [client, status.state, columns, n, doc.components, doc.thermo]);
    return rows;
}
function BinaryParameters({ rows }) {
    const { t, i18n } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const { status } = useEngine();
    const pkg = doc.thermo.package;
    const n = doc.components.length;
    const columns = COLUMNS[pkg];
    const name = (id) => doc.components.find((c) => c.id === id)?.name ?? id;
    const grouped = rows && columns ? pairs(rows, columns) : null;
    return (_jsxs("section", { className: "flex flex-col gap-2", children: [_jsx("h2", { className: "text-base font-semibold", children: t(keyFor("thermo.binary_title", pkg)) }), !columns ? (_jsx("p", { className: "text-sm text-muted", children: t(pkg === "IDEAL" ? "thermo.binary_not_needed"
                    : pkg === "IAPWS97" ? "thermo.water_parameters" : "thermo.group_parameters") })) : n < 2 ? (_jsx("p", { className: "text-sm text-muted", children: t("thermo.binary_need_two") })) : !grouped ? (_jsx("p", { className: "text-sm text-muted", children: status.state === "failed" ? t("engine.failed") : t("thermo.binary_waiting") })) : grouped.length === 0 ? (_jsx("p", { className: "text-sm text-muted", children: t("thermo.henry.no_pairs") })) : (_jsxs(_Fragment, { children: [_jsxs("table", { className: "w-full overflow-hidden rounded-md border border-border bg-surface text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-left text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-1.5 font-medium", children: t("thermo.pair") }), columns.map((c) => (_jsx("th", { className: "num px-3 py-1.5 text-right font-medium", children: c.label }, c.label))), _jsx("th", { className: "px-3 py-1.5 font-medium", children: t("thermo.source") }), _jsx("th", { className: "w-10" })] }) }), _jsx("tbody", { children: grouped.map((p) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "px-3 py-1", children: `${name(p.a)} – ${name(p.b)}` }), columns.map((c, k) => {
                                            const cell = p.cells[k];
                                            const [i, j] = c.direction === "ji" ? [p.b, p.a] : [p.a, p.b];
                                            return (_jsx("td", { className: "px-3 py-1 text-right", children: cell && (_jsx(ParamInput, { label: t("thermo.edit_param", { param: c.label, i: name(i), j: name(j) }), value: cell.value, digits: c.digits, lang: i18n.resolvedLanguage, onSet: (value) => dispatch({ type: "set_binary", i, j, name: c.name, value, directional: c.direction !== "pair" }) })) }, c.label));
                                        }), _jsx("td", { className: "px-3 py-1", children: _jsx("span", { title: p.reference, className: cn("rounded-sm px-1.5 py-0.5 text-xs", SOURCE_STYLE[p.source] ?? "bg-surface-muted text-muted"), children: t(`thermo.sources.${p.source}`) }) }), _jsx("td", { className: "px-1 text-right", children: p.source === "user" && (_jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("thermo.reset"), title: t("thermo.reset"), onClick: () => dispatch({ type: "clear_pair", i: p.a, j: p.b }), children: _jsx(RotateCcw, { "aria-hidden": true }) })) })] }, `${p.a}|${p.b}`))) })] }), grouped.some((p) => p.source === "missing") && (_jsx("p", { className: "text-xs text-warn", children: t(keyFor("thermo.missing_note", pkg)) })), _jsx("p", { className: "text-xs text-subtle", children: t(pkg === "PCSAFT" || pkg === "CPA" ? `thermo.database_note_${pkg.toLowerCase()}` : keyFor("thermo.database_note", pkg)) })] }))] }));
}
export function ParamInput({ label, value, digits, lang, onSet }) {
    // Without thousands separators, which cannot be read back.
    const show = (v) => v.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false });
    const shown = show(value);
    const [text, setText] = useDraftText(shown);
    const invalid = parseNumber(text) === null;
    const commit = () => {
        const parsed = parseNumber(text);
        if (parsed === null)
            return setText(shown);
        if (show(parsed) !== shown)
            onSet(parsed);
    };
    return (_jsx("input", { "aria-label": label, "aria-invalid": invalid, inputMode: "decimal", value: text, onChange: (e) => setText(e.target.value), onBlur: commit, onKeyDown: (e) => e.key === "Enter" && e.target.blur(), className: cn("num h-7 w-24 rounded-sm border bg-surface px-2 text-right text-sm", invalid ? "border-error" : "border-border-strong") }));
}
