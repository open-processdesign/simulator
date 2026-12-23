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

export type FileProblem = { problem: "columns" } | { problem: "unit"; column: string } | { problem: "row"; row: number };
type Role = "temperature" | "pressure" | "x" | "y";
type Convert = (kind: "temperature" | "pressure", v: number) => number;

const NAMES: [Role, RegExp][] = [
  ["temperature", /^(t|t_?exp|temp|temperature|sıcaklık|sicaklik)$/], ["pressure", /^(p|p_?exp|press|pressure|basınç|basinc)$/],
  ["x", /^x(_?1)?$/], ["y", /^y(_?1)?$/]];
const UNITS: Record<"temperature" | "pressure" | "fraction", Record<string, (v: number) => number>> = {
  temperature: { k: (v) => v, c: (v) => v + 273.15, f: (v) => (v + 459.67) / 1.8 },
  pressure: Object.fromEntries(Object.entries({
    pa: 1, hpa: 100, kpa: 1e3, mpa: 1e6, mbar: 100, bar: 1e5, atm: 101325, mmhg: 133.322387415, torr: 101325 / 760, psi: 6894.757293168, psia: 6894.757293168,
  }).map(([unit, factor]) => [unit, (v: number) => v * factor])),
  fraction: Object.fromEntries([...["", "-", "–", "1", "mol/mol", "molfraction", "molefraction"].map((u) => [u, (v: number) => v]),
    ...["%", "mol%", "mole%", "%mol"].map((u) => [u, (v: number) => v / 100])]),
};

/** One line of a file; empty cells stay, so that a missing y does not move the columns. */
function split(line: string, separator: string): string[] {
  // In "T (K)  x  y" the unit belongs to the name before it.
  const parts = separator === " " ? line.trim().replace(/\s+(?=[([])/g, "").split(/\s+/) : line.split(separator);
  return parts.map((p) => p.trim().replace(/^"(.*)"$/, "$1").trim());
}

/** "T/K", "P (kPa)", "x1 [mol%]" → name and unit; a component name in brackets is no unit. */
function heading(cell: string): { role: Role; unit: string } | null {
  const match = /^([^\s/([]+)\s*(?:\/\s*(.+)|[([](.*)[)\]])?$/.exec(cell.toLocaleLowerCase("en").replace(/i̇/g, "i"));
  const role = match && NAMES.find(([, names]) => names.test(match[1]))?.[0];
  return role ? { role, unit: (match[2] ?? match[3] ?? "").replace(/[()[\]\s°º]/g, "") } : null;
}

/**
 * Reads a data file with a heading row such as `T (K); P (kPa); x1; y1`, in any column order. The
 * result is text for the paste field in the user's display units, so the values can be checked and
 * corrected there. A column without a unit is taken in the display unit. Text without headings is
 * passed on as it is.
 */
export function readFile(source: string, toDisplay: Convert, fromDisplay: Convert): { layout: Layout; text: string } | FileProblem {
  const lines = source.replace(/^\uFEFF/, "").split(/\r?\n/);
  for (const [start, line] of lines.entries()) {
    const separator = ["\t", ";", ","].find((s) => line.includes(s)) ?? " ";
    const found = split(line, separator).map(heading);
    const at = (role: Role) => found.findIndex((h) => h?.role === role);
    if (at("x") < 0) continue;
    if (at("temperature") < 0 && at("pressure") < 0) return { problem: "columns" };
    const roles = (["temperature", "pressure", "x", "y"] as const).filter((role) => at(role) >= 0);
    const readers: ((v: number) => number)[] = [];
    for (const role of roles) {
      const { unit } = found[at(role)]!;
      const state = role === "temperature" || role === "pressure";
      const convert = UNITS[state ? role : "fraction"][unit]
        ?? (state && !unit ? (v: number) => fromDisplay(role, v)
          // x(ethanol) names the component; x (wt%) or x (mass fraction) is another quantity.
          : !state && !/%|wt|mass|w\/w|kg|kütle/.test(unit) ? (v: number) => v : null);
      if (!convert) return { problem: "unit", column: split(line, separator)[at(role)] };
      readers.push((v) => (state ? toDisplay(role, convert(v)) : convert(v)));
    }
    const rows: string[] = [];
    for (const [k, row] of lines.slice(start + 1).entries()) {
      const parts = split(row, separator);
      if (parts.every((p) => !p) || row.startsWith("#")) continue;
      const values = roles.map((role, n) => {
        const cell = parts[at(role)] ?? "";
        const value = parseNumber(cell);
        return value === null ? (role === "y" && /^[-–]?$/.test(cell) ? undefined : null) : Number(readers[n](value).toPrecision(10));
      });
      if (values.includes(null)) return { problem: "row", row: start + k + 2 };
      rows.push(values.filter((v) => v !== undefined).join("\t"));
    }
    return { layout: at("temperature") < 0 ? "isothermal" : at("pressure") < 0 ? "isobaric" : "both", text: rows.join("\n") };
  }
  return { layout: "both", text: source.trim() };
}
