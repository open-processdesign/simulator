import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { Palette as PaletteIcon, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";
import { SYMBOL_STYLES, setWorkspace, useWorkspace } from "@/state/workspace";
import { FAMILIES, UnitSymbol } from "./icons";
/** The colour a family has in the design tokens, as #rrggbb for the colour input. */
const tokenColor = (family) => getComputedStyle(document.documentElement).getPropertyValue(`--opd-eq-${family}-2`).trim().toLowerCase();
/** Colour input with a way back to the standard colour (`onChange(null)`). */
export function ColorField({ label, family, value, changed, onChange }) {
    const { t } = useTranslation();
    return (_jsxs("div", { className: "flex h-7 items-center gap-2 text-sm", children: [_jsxs("label", { className: "flex flex-1 items-center justify-between gap-2", children: [label, _jsx("input", { type: "color", value: value ?? tokenColor(family), onChange: (e) => onChange(e.target.value), className: "h-6 w-10 cursor-pointer rounded-sm border border-border-strong bg-surface p-0.5" })] }), _jsx("button", { type: "button", disabled: !changed, onClick: () => onChange(null), "aria-label": `${label}: ${t("symbols.reset")}`, title: t("symbols.reset"), className: "rounded-sm p-1 text-muted enabled:hover:bg-surface-muted disabled:opacity-30", children: _jsx(RotateCcw, { "aria-hidden": true, className: "size-3.5" }) })] }));
}
const SAMPLE = ["pump.centrifugal", "cstr.stirred", "heat_exchanger.u_tubes"];
/** Drawing style and family colours of all equipment. Kept per browser (state/workspace). */
export function SymbolMenu() {
    const { t } = useTranslation();
    const { symbolStyle, colors } = useWorkspace();
    const button = useRef(null);
    const panel = useRef(null);
    const [at, setAt] = useState(null);
    useEffect(() => {
        if (!at)
            return;
        const close = (e) => {
            const target = e.target;
            if (e instanceof KeyboardEvent ? e.key === "Escape" : !panel.current?.contains(target) && !button.current?.contains(target))
                setAt(null);
        };
        document.addEventListener("mousedown", close);
        document.addEventListener("keydown", close);
        return () => {
            document.removeEventListener("mousedown", close);
            document.removeEventListener("keydown", close);
        };
    }, [at]);
    const toggle = () => {
        const r = button.current.getBoundingClientRect();
        setAt(at ? null : { left: Math.max(8, Math.min(r.left, window.innerWidth - 328)), top: r.bottom + 4 });
    };
    return (_jsxs(_Fragment, { children: [_jsxs("button", { ref: button, type: "button", "aria-haspopup": "dialog", "aria-expanded": !!at, onClick: toggle, className: cn("flex h-7 items-center gap-1.5 whitespace-nowrap rounded-sm px-2 text-xs hover:bg-surface-muted", at && "bg-surface-muted"), children: [_jsx(PaletteIcon, { "aria-hidden": true, className: "size-4 shrink-0 text-muted" }), t("symbols.menu")] }), at && createPortal(_jsxs("div", { ref: panel, role: "dialog", "aria-label": t("symbols.menu"), style: at, className: "fixed z-50 flex max-h-[80vh] w-80 flex-col gap-3 overflow-y-auto rounded-md border border-border bg-surface p-3 text-text shadow-[var(--opd-shadow)]", children: [_jsx("div", { role: "radiogroup", "aria-label": t("symbols.style"), className: "flex flex-col gap-1", children: SYMBOL_STYLES.map((s) => (_jsxs("button", { type: "button", role: "radio", "aria-checked": s === symbolStyle, onClick: () => setWorkspace({ symbolStyle: s }), className: cn("flex items-center gap-2 rounded-sm border px-2 py-1 text-left text-sm", s === symbolStyle ? "border-accent bg-accent-soft" : "border-border hover:bg-bg"), children: [_jsx("span", { className: "flex-1", children: t(`symbols.styles.${s}`) }), SAMPLE.map((type) => _jsx(UnitSymbol, { type: type, look: s, className: "size-9" }, type))] }, s))) }), _jsxs("fieldset", { className: "m-0 border-0 border-t border-border p-0 pt-2", children: [_jsx("legend", { className: "sr-only", children: t("symbols.colors") }), FAMILIES.map((f) => (_jsx(ColorField, { label: t(`symbols.families.${f}`), family: f, value: colors[f], changed: !!colors[f], onChange: (color) => {
                                    const { [f]: _old, ...rest } = colors;
                                    setWorkspace({ colors: color ? { ...rest, [f]: color } : rest });
                                } }, f)))] })] }), document.body)] }));
}
