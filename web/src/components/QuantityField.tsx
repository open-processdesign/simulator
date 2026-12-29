import { useId } from "react";
import { InputRow } from "./InputTable";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { NumberReading, useNumberReading } from "@/components/NumberReading";
import { useDraftText } from "@/components/useDraftText";
import { formatNumber, parseNumber } from "@/lib/format";
import { NUMBER_KEYPAD } from "@/lib/inputMode";
import { useUnits } from "@/units/UnitSetProvider";

/**
 * Number input with a unit suffix (DESIGN_SYSTEM.md → Input with unit suffix).
 * `name` is the OPD spec / state name (e.g. "temperature", "pressure_drop"); the value is SI
 * and is shown and typed in the user's unit set. Accepts a decimal comma; commits on blur or
 * Enter; empty clears the value.
 */
export function QuantityField({ label, name, field = name, value, calculated, onCommit, suffix, compact = false, disabled = false, row = false, bare = false }: {
  label: string;
  name: string;
  /** What the engine calls this input when it is missing, where that is not `name`. */
  field?: string;
  value: number | undefined;
  /** What the last run found for a value left open, in SI; written in grey in the empty field. */
  calculated?: number;
  onCommit: (value: number | null) => void;
  /** Unit to show instead of the one of `name`, where it depends on other inputs. */
  suffix?: string;
  compact?: boolean;
  row?: boolean;
  /** Only the box; the label is read out, and stands beside or above it on the screen. */
  bare?: boolean;
  disabled?: boolean;
}) {
  const { i18n } = useTranslation();
  const units = useUnits();
  const id = useId();
  const unit = suffix ?? units.unit(name);
  const display = value === undefined ? undefined : units.toDisplay(name, value);
  const big = display !== undefined && display !== 0 && (Math.abs(display) >= 1e7 || Math.abs(display) < 1e-5);
  const shown = display === undefined ? ""
    : big ? display.toExponential(6).replace(/\.?0+e/, "e")
    : Number(display.toPrecision(12)).toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: 10, useGrouping: false });
  const [text, setText] = useDraftText(shown);
  const { typed, setTyped } = useNumberReading(text);
  const invalid = text.trim() !== "" && parseNumber(text) === null;

  const commit = () => {
    if (text.trim() === "") return value !== undefined && onCommit(null);
    const parsed = parseNumber(text);
    if (parsed === null) return setText(shown);
    if (text.trim() === shown) return;
    onCommit(units.fromDisplay(name, parsed));
  };

  const control = (
      <div
        className={cn(
          "relative flex h-7 items-center rounded-sm border bg-surface focus-within:shadow-[var(--opd-focus)]",
          invalid ? "border-error" : "border-border-strong",
        )}
      >
        <input
          id={id}
          data-field={field}
          data-calculated={calculated === undefined ? undefined : ""}
          inputMode={NUMBER_KEYPAD}
          disabled={disabled}
          aria-label={row || bare ? label : undefined}
          aria-invalid={invalid}
          value={text}
          placeholder={calculated === undefined ? undefined : formatNumber(units.toDisplay(name, calculated), i18n.resolvedLanguage, units.digits(name))}
          onChange={(e) => { setText(e.target.value); setTyped(e.target.value); }}
          onBlur={commit}
          onKeyDown={(e) => e.key === "Enter" && !e.currentTarget.closest(".settings-window") && e.currentTarget.blur()}
          className={cn("num bg-transparent px-2 text-right text-sm outline-none placeholder:italic placeholder:text-muted focus-visible:shadow-none", row || bare ? "w-full min-w-0" : "w-28")}
        />
        {(unit || !bare) && <span className="num min-w-12 whitespace-nowrap border-l border-border px-1.5 text-xs text-muted">{unit}</span>}
        <NumberReading typed={typed} />
      </div>
  );

  if (bare) return control;
  if (row) return <InputRow label={label}>{control}</InputRow>;
  return <div className={cn("flex items-center gap-2", compact ? "" : "justify-between")}>
    <label htmlFor={id} className="text-sm text-muted">{label}</label>
    {control}
  </div>;
}
