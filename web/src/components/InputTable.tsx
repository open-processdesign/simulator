import { useId, type KeyboardEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useDraftText } from "./useDraftText";
import { parseNumber } from "@/lib/format";
import { NUMBER_KEYPAD } from "@/lib/inputMode";

export const tableInput = "h-8 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-2 text-sm";

export function advanceInput(e: KeyboardEvent<HTMLElement>) {
  if (e.defaultPrevented || e.key !== "Enter" || !(e.target instanceof HTMLInputElement)) return;
  const fields = [...e.currentTarget.querySelectorAll<HTMLInputElement>('input:enabled:not([type="checkbox"]):not([type="radio"])')];
  const index = fields.indexOf(e.target);
  if (index < 0) return;
  const next = fields[index + 1];
  e.preventDefault();
  e.target.blur();
  next?.focus();
}

export function InputTable({ label, children }: { label: string; children: ReactNode }) {
  return <table aria-label={label} onKeyDown={advanceInput} className="w-full table-fixed border border-border bg-surface text-sm">
    <colgroup><col className="w-[41%]" /><col /></colgroup>
    <tbody>{children}</tbody>
  </table>;
}

export function InputRow({ label, children }: { label: string; children: ReactNode }) {
  return <tr className="border-b border-border">
    <th scope="row" className="break-words px-2 py-1.5 text-start font-medium">{label}</th>
    <td className="px-2 py-1.5">{children}</td>
  </tr>;
}

/** Full-width row for a heading or a compound input. */
export function InputBlock({ children }: { children: ReactNode }) {
  return <tr className="border-b border-border"><td colSpan={2} className="px-2 py-1.5">{children}</td></tr>;
}

/** Value and limits are in the displayed unit. The caller can reject a cross-field constraint. */
export function InputNumber({ label, field, value, onCommit, disabled }: {
  label: string; field: string; value?: number; onCommit: (value: number | null) => boolean; disabled?: boolean;
}) {
  const { i18n } = useTranslation();
  const id = useId();
  const shown = value === undefined ? "" : Number(value.toPrecision(12)).toLocaleString(i18n.resolvedLanguage, {
    maximumSignificantDigits: 12, useGrouping: false,
  });
  const [text, setText] = useDraftText(shown);
  return <input id={id} aria-label={label} data-field={field} inputMode={NUMBER_KEYPAD} value={text}
    disabled={disabled} className={`${tableInput} num text-end`}
    aria-invalid={!!text.trim() && parseNumber(text) === null}
    onChange={(e) => setText(e.target.value)}
    onBlur={() => {
      if (text.trim() === shown) return;
      const parsed = text.trim() ? parseNumber(text) : null;
      if ((text.trim() && parsed === null) || !onCommit(parsed) || parsed === value) setText(shown);
    }} />;
}
