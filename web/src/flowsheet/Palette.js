import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Fragment, useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORIES, UNITS } from "./catalog";
import { UnitSymbol, subtypesOf } from "./icons";
export const DRAG_TYPE = "application/opd-unit";
/** One tile: a unit type, or one of its equipment subtypes as `type.subtype`. */
export function Tile({ unit, label, disabled = false, onAdd }) {
    return (_jsxs("button", { type: "button", disabled: disabled, draggable: !disabled, title: label, onDragStart: (e) => {
            e.dataTransfer.setData(DRAG_TYPE, unit);
            e.dataTransfer.effectAllowed = "move";
        }, onClick: () => onAdd(unit), className: "flex w-full flex-col items-center gap-0.5 rounded-sm border border-transparent px-0.5 py-1 text-center text-[11px] leading-[13px] hover:border-border-strong hover:bg-bg disabled:cursor-not-allowed disabled:opacity-50", children: [_jsx(UnitSymbol, { type: unit, scale: 1.2, className: "size-9 shrink-0" }), _jsx("span", { className: "line-clamp-2", children: label })] }));
}
/** Unit palette by category (T162): searchable tiles. Drag onto the canvas, or click to add. The arrow
 * on a tile opens the equipment subtypes. */
export function Palette({ onAdd }) {
    const { t, i18n } = useTranslation();
    const [category, setCategory] = useState("");
    const [query, setQuery] = useState("");
    const [open, setOpen] = useState(null);
    const lang = i18n.resolvedLanguage;
    const wanted = query.trim().toLocaleLowerCase(lang);
    const found = UNITS.filter((u) => (!category || u.category === category) && t(`units.${u.type}`).toLocaleLowerCase(lang).includes(wanted));
    return (_jsxs("div", { className: "flex min-h-0 flex-1 flex-col", children: [_jsx("div", { className: "p-2 pb-1", children: _jsx("input", { type: "search", value: query, onChange: (e) => setQuery(e.target.value), "aria-label": t("palette.search"), placeholder: t("palette.search"), title: t("flowsheet.drag_hint"), className: "h-7 w-full rounded-sm border border-border-strong bg-surface px-2 text-xs" }) }), _jsxs("select", { className: "mx-2 mb-1 rounded-sm border border-border bg-surface-muted px-2 py-1 text-xs", "aria-label": t("studio.all"), value: category, onChange: e => setCategory(e.target.value), children: [_jsx("option", { value: "", children: t("studio.all") }), CATEGORIES.map(cat => _jsx("option", { value: cat, children: t(`flowsheet.categories.${cat}`) }, cat))] }), _jsxs("div", { className: "flex flex-1 flex-col gap-2 overflow-y-auto p-2 pt-1", children: [found.length === 0 && _jsx("p", { className: "px-1 text-xs text-muted", children: t("palette.none") }), CATEGORIES.map((cat) => {
                        const units = found.filter((u) => u.category === cat);
                        if (units.length === 0)
                            return null;
                        return (_jsxs("details", { open: true, children: [_jsxs("summary", { className: "cursor-pointer py-1 text-xs font-medium text-muted", children: [t(`flowsheet.categories.${cat}`), " ", _jsx("span", { className: "num float-right", children: units.length })] }), _jsx("div", { className: "grid grid-cols-[repeat(auto-fill,minmax(4.6rem,1fr))] gap-0.5", children: units.map((u) => {
                                        const subtypes = u.available ? subtypesOf(u.type) : [];
                                        const expanded = open === u.type;
                                        return (_jsxs(Fragment, { children: [_jsxs("div", { className: "relative", children: [_jsx(Tile, { unit: u.type, label: t(`units.${u.type}`), disabled: !u.available, onAdd: onAdd }), subtypes.length > 1 && (_jsx("button", { type: "button", "aria-expanded": expanded, "aria-label": t("symbols.variants_of", { unit: t(`units.${u.type}`) }), title: t("symbols.variants_of", { unit: t(`units.${u.type}`) }), onClick: () => setOpen(expanded ? null : u.type), className: "absolute right-0 top-0 rounded-sm p-0.5 text-muted hover:bg-surface-muted hover:text-text", children: _jsx(ChevronDown, { "aria-hidden": true, className: cn("size-3", expanded && "rotate-180") }) }))] }), expanded && (_jsx("div", { role: "group", "aria-label": t(`units.${u.type}`), className: "col-span-full grid grid-cols-[repeat(auto-fill,minmax(4.6rem,1fr))] gap-0.5 rounded-sm border border-border bg-surface-muted p-0.5", children: subtypes.map((s) => _jsx(Tile, { unit: `${u.type}.${s}`, label: t(`symbols.${u.type}.${s}`), onAdd: onAdd }, s)) }))] }, u.type));
                                    }) })] }, cat));
                    })] })] }));
}
