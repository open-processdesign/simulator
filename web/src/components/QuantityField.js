import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useId } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { useDraftText } from "@/components/useDraftText";
import { parseNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
/**
 * Number input with a unit suffix (DESIGN_SYSTEM.md → Input with unit suffix).
 * `name` is the OPD spec / state name (e.g. "temperature", "pressure_drop"); the value is SI
 * and is shown and typed in the user's unit set. Accepts a decimal comma; commits on blur or
 * Enter; empty clears the value.
 */
export function QuantityField({ label, name, value, onCommit, compact = false, disabled = false }) {
    const { i18n } = useTranslation();
    const units = useUnits();
    const id = useId();
    const unit = units.unit(name);
    const display = value === undefined ? undefined : units.toDisplay(name, value);
    const big = display !== undefined && display !== 0 && (Math.abs(display) >= 1e7 || Math.abs(display) < 1e-5);
    const shown = display === undefined ? ""
        : big ? display.toExponential(6).replace(/\.?0+e/, "e")
            : Number(display.toPrecision(12)).toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: 10, useGrouping: false });
    const [text, setText] = useDraftText(shown);
    const invalid = text.trim() !== "" && parseNumber(text) === null;
    const commit = () => {
        if (text.trim() === "")
            return value !== undefined && onCommit(null);
        const parsed = parseNumber(text);
        if (parsed === null)
            return setText(shown);
        if (text.trim() === shown)
            return;
        onCommit(units.fromDisplay(name, parsed));
    };
    return (_jsxs("div", { className: cn("flex items-center gap-2", compact ? "" : "justify-between"), children: [_jsx("label", { htmlFor: id, className: "text-sm text-muted", children: label }), _jsxs("div", { className: cn("flex h-7 items-center rounded-sm border bg-surface focus-within:shadow-[var(--opd-focus)]", invalid ? "border-error" : "border-border-strong"), children: [_jsx("input", { id: id, inputMode: "decimal", disabled: disabled, "aria-invalid": invalid, value: text, onChange: (e) => setText(e.target.value), onBlur: commit, onKeyDown: (e) => e.key === "Enter" && e.target.blur(), className: "num w-28 bg-transparent px-2 text-right text-sm outline-none focus-visible:shadow-none" }), _jsx("span", { className: "num min-w-12 whitespace-nowrap border-l border-border px-1.5 text-xs text-muted", children: unit })] })] }));
}
