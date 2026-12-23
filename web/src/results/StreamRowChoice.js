import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { STATE_ROWS, rowKeys } from "./StreamTable";
/** Which rows the stream table shows (T140B). Files, CSV and reports always keep every value. */
export function StreamRowChoice({ results, doc }) {
    const { t } = useTranslation();
    const { hiddenRows } = useWorkspace();
    const label = (key) => key === "mole_fractions" ? t("flowsheet.composition") : key === "mass_fraction" ? t("flowsheet.composition_mass")
        : t(STATE_ROWS.includes(key) ? `flowsheet.specs.${key}` : `properties.${key}`);
    return (_jsxs("details", { className: "text-sm", children: [_jsx("summary", { className: "w-fit cursor-pointer text-muted hover:text-text", children: t("results.rows") }), _jsx("div", { className: "mt-2 flex flex-wrap gap-x-4 gap-y-1 rounded-md border border-border bg-surface p-3", children: rowKeys(results, doc).map((key) => (_jsxs("label", { className: "flex items-center gap-1.5", children: [_jsx("input", { type: "checkbox", checked: !hiddenRows.includes(key), className: "accent-[var(--opd-accent)]", onChange: (e) => setWorkspace({ hiddenRows: e.target.checked ? hiddenRows.filter((k) => k !== key) : [...hiddenRows, key] }) }), label(key)] }, key))) })] }));
}
