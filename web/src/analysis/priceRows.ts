import { parseNumber } from "@/lib/format";

export interface PriceInput { price: number | null; currency: string; per: string; date: string; source: string }
export interface PriceFile { currency: string; date: string; hours: number; prices: Record<string, PriceInput>; costs: string; rates: string; indexName: string; index: string }

type Rows<T> = { rows: T[]; bad: number | null };
function read<T>(text: string, split: (line: string) => string[], row: (cells: string[]) => T | null): Rows<T> {
  const rows: T[] = [];
  const lines = text.split(/\r?\n/);
  for (let k = 0; k < lines.length; k++) {
    if (!lines[k].trim()) continue;
    const value = row(split(lines[k]));
    if (value === null) return { rows, bad: k + 1 };
    rows.push(value);
  }
  return { rows, bad: null };
}
const words = (line: string) => line.trim().split(/[\t;]+|\s+/).filter(Boolean);

/** `EUR 2024 1.08` */
export const parseRates = (text: string) => read(text, words, ([currency, date, raw, ...rest]) => {
  const value = parseNumber(raw ?? "");
  return value === null || rest.length ? null : { currency, date, value };
});
/** `2024 800` */
export const parseIndex = (text: string) => read(text, words, ([date, raw, ...rest]) => {
  const value = parseNumber(raw ?? "");
  return value === null || rest.length ? null : { date, value };
});
/** `Reactor; 120000; EUR; 2019; quotation` */
export const parseCosts = (text: string) => read(text, (l) => l.split(/[;\t]/).map((c) => c.trim()), ([name, raw, currency, date, source = ""]) => {
  const amount = parseNumber(raw ?? "");
  return amount === null || !name || !currency || !date ? null : { name, amount, currency, date, source };
});

/** Records saved by the tool, or null for another file. */
export function readRecords(text: string): PriceFile | null {
  try {
    const { format, records } = JSON.parse(text) as { format?: string; records?: PriceFile };
    const words = ["currency", "date", "costs", "rates", "indexName", "index"] as const;
    if (format !== "opd-price-records" || !records || typeof records.hours !== "number" || typeof records.prices !== "object" || !records.prices || words.some((k) => typeof records[k] !== "string")) return null;
    const good = Object.values(records.prices).every((p) => p && (p.price === null || typeof p.price === "number") && (["currency", "per", "date", "source"] as const).every((k) => typeof p[k] === "string"));
    return good ? records : null;
  } catch {
    return null;
  }
}
export const writeRecords = (records: PriceFile) => JSON.stringify({ format: "opd-price-records", version: 1, records }, null, 2);
