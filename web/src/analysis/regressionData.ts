import { parseNumber } from "@/lib/format";

export type Layout = "isothermal" | "isobaric" | "both";
export interface DataPoint { temperature: number; pressure: number; x: number; y?: number }

/** The numbers of one pasted line. Spreadsheets separate with tabs; a comma separates only when nothing else does. */
export function cells(line: string): string[] {
  const parts = /[\t;]|\S\s+\S/.test(line) ? line.split(/[\t;]|\s+/) : line.split(",");
  return parts.map((p) => p.trim().replace(/,$/, "")).filter(Boolean);
}

/**
 * Rows of x, y with P (isothermal), T (isobaric) or T and P in front; y may be missing. Leading
 * lines without numbers are headings. `row` is the first line that cannot be read.
 */
export function readData(text: string, layout: Layout, fixed: number, toSI: (kind: "temperature" | "pressure", v: number) => number):
  { points: DataPoint[]; row: null } | { points: null; row: number } {
  const points: DataPoint[] = [];
  const lines = text.split(/\r?\n/);
  const lead = layout === "both" ? 2 : 1;
  for (const [k, line] of lines.entries()) {
    const values = cells(line).map(parseNumber);
    if (!values.length || (!points.length && values.every((v) => v === null))) continue;
    if (values.some((v) => v === null) || values.length < lead + 1 || values.length > lead + 2) return { points: null, row: k + 1 };
    const v = values as number[];
    points.push({
      temperature: layout === "isothermal" ? fixed : toSI("temperature", v[0]),
      pressure: layout === "isobaric" ? fixed : toSI("pressure", v[lead - 1]),
      x: v[lead], ...(v.length > lead + 1 ? { y: v[lead + 1] } : {}) });
  }
  return { points, row: null };
}
