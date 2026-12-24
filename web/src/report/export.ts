import { getWorkspace } from "@/state/workspace";
import type { TFunction } from "i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fileName } from "@/state/persistence";
import { buildReport, type Units } from "./model";

/** Build and hand over the report: print dialog (PDF) or a .docx download. */
export async function exportReport(kind: "pdf" | "docx", doc: Flowsheet, results: RunResults, issues: EngineIssue[],
  t: TFunction, units: Units, lang: string | undefined): Promise<void> {
  const [{ flowsheetSvg, svgToPng }, render] = await Promise.all([import("./figure"), import("./render")]);
  const model = buildReport(doc, results, issues, t, units, lang);
  const figure = flowsheetSvg(doc, results, getWorkspace());
  if (kind === "pdf") {
    render.printHtml(render.reportHtml(model, figure.svg, lang ?? "en"));
    return;
  }
  const png = await svgToPng(figure.svg, figure.width, figure.height).catch(() => null);
  const blob = await render.reportDocx(model, png, figure);
  save(blob, fileName(doc).replace(/\.opd\.json$/, "-report.docx"));
}

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export type DrawingFormat = "svg" | "png" | "dxf";
/** Longest side of a picture in pixels; larger canvases fail in some browsers. */
const LONGEST = 8000;

/** The drawing as it is shown, PFD or P&ID, as a file (T280). Values appear only with current results. */
export async function exportDrawing(format: DrawingFormat, doc: Flowsheet, results: RunResults | undefined, value: DrawingValue): Promise<void> {
  const { flowsheetSvg, svgToPng } = await import("./figure");
  const look = getWorkspace();
  const pid = look.drawing === "pid";
  const { svg, width, height } = flowsheetSvg(doc, results, look, pid ? { value } : undefined);
  const name = fileName(doc).replace(/\.opd\.json$/, `-${pid ? "pid" : "pfd"}.${format}`);
  if (format === "svg") save(new Blob([svg], { type: "image/svg+xml" }), name);
  else if (format === "dxf") save(new Blob([(await import("./dxf")).svgToDxf(svg)], { type: "image/vnd.dxf" }), name);
  else save(new Blob([await svgToPng(svg, width, height, Math.min(4, LONGEST / Math.max(width, height))) as BlobPart], { type: "image/png" }), name);
}
type DrawingValue = (name: "temperature" | "pressure" | "molar_flow", si: number) => string;

/** Datasheets of every unit, or of one, through the print dialog (T219). */
export async function exportDatasheets(doc: Flowsheet, results: RunResults, issues: EngineIssue[], t: TFunction, units: Units,
  lang: string | undefined, only?: string): Promise<void> {
  const [{ buildDatasheet, datasheetHtml, datasheetUnits }, render] = await Promise.all([import("./datasheet"), import("./render")]);
  const ids = only ? [only] : datasheetUnits(doc, results);
  const sheets = ids.map((id) => buildDatasheet(doc, results, issues, id, t, units, lang));
  render.printHtml(datasheetHtml(sheets, t("datasheet.file", { name: doc.name }), t("app.disclaimer"), lang ?? "en"));
}
