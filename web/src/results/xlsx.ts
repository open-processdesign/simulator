import { zip } from "./xlsxZip";
import type { WorkbookChart } from "./xlsxChart";

export type SheetCell = string | number | null;
export interface WorkbookSheet {
  name: string;
  headers: string[];
  rows: SheetCell[][];
  digits?: number;
  chart?: WorkbookChart;
}

const sheetNs = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
const relNs = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const typesNs = "http://schemas.openxmlformats.org/package/2006/content-types";
const packageRelNs = "http://schemas.openxmlformats.org/package/2006/relationships";
const declaration = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
export const XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

export const xml = (text: string) => text.replace(/[&<>"'\r]/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;", "\r": "&#13;",
})[ch]!);
export const invalidXml = /[^\u0009\u000a\u000d\u0020-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/gu;
const inline = (text: string) => xml(text.replace(/_x[0-9a-f]{4}_/gi, token => "_x005F_" + token.slice(1))
  .replace(invalidXml, ch => "_x" + ch.charCodeAt(0).toString(16).padStart(4, "0") + "_"));

const cut = (text: string, size: number) => text.slice(0, size).replace(/[\ud800-\udbff]$/, "");

export function sheetNames(sheets: readonly WorkbookSheet[]): string[] {
  const used = new Set(["history"]); // Reserved by Excel.
  return sheets.map(({ name }) => {
    const base = name.replace(/[\\/\[\]:*?\u0000-\u001f\u007f]/g, " ").replace(invalidXml, " ")
      .trim().replace(/^'+|'+$/g, "").trim() || "Sheet";
    const stem = (length: number) => cut(base, length).trimEnd().replace(/'+$/g, "").trimEnd();
    let unique = stem(31);
    for (let n = 2; used.has(unique.toUpperCase().toLowerCase()); n++) {
      const suffix = " (" + n + ")";
      unique = stem(31 - suffix.length) + suffix;
    }
    used.add(unique.toUpperCase().toLowerCase());
    return unique;
  });
}

export function column(index: number) {
  let name = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    name = String.fromCharCode(65 + (n - 1) % 26) + name;
  }
  return name;
}

function worksheet({ headers, rows, digits, chart }: WorkbookSheet) {
  if (!headers.length || headers.length > 16384 || rows.length >= 1048576
      || rows.some(row => row.length !== headers.length)) throw new Error("XLSX worksheet dimensions");
  const widths = headers.map(header => Math.min(54, Math.max(12, header.length + 4)));
  const body = [headers, ...rows].map((row, i) => {
    const cells = row.map((value, j) => {
      if (value === null) return "";
      const ref = column(j) + (i + 1);
      if (typeof value === "number") {
        if (!Number.isFinite(value)) throw new Error("XLSX non-finite value");
        widths[j] = Math.max(widths[j], 19);
        const magnitude = Math.abs(value);
        const style = digits !== undefined ? 4 + digits : magnitude >= 1e12 || (magnitude > 0 && magnitude < 1e-6) ? 3 : 2;
        return `<c r="${ref}" s="${style}"><v>${value}</v></c>`;
      }
      if (value.length > 32767) throw new Error("XLSX cell length");
      widths[j] = Math.min(54, Math.max(widths[j], Math.min(value.length, 50) + 4));
      return `<c r="${ref}"${i === 0 ? ' s="1"' : ""} t="inlineStr"><is><t xml:space="preserve">${inline(value)}</t></is></c>`;
    });
    return `<row r="${i + 1}">${cells.join("")}</row>`;
  }).join("");
  const columns = widths.map((width, i) => `<col min="${i + 1}" max="${i + 1}" width="${width}" customWidth="1"/>`).join("");
  return `<worksheet xmlns="${sheetNs}" xmlns:r="${relNs}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews><cols>${columns}</cols><sheetData>${body}</sheetData><autoFilter ref="A1:${column(headers.length - 1)}${rows.length + 1}"/>${chart ? '<drawing r:id="rId1"/>' : ""}</worksheet>`;
}

const formats = ["0.##############", "0.##############E+00",
  ...Array.from({ length: 11 }, (_, i) => i === 0 ? "0" : "0." + "0".repeat(i))];
const styles = `<styleSheet xmlns="${sheetNs}">
  <numFmts count="${formats.length}">${formats.map((format, i) => `<numFmt numFmtId="${164 + i}" formatCode="${format}"/>`).join("")}</numFmts>
  <fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
  <fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
  <borders count="1"><border/></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="${formats.length + 2}"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
  <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
  ${formats.map((_, i) => `<xf numFmtId="${164 + i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>`).join("")}</cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>`;

export async function writeWorkbook(sheets: readonly WorkbookSheet[]): Promise<Blob> {
  if (!sheets.length) throw new Error("XLSX has no worksheets");
  const names = sheetNames(sheets);
  const paths = sheets.map((_, i) => `worksheets/sheet${i + 1}.xml`);
  const type = (part: string, kind: string) =>
    `<Override PartName="/xl/${part}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.${kind}+xml"/>`;
  const relationship = (id: number, kind: string, target: string) =>
    `<Relationship Id="rId${id}" Type="${relNs}/${kind}" Target="${target}"/>`;
  const chartFiles: Record<string, string> = {};
  const chartTypes: string[] = [];
  if (sheets.some(sheet => sheet.chart)) {
    const { drawing, scatterChart } = await import("./xlsxChart");
    const rels = (kind: string, target: string) => `<Relationships xmlns="${packageRelNs}">${relationship(1, kind, target)}</Relationships>`;
    sheets.forEach((sheet, i) => {
      if (!sheet.chart) return;
      const n = i + 1;
      const drawingFile = `drawing${n}.xml`, chartFile = `chart${n}.xml`;
      chartTypes.push(
        `<Override PartName="/xl/drawings/${drawingFile}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>`,
        `<Override PartName="/xl/charts/${chartFile}" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>`);
      chartFiles[`xl/worksheets/_rels/sheet${n}.xml.rels`] = rels("drawing", "../drawings/" + drawingFile);
      chartFiles[`xl/drawings/_rels/${drawingFile}.rels`] = rels("chart", "../charts/" + chartFile);
      chartFiles[`xl/drawings/${drawingFile}`] = drawing();
      const data = sheet.chart.dataSheet;
      chartFiles[`xl/charts/${chartFile}`] = scatterChart(sheet.chart, names[data], sheets[data].rows.length);
    });
  }
  return zip({
    "[Content_Types].xml": `<Types xmlns="${typesNs}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>${type("workbook.xml", "sheet.main")}${type("styles.xml", "styles")}${paths.map(p => type(p, "worksheet")).join("")}${chartTypes.join("")}</Types>`,
    "_rels/.rels": `<Relationships xmlns="${packageRelNs}">${relationship(1, "officeDocument", "xl/workbook.xml")}</Relationships>`,
    "xl/workbook.xml": `<workbook xmlns="${sheetNs}" xmlns:r="${relNs}"><bookViews><workbookView activeTab="0"/></bookViews><sheets>${names.map((name, i) => `<sheet name="${xml(name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("")}</sheets></workbook>`,
    "xl/_rels/workbook.xml.rels": `<Relationships xmlns="${packageRelNs}">${paths.map((p, i) => relationship(i + 1, "worksheet", p)).join("")}${relationship(paths.length + 1, "styles", "styles.xml")}</Relationships>`,
    "xl/styles.xml": styles,
    ...Object.fromEntries(sheets.map((sheet, i) => ["xl/" + paths[i], worksheet(sheet)])),
    ...chartFiles,
  }, declaration, XLSX_TYPE);
}
