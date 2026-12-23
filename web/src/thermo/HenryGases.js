import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ParamInput } from "@/pages/ThermoPage";
import { useFlowsheet } from "@/state/FlowsheetProvider";
/** Property methods whose dissolved gases can follow Henry's law (D071). */
export const HENRY_PACKAGES = ["NRTL", "WILSON"];
const NAMES = ["henry_a", "henry_b", "henry_c", "henry_d"];
const HEADS = ["a", "b [K]", "c", "d [1/K]"];
/** Choice of the dissolved gases, and their constants in each solvent (T147B). */
export function HenryGases({ rows }) {
    const { t, i18n } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const chosen = doc.thermo.henry_components ?? [];
    const name = (id) => doc.components.find((c) => c.id === id)?.name ?? id;
    const constants = (rows ?? []).filter((r) => r.name.startsWith("henry_"));
    const pairs = constants.filter((r) => r.name === "henry_a").map(({ i, j }) => ({ i, j,
        cells: NAMES.map((n) => constants.find((r) => r.name === n && r.i === i && r.j === j)) }));
    return (_jsxs("section", { "aria-label": t("thermo.henry.title"), className: "flex flex-col gap-2", children: [_jsx("h2", { className: "text-base font-semibold", children: t("thermo.henry.title") }), _jsx("p", { className: "text-sm text-muted", children: t("thermo.henry.intro") }), _jsx("div", { className: "flex flex-wrap gap-x-4 gap-y-1 rounded-md border border-border bg-surface p-3", children: doc.components.map((c) => (_jsxs("label", { className: "flex items-center gap-1.5 text-sm", children: [_jsx("input", { type: "checkbox", checked: chosen.includes(c.id), className: "accent-[var(--opd-accent)]", onChange: (e) => dispatch({ type: "set_henry", components: e.target.checked ? [...chosen, c.id] : chosen.filter((id) => id !== c.id) }) }), c.name] }, c.id))) }), chosen.length === doc.components.length && _jsx("p", { className: "text-sm text-warn", children: t("thermo.henry.need_solvent") }), pairs.length > 0 && (_jsxs(_Fragment, { children: [_jsxs("table", { className: "w-full overflow-hidden rounded-md border border-border bg-surface text-sm", children: [_jsx("thead", { className: "bg-surface-muted text-left text-muted", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-1.5 font-medium", children: t("thermo.henry.pair") }), HEADS.map((h) => _jsx("th", { className: "num px-2 py-1.5 text-right font-medium", children: h }, h)), _jsx("th", { className: "px-3 py-1.5 font-medium", children: t("thermo.source") }), _jsx("th", { className: "w-10" })] }) }), _jsx("tbody", { children: pairs.map(({ i, j, cells }) => (_jsxs("tr", { className: "border-t border-border", children: [_jsx("td", { className: "px-3 py-1", children: t("thermo.henry.in", { gas: name(i), solvent: name(j) }) }), cells.map((cell, k) => (_jsx("td", { className: "px-2 py-1 text-right", children: _jsx(ParamInput, { label: t("thermo.edit_param", { param: HEADS[k], i: name(i), j: name(j) }), value: cell.value, digits: k === 3 ? 6 : 4, lang: i18n.resolvedLanguage, onSet: (value) => dispatch({ type: "set_parameters", // one value of the user replaces the whole correlation
                                                    parameters: cells.map((c) => ({ i, j, name: c.name, value: c === cell ? value : c.value, source: "user" })) }) }) }, cell.name))), _jsx("td", { className: "px-3 py-1", children: _jsx("span", { className: cells[0].source === "missing" ? "rounded-sm bg-surface-muted px-1.5 py-0.5 text-xs text-warn" : "rounded-sm bg-surface-muted px-1.5 py-0.5 text-xs text-muted", children: t(`thermo.sources.${cells[0].source}`) }) }), _jsx("td", { className: "px-1 text-right", children: cells[0].source === "user" && (_jsx(Button, { variant: "ghost", size: "sm", "aria-label": t("thermo.reset"), title: t("thermo.reset"), onClick: () => dispatch({ type: "clear_pair", i, j }), children: _jsx(RotateCcw, { "aria-hidden": true }) })) })] }, `${i}|${j}`))) })] }), _jsx("p", { className: "text-xs text-subtle", children: t("thermo.henry.note") })] }))] }));
}
