import { getWorkspace } from "@/state/workspace";
import type { TFunction } from "i18next";
import { plain } from "@/i18n/scripts";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fileName } from "@/state/persistence";
import type { Margins } from "@/results/documents";
import type { Book } from "@/advice/load";
import type { Found } from "@/advice/types";
import type { Evidences } from "@/evidence/types";
import type { Units } from "./model";
import type { Figure, PartKey } from "./parts";
import type { MethodReport } from "./methods";
import type { SequenceTexts } from "./sequences";
import type { ReportModel } from "./model";
import type { Part } from "./parts";
import type { ReportPage } from "./render";

export type FrozenReport = {
  model: ReportModel;
  parts: Part[];
  page: ReportPage;
  lang: string;
  html: string;
  name: string;
};

/** The preview already owns the content. Export only encodes it in the requested format. */
export async function publishReport(format: "pdf" | "docx", source: FrozenReport,
  eligible: () => boolean, stale: () => void) {
  if (!eligible()) return stale();
  const render = await import("./render");
  if (!eligible()) return stale();
  if (format === "pdf") return render.printHtml(source.html, eligible, stale);

  const { svgToPng } = await import("./figure");
  const parts: Part[] = [];
  for (const part of source.parts) {
    const blocks: Part["blocks"] = [];
    for (const block of part.blocks) {
      if (!eligible()) return stale();
      if (block.kind !== "figure" || block.figure.png) {
        blocks.push(block);
        continue;
      }
      const { svg, width, height } = block.figure;
      const png = await svgToPng(svg, width, height, Math.min(2, 2400 / Math.max(width, height)));
      blocks.push({ kind: "figure", figure: { ...block.figure, png } });
    }
    parts.push({ ...part, blocks });
  }
  if (!eligible()) return stale();
  const blob = await render.reportDocx(source.model, parts, source.lang, source.page);
  if (!eligible()) return stale();
  save(blob, source.name);
}

/** What the design report adds to the run: the parts wanted, the margins and how values read on the P&ID. */
export interface DesignOptions { parts: readonly PartKey[]; margins: Margins; value: DrawingValue; advice: () => Promise<{ found: Found; book: Book }> }

/** Build and hand over the report: print dialog (PDF) or a .docx download. With `design` it is the design report (T285). */
export async function exportReport(kind: "pdf" | "docx", doc: Flowsheet, results: RunResults, issues: EngineIssue[],
  t: TFunction, units: Units, lang: string | undefined, evidence: () => Promise<Evidences>, design?: DesignOptions, eligible = () => true): Promise<void> {
  if (!eligible()) return;
  const [{ flowsheetSvg, svgToPng }, render, { designParts, hasPid, inOrder, standardParts, PARTS }, { evidencePart }, { buildReport }] =
    await Promise.all([import("./figure"), import("./render"), import("./parts"), import("./evidence"), import("./model")]);
  const model = buildReport(doc, results, issues, t, units, lang);
  if (design) model.subtitle = t("report.design");
  const figure = async (drawn: ReturnType<typeof flowsheetSvg>): Promise<Figure> =>
    ({ ...drawn, png: kind === "docx" ? await svgToPng(drawn.svg, drawn.width, drawn.height).catch(() => null) : null });
  const look = getWorkspace();
  const wanted = design ? design.parts : PARTS;
  const parts = standardParts(model, await figure(flowsheetSvg(doc, results, look)));
  if (wanted.includes("evidence")) {
    const found = await evidence().then((e) => ({ evidence: e }), (e: unknown) => ({ error: e instanceof Error ? e.message : String(e) }));
    parts.push(evidencePart(found, results, !!design, t, units, lang));
  }
  if (design && wanted.includes("advice")) {
    const [{ advicePart }, answer] = await Promise.all([import("./advice"), design.advice().catch((e: unknown) => ({ found: { error: e instanceof Error ? e.message : String(e) }, book: { tried: {}, failed: {} } }))]);
    parts.push(advicePart(answer.found, answer.book, look.hiddenRules, t, units, lang));
  }
  if (design) {
    const pid = hasPid(doc) && wanted.includes("pid") ? await figure(flowsheetSvg(doc, results, look, { value: design.value })) : null;
    parts.push(...designParts(doc, results, design.margins, pid, t, units, lang));
  }
  const chosen = inOrder(parts, wanted);
  if (!eligible()) return;
  if (kind === "pdf") render.printHtml(render.reportHtml(model, chosen, lang ?? "en"));
  else {
    const file = await render.reportDocx(model, chosen, lang);
    if (eligible()) save(file, fileName(doc).replace(/\.opd\.json$/, design ? "-design-report.docx" : "-report.docx"));
  }
}

/** The report of a comparison of distillation sequences (T1375), printed or as a Word file. */
export async function exportSequenceReport(kind: "pdf" | "docx", texts: SequenceTexts, name = "sequences"): Promise<void> {
  const [{ sequenceReport }, render] = await Promise.all([import("./sequences"), import("./render")]);
  const { model, parts } = sequenceReport(texts);
  if (kind === "pdf") render.printHtml(render.reportHtml(model, parts, texts.lang ?? "en"));
  else save(await render.reportDocx(model, parts, texts.lang), `${name}-report.docx`);
}

/** The report of a comparison of property methods (T1422), printed or as a Word file. */
export async function exportMethodReport(kind: "pdf" | "docx", report: MethodReport, t: TFunction, units: Units, lang: string | undefined): Promise<void> {
  const [{ methodReport }, render] = await Promise.all([import("./methods"), import("./render")]);
  const { model, parts } = methodReport(report, t, units, lang);
  if (kind === "pdf") render.printHtml(render.reportHtml(model, parts, lang ?? "en"));
  else save(await render.reportDocx(model, parts, lang), fileName(report.doc).replace(/\.opd\.json$/, "-methods.docx"));
}

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = plain(name);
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
  lang: string | undefined, only?: string, eligible = () => true): Promise<void> {
  const [{ buildDatasheet, datasheetHtml, datasheetUnits }, render] = await Promise.all([import("./datasheet"), import("./render")]);
  if (!eligible()) return;
  const ids = only ? [only] : datasheetUnits(doc, results);
  const sheets = ids.map((id) => buildDatasheet(doc, results, issues, id, t, units, lang));
  render.printHtml(datasheetHtml(sheets, t("datasheet.file", { name: doc.name }), t("app.disclaimer"), lang ?? "en"));
}
