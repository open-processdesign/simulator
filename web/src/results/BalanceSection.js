import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { useUnits } from "@/units/UnitSetProvider";
import { balanceTable, componentTable } from "./balance";
/** Material and energy balance check of the last run (T146). */
export function BalanceSection({ balance, doc }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    const lang = i18n.resolvedLanguage;
    return (_jsxs("section", { className: "flex flex-col gap-2", "aria-label": t("balance.title"), children: [_jsx("h2", { className: "text-base font-semibold", children: t("balance.title") }), _jsx("p", { className: "text-sm text-muted", children: t("balance.note") }), _jsx(DataTable, { label: t("balance.title"), table: balanceTable(balance, t, units, lang) }), _jsx(DataTable, { label: t("balance.components"), table: componentTable(balance, doc.components, t, units, lang) })] }));
}
function DataTable({ label, table }) {
    return (_jsx("div", { className: "overflow-x-auto rounded-md border border-border bg-surface", children: _jsxs("table", { "aria-label": label, className: "w-full text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-muted", children: _jsx("tr", { children: table.head.map((h, i) => (_jsx("th", { scope: "col", className: i ? "px-3 py-1.5 text-right font-medium" : "px-3 py-1.5 text-left font-medium", children: h }, h))) }) }), _jsx("tbody", { children: table.rows.map((r) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("th", { scope: "row", className: "whitespace-nowrap px-3 py-1 text-left font-normal", children: r[0] }), r.slice(1).map((c, i) => _jsx("td", { className: "num whitespace-nowrap px-3 py-1 text-right", children: c }, i))] }, r[0]))) })] }) }));
}
