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
