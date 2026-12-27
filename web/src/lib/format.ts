/** Locale-aware number formatting (decimal comma in Turkish, DESIGN_SYSTEM.md → Language). */
export function formatNumber(value: number, lang: string | undefined, digits = 2): string {
  // What rounds to zero is shown as 0.00, not as -0.00.
  const shown = Math.abs(value) < 0.5 * 10 ** -digits ? 0 : value;
  return shown.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** Parse user input that may use a decimal comma. Returns null if it is not a number. */
export function parseNumber(text: string): number | null {
  const cleaned = text.trim().replace(/\s/g, "").replace(",", ".");
  if (!/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(cleaned)) return null;
  return Number(cleaned);
}

/** The decimal sign of a language. */
export const decimalSign = (lang: string | undefined) => (1.5).toLocaleString(lang).replace(/\d/g, "").trim();

/**
 * What a typed number could also mean (T1432): 1,234 is read as 1.234, but in English it can be 1234 with a thousands separator.
 * Null where only one reading is possible: the sign is the decimal sign of the language, there are not three digits behind it,
 * or none or more than three stand before it.
 */
export function otherReading(text: string, lang: string | undefined): { read: number; other: number } | null {
  const typed = text.trim(), sign = /^[-+]?[1-9]\d{0,2}([.,])\d{3}$/.exec(typed)?.[1];
  return !sign || sign === decimalSign(lang) ? null : { read: Number(typed.replace(",", ".")), other: Number(typed.replace(sign, "")) };
}

/** Numbers with two readings in rows of data, each once. A line with one word is left out: some tools split it at its commas. */
export function otherReadings(text: string, lang: string | undefined): string[] {
  const words = text.split("\n").map((line) => line.trim().split(/[\s;]+/)).filter((line) => line.length > 1).flat();
  return [...new Set(words)].filter((word) => otherReading(word, lang));
}

/** A very small or large number as 1.23e-4, with the decimal sign of the language. */
export const formatExponent = (value: number, lang: string | undefined, digits: number) => value.toExponential(digits).replace(".", decimalSign(lang));
