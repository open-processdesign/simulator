import { getWorkspace } from "@/state/workspace";
import { fileName } from "@/state/persistence";
import { buildReport } from "./model";
/** Build and hand over the report: print dialog (PDF) or a .docx download. */
export async function exportReport(kind, doc, results, issues, t, units, lang) {
    const [{ flowsheetSvg, svgToPng }, render] = await Promise.all([import("./figure"), import("./render")]);
    const model = buildReport(doc, results, issues, t, units, lang);
    const figure = flowsheetSvg(doc, results, getWorkspace());
    if (kind === "pdf") {
        render.printHtml(render.reportHtml(model, figure.svg, lang ?? "en"));
        return;
    }
    const png = await svgToPng(figure.svg, figure.width, figure.height).catch(() => null);
    const blob = await render.reportDocx(model, png, figure);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName(doc).replace(/\.opd\.json$/, "-report.docx");
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 0);
}
