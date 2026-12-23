import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { useUnits } from "@/units/UnitSetProvider";
/** Display name of a unit result. */
export function resultName(t, name) {
    if (name.startsWith("split_"))
        return t("flowsheet.split_to", { port: t(`flowsheet.ports.${name.slice(6)}`) });
    if (name.startsWith("extent_"))
        return t("flowsheet.extent_n", { n: name.slice(7) });
    if (name.startsWith("equilibrium_constant_"))
        return `${t("flowsheet.specs.equilibrium_constant")} ${name.slice(21)}`;
    return t(`flowsheet.specs.${name}`, { defaultValue: name });
}
/** Name, value and unit of each result of one unit. */
export function UnitResultList({ values }) {
    const { t, i18n } = useTranslation();
    const units = useUnits();
    return (_jsx("dl", { className: "grid grid-cols-[1fr_auto_auto] gap-x-2 text-sm", children: Object.entries(values).map(([name, q]) => (_jsxs("div", { className: "contents", children: [_jsx("dt", { className: "text-muted", children: resultName(t, name) }), _jsx("dd", { className: "num text-right", children: formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name)) }), _jsx("dd", { className: "num text-xs leading-5 text-muted", children: units.unit(name) })] }, name))) }));
}
/** All units with results as cards; the title selects the unit on the canvas. */
export function UnitResultCards({ results, doc }) {
    const { t } = useTranslation();
    const { setSelection } = useSelection();
    return (_jsx("div", { className: "grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-3", children: Object.entries(results.units).map(([id, values]) => (_jsxs("div", { className: "rounded-md border border-border bg-surface p-3", children: [_jsxs("h3", { className: "mb-1 text-sm font-semibold", children: [_jsx("button", { type: "button", className: "num hover:text-accent", onClick: () => showOnCanvas(setSelection, { kind: "unit", id }), children: id }), " ", _jsx("span", { className: "font-normal text-muted", children: t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" }) })] }), _jsx(UnitResultList, { values: values })] }, id))) }));
}
