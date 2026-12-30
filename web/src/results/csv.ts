import type { TFunction } from "i18next";
import { plain } from "@/i18n/scripts";
import { decimalSign } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { fileName } from "@/state/persistence";
import type { RunResults } from "@/state/RunProvider";
import { propertyRows } from "./streamProperties";

export interface CsvOptions {
  /** Field separator: "," (English) or ";" (Turkish Excel, where "," is the decimal mark). */
  separator: "," | ";";
  decimal: "." | ",";
  /** Translated row labels and headers. */
  label: (key: string) => string;
  /** Display conversion for an OPD quantity name (unit-set aware). */
  unit: (name: string) => string;
  toDisplay: (name: string, si: number) => number;
}

function cell(value: string, sep: string): string {
  return /["\r\n]/.test(value) || value.includes(sep) ? `"${value.replace(/"/g, '""')}"` : value;
}

const safeText = (value: string) => {
  const text = plain(value);
  return /^[\t\r\n]|^\s*[=+@-]/u.test(text) ? "'" + text : text;
};

function num(v: number | undefined, decimal: "." | ","): string {
  if (v === undefined || !Number.isFinite(v)) return "";
  const s = String(v);
  return decimal === "," ? s.replace(".", ",") : s;
}

/**
 * Stream table (one column per stream) followed by unit results (unit, quantity, value, unit).
 * Values are full precision in the chosen unit set; a UTF-8 BOM makes Excel read °C and ü.
 */
export function resultsCsv(doc: Flowsheet, results: RunResults, o: CsvOptions): string {
  const sep = o.separator;
  const line = (cells: string[]) => cells.map((c) => cell(c, sep)).join(sep);
  const ids = doc.streams.map((s) => s.id).filter((id) => results.streams[id]);
  const lines: string[] = [];

  lines.push(line([safeText(doc.name)]));
  lines.push(line([o.label("results.stream_table")]));
  lines.push(line([o.label("flowsheet.stream"), o.label("results.unit_col"), ...ids.map(safeText)]));
  lines.push(line([o.label("results.from_to"), "", ...ids.map((id) => {
    const s = doc.streams.find((x) => x.id === id)!;
    return safeText(`${s.from.unit} → ${s.to.unit}`);
  })]));
  for (const field of ["temperature", "pressure", "molar_flow"] as const) {
    lines.push(line([o.label(`flowsheet.specs.${field}`), o.unit(field), ...ids.map((id) => {
      const q = results.streams[id][field];
      return num(q === undefined ? undefined : o.toDisplay(field, q.value), o.decimal);
    })]));
  }
  lines.push(line([o.label("flowsheet.specs.vapor_fraction"), "–", ...ids.map((id) => num(results.streams[id].vapor_fraction?.value, o.decimal))]));
  for (const c of doc.components) {
    lines.push(line([`x ${c.name}`, "–", ...ids.map((id) => num(results.streams[id].mole_fractions?.[c.id], o.decimal))]));
  }

  for (const r of propertyRows(results.streams, doc.components)) {
    const label = r.component ? `w ${r.component.name}` : o.label(`properties.${r.key}`);
    lines.push(line([label, r.quantity ? o.unit(r.quantity) : "–", ...ids.map((id) => {
      const v = r.value(id);
      return num(v === undefined || !r.quantity ? v : o.toDisplay(r.quantity, v), o.decimal);
    })]));
  }

  lines.push("");
  lines.push(line([o.label("results.unit_results")]));
  lines.push(line([o.label("flowsheet.unit"), o.label("csv.quantity"), o.label("csv.value"), o.label("results.unit_col")]));
  for (const [uid, values] of Object.entries(results.units)) {
    for (const [name, q] of Object.entries(values)) {
      lines.push(line([safeText(uid), safeText(name), num(o.toDisplay(name, q.value), o.decimal), o.unit(name)]));
    }
  }
  return "﻿" + lines.join("\r\n") + "\r\n";
}

export function downloadText(text: string, fileName: string, type = "text/csv;charset=utf-8"): void {
  downloadBlob(new Blob([plain(text)], { type }), fileName);
}

export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = plain(fileName);
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

/** A spreadsheet expects semicolons between the cells where the comma is the decimal sign. */
export const csvSigns = (lang: string | undefined) => (decimalSign(lang) === "," ? { separator: ";", decimal: "," } as const : { separator: ",", decimal: "." } as const);

/** A single typed selection, including numeric zero, with the language's CSV convention. */
export function selectionCsv(rows: (number | string | null)[][], lang: string | undefined): string {
  const { separator, decimal } = csvSigns(lang);
  return "\ufeff" + rows.map(row => row.map(value => typeof value === "string"
    ? cell(safeText(value), separator) : num(value ?? undefined, decimal)).join(separator)).join("\r\n") + "\r\n";
}

/** Tables below each other, with the separator and decimal mark of the language. */
export function tableCsv(tables: { headers: string[]; rows: (number | string | null)[][] }[], lang: string | undefined): string {
  const { separator: sep, decimal } = csvSigns(lang);
  const blocks = tables.map(({ headers, rows }) =>
    [headers.map((h) => cell(h, sep)), ...rows.map((row) => row.map((v) => (typeof v === "string" ? cell(v, sep) : num(v ?? undefined, decimal))))].map((r) => r.join(sep)).join("\r\n"));
  return "\ufeff" + blocks.join("\r\n\r\n") + "\r\n";
}

/** Download the last run as CSV in the current language and unit set. */
export function downloadCsv(doc: Flowsheet, results: RunResults, t: TFunction,
  units: Pick<CsvOptions, "unit" | "toDisplay">, lang: string | undefined): void {
  const csv = resultsCsv(doc, results, { ...csvSigns(lang), label: (k) => t(k),
    unit: units.unit, toDisplay: units.toDisplay });
  downloadText(csv, fileName(doc).replace(/\.opd\.json$/, "-results.csv"));
}
