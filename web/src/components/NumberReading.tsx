import { useState } from "react";
import { useTranslation } from "react-i18next";
import { otherReading, otherReadings, parseNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

const plain = (value: number, lang: string | undefined) => value.toLocaleString(lang, { maximumFractionDigits: 3, useGrouping: false });

/**
 * How a typed number was read, for as long as the field holds it (T1432). The field shows the number in its own way as soon as it is
 * left, so the typed text is kept here.
 */
export function useNumberReading(text: string) {
  const [typed, setTyped] = useState("");
  const same = typed === text || (typed !== "" && parseNumber(typed) === parseNumber(text));
  return { typed: same ? typed : "", setTyped };
}

/** The hint at a field. It takes no room in the layout, since fields stand close together in tables and forms. */
export function NumberReading({ typed, className }: { typed: string; className?: string }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const reading = otherReading(typed, lang);
  if (!reading) return null;
  return (
    <span role="status" className={cn("absolute right-0 top-full z-20 mt-1 w-max max-w-56 rounded-sm border border-warn bg-surface px-2 py-1 text-left font-sans text-xs text-warn-text shadow-[var(--opd-shadow)]", className)}>
      {t("numbers.read_as", { read: plain(reading.read, lang), other: plain(reading.other, lang) })}
    </span>
  );
}

/** The same for rows of data in a text box: names the first such number and says how many more there are. */
export function NumberReadings({ text }: { text: string }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const [first, ...rest] = otherReadings(text, lang);
  if (!first) return null;
  const { read, other } = otherReading(first, lang)!;
  return (
    <p role="status" className="text-xs text-warn-text">
      {t("numbers.row_read_as", { typed: first, read: plain(read, lang), other: plain(other, lang) })} {rest.length > 0 && t("numbers.more", { count: rest.length })}
    </p>
  );
}
