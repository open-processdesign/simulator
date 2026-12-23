import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useWorkspace } from "@/state/workspace";
import { ColorField } from "./SymbolMenu";
import { UnitSymbol, mainFamily, subtypesOf } from "./icons";
const currentSubtype = (unit, chosen) => {
    const subtypes = subtypesOf(unit.type);
    return chosen && subtypes.includes(chosen) ? chosen : subtypes[0];
};
/** The drawing of a unit as a section of the side panel that can be unfolded. */
export function SymbolPicker({ unit }) {
    const { t } = useTranslation();
    const { doc } = useFlowsheet();
    const current = currentSubtype(unit, doc.layout?.[unit.id]?.symbol);
    if (!current)
        return null;
    return (_jsxs("details", { className: "rounded-md border border-border bg-surface", children: [_jsxs("summary", { className: "cursor-pointer px-3 py-2 text-sm", children: [t("symbols.title"), " ", _jsxs("span", { className: "text-muted", children: ["\u00B7 ", t(`symbols.${unit.type}.${current}`)] })] }), _jsx("div", { className: "border-t border-border", children: _jsx(SymbolChoice, { unit: unit }) })] }));
}
/** Which equipment is drawn for a unit, and in which colour (D067). Drawing only: no result changes. */
export function SymbolChoice({ unit }) {
    const { t } = useTranslation();
    const { doc, dispatch } = useFlowsheet();
    const { colors } = useWorkspace();
    const subtypes = subtypesOf(unit.type);
    if (subtypes.length === 0)
        return null;
    const look = doc.layout?.[unit.id];
    const current = currentSubtype(unit, look?.symbol);
    const family = mainFamily(unit.type);
    return (_jsxs("div", { className: "flex flex-col gap-2 p-2", children: [_jsx("div", { role: "radiogroup", "aria-label": t("symbols.title"), className: "grid grid-cols-3 gap-1", children: subtypes.map((s) => (_jsxs("button", { type: "button", role: "radio", "aria-checked": s === current, onClick: () => dispatch({ type: "set_look", id: unit.id, symbol: s === subtypes[0] ? null : s }), className: cn("flex flex-col items-center gap-1 rounded-sm border px-1 py-1.5 text-center text-[11px] leading-[13px]", s === current ? "border-accent bg-accent-soft" : "border-border hover:border-border-strong hover:bg-bg"), children: [_jsx(UnitSymbol, { type: `${unit.type}.${s}`, color: look?.color, className: "h-14 w-full" }), t(`symbols.${unit.type}.${s}`)] }, s))) }), _jsx(ColorField, { label: t("symbols.unit_color"), family: family, value: look?.color ?? colors[family], changed: !!look?.color, onChange: (color) => dispatch({ type: "set_look", id: unit.id, color }) }), _jsx("p", { className: "text-xs text-muted", children: t("symbols.drawing_only") })] }));
}
