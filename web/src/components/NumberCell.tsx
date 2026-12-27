import { useTranslation } from "react-i18next";
import { NumberReading, useNumberReading } from "@/components/NumberReading";
import { useDraftText } from "@/components/useDraftText";
import { parseNumber } from "@/lib/format";
import { NUMBER_KEYPAD } from "@/lib/inputMode";
import { cn } from "@/lib/utils";

/** Bare number input for the cells of an input table, in display units. Accepts a decimal comma; commits on blur or Enter. */
export function NumberCell({ label, value, onCommit, className }: {
  label: string; value: number | null; onCommit: (value: number | null) => void; className?: string;
}) {
  const { i18n } = useTranslation();
  const shown = value === null ? "" : Number(value.toPrecision(12)).toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: 10, useGrouping: false });
  const [text, setText] = useDraftText(shown);
  const { typed, setTyped } = useNumberReading(text);
  const invalid = text.trim() !== "" && parseNumber(text) === null;
  const commit = () => {
    if (text.trim() === shown) return;
    const parsed = parseNumber(text);
    if (text.trim() !== "" && parsed === null) return setText(shown);
    onCommit(text.trim() === "" ? null : parsed);
  };
  return (
    <span className="relative block w-full min-w-0">
      <input aria-label={label} aria-invalid={invalid} inputMode={NUMBER_KEYPAD} value={text} onChange={(e) => { setText(e.target.value); setTyped(e.target.value); }} onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        className={cn("num h-7 w-full min-w-0 rounded-sm border bg-surface px-2 text-right text-sm text-text", invalid ? "border-error" : "border-border-strong", className)} />
      <NumberReading typed={typed} />
    </span>
  );
}
