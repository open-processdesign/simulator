import { isRtl, scriptOf, scriptStyle } from "@/i18n/scripts";
import type { ReportModel, Table } from "./model";
import type { Block, Part } from "./parts";

/** What the renderers need of a report: its head and its parts, whatever they are about. */
type Head = Pick<ReportModel, "title" | "subtitle" | "description" | "meta" | "disclaimer">;
type AnyPart = Omit<Part, "key">;
export type ReportPage = { orientation: "portrait" | "landscape"; margin: "normal" | "narrow"; header: string };
const marginMm = (page: ReportPage) => page.margin === "narrow" ? 12 : 18;

export const escapeHtml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function htmlTable(t: Table): string {
  const cell = (tag: "th" | "td", c: string, i: number) => `<${tag}${isNumeric(t, i, tag === "th") ? ' class="n"' : ""}>${escapeHtml(c)}</${tag}>`;
  const row = (tag: "th" | "td", cells: string[]) => `<tr>${cells.map((c, i) => cell(tag, c, i)).join("")}</tr>`;
  return `<table><thead>${row("th", t.head)}</thead><tbody>${t.rows.map((r) => row("td", r)).join("")}</tbody></table>`;
}

const isNumeric = (t: Table, i: number, head: boolean) => (t.numeric ? t.numeric[i] : i > (head ? 1 : 0));

function htmlBlock(b: Block): string {
  switch (b.kind) {
    case "table": return b.newPage ? `<div class="page-break">${htmlTable(b.table)}</div>` : htmlTable(b.table);
    case "figure": return `<div class="fig">${b.figure.svg}</div>`;
    case "heading": return `<h3${b.newPage ? ' class="page-break"' : ""}>${escapeHtml(b.text)}${b.note ? ` <span class="note">${escapeHtml(b.note)}</span>` : ""}</h3>`;
    case "step": return `<h4>${escapeHtml(b.text)}</h4>`;
    case "equation": return `<p class="eq">${escapeHtml(b.text)}</p>`;
    case "list": return `<ul>${b.items.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>`;
    default: return `<p${b.kind === "note" ? ' class="note"' : ""}>${escapeHtml(b.text)}</p>`;
  }
}

/** Self-contained page for the print dialog, which saves it as PDF. */
export function htmlPage(title: string, lang: string, body: string, size = "A4", page?: ReportPage): string {
  return `<!DOCTYPE html><html lang="${escapeHtml(lang)}" dir="${isRtl(lang) ? "rtl" : "ltr"}"><head><meta charset="utf-8"><title>${escapeHtml(title)}</title><style>
@page { size: ${size}; margin: 16mm; }
body { font: 10pt/1.4 Helvetica, Arial, sans-serif; color: #1F1D1A; }
h1 { font-size: 18pt; margin: 0 0 4pt; } h2 { font-size: 12pt; margin: 14pt 0 4pt; border-bottom: 1px solid #D9733B; padding-bottom: 2pt; }
@page wide { size: A4 landscape; } .wide { page: wide; } .wide table { font-size: 8.5pt; }
h2, h3, h4 { break-after: avoid; } h3 { font-size: 10pt; margin: 8pt 0 2pt; } h4 { font-size: 9.5pt; font-weight: 600; margin: 6pt 0 1pt; } p { margin: 2pt 0 4pt; }
table, tr { break-inside: avoid; } .eq { font-family: Cambria, Georgia, serif; }
table { border-collapse: collapse; margin: 2pt 0 6pt; } th, td { border: 1px solid #E6E1D8; padding: 2pt 5pt; text-align: start; }
th { background: #F6F3EE; font-weight: 600; } .n { text-align: right; font-variant-numeric: tabular-nums; } .n, .eq, .fig svg { direction: ltr; unicode-bidi: isolate; }
dl { display: grid; grid-template-columns: max-content auto; gap: 1pt 10pt; margin: 4pt 0; } dt { color: #6B655C; } dd { margin: 0; }
.fig svg { max-width: 100%; height: auto; } .note { color: #6B655C; font-size: 8.5pt; } .unit { break-inside: avoid; }
${page ? `
@page {
  margin: ${marginMm(page)}mm;
  @top-center { content: ${cssString(page.header)}; font: 8pt Arial, sans-serif; }
  @bottom-center { content: counter(page) " / " counter(pages); font: 8pt Arial, sans-serif; }
}
body { margin: 0; overflow-wrap: anywhere; }
table { width: 100%; table-layout: fixed; break-inside: auto; }
tr, .fig { break-inside: avoid; } thead { display: table-header-group; }
th, td { padding-inline: 3pt; }
.fig svg { max-height: ${(page.orientation === "portrait" ? 297 : 210) - 2 * marginMm(page) - 15}mm; }
.page-break { break-before: page; }
@media screen {
  body { box-sizing: border-box; max-width: ${page.orientation === "portrait" ? 210 : 297}mm; margin: auto; padding: clamp(10px, 4vw, ${marginMm(page)}mm); }
  .page-break { margin-block-start: 1.5em; }
}
${scriptStyle(lang)}
` : ""}
</style></head><body>
${body}
</body></html>`;
}

/** Report, print-ready (A4; parts with wide tables on landscape pages). */
const cssString = (s: string) => `"${Array.from(s, ch => `\\${ch.codePointAt(0)!.toString(16)} `).join("")}"`;

export function reportHtml(m: Head, parts: AnyPart[], lang: string, page?: ReportPage): string {
  return htmlPage(m.title, lang, `<h1>${escapeHtml(m.title)}</h1>${m.subtitle ? `<p>${escapeHtml(m.subtitle)}</p>` : ""}${m.description ? `<p>${escapeHtml(m.description)}</p>` : ""}
<dl>${m.meta.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd>`).join("")}</dl>
<p class="note">${escapeHtml(m.disclaimer)}</p>
${parts.map((p) => `<section${!page && p.wide ? ' class="wide"' : ""}><h2>${escapeHtml(p.title)}</h2>${p.blocks.map(htmlBlock).join("\n")}</section>`).join("\n")}`, page ? `A4 ${page.orientation}` : "A4", page);
}

/** Print the report from a hidden frame; the user picks "Save as PDF" in the dialog. */
export function printHtml(html: string, eligible = () => true, onStale = () => {}): void {
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  document.body.appendChild(frame);
  const win = frame.contentWindow!;
  win.document.open();
  win.document.write(html);
  win.document.close();
  const style = win.document.createElement("style");
  style.textContent = scriptStyle(win.document.documentElement.lang);
  win.document.head.append(style);
  const go = async () => {
    await win.document.fonts?.ready; // a font that is still on its way would print as empty boxes
    if (!eligible()) {
      frame.remove();
      onStale();
      return;
    }
    win.focus();
    win.print();
    setTimeout(() => frame.remove(), 1000);
  };
  if (win.document.readyState === "complete") setTimeout(() => void go(), 50);
  else frame.onload = () => void go();
}

/**
 * Word (.docx) report with the same content; `docx` is loaded only here. The file names a font for the script of the language (T1444)
 * and does not hold it: Word puts one of its own in place of a font that a computer does not have.
 */
export async function reportDocx(m: Head, parts: AnyPart[], lang = "en", page?: ReportPage): Promise<Blob> {
  const d = await import("docx");
  const rtl = isRtl(lang);
  const twips = (mm: number) => Math.round(mm * 1440 / 25.4);
  const landscape = page?.orientation === "landscape";
  const border = { style: d.BorderStyle.SINGLE, size: 4, color: "E6E1D8" };
  const borders = { top: border, bottom: border, left: border, right: border };
  /** One text; Arabic letters make a run from right to left, a formula or a number does not. */
  const words = (text: string, opts: { bold?: boolean; italic?: boolean; color?: string; size?: number } = {}) =>
    ({ bidirectional: rtl, children: [new d.TextRun({ text, rightToLeft: rtl && /\p{Script=Arabic}/u.test(text), ...opts })] });
  const table = (t: Table) => new d.Table({
    visuallyRightToLeft: rtl,
    ...(page ? { width: { size: 100, type: d.WidthType.PERCENTAGE }, layout: d.TableLayoutType.FIXED,
      columnWidths: t.head.map(() => Math.floor(twips((landscape ? 297 : 210) - 2 * marginMm(page)) / t.head.length)) } : {}),
    rows: [t.head, ...t.rows].map((row, r) => new d.TableRow({
      tableHeader: r === 0 ? true : undefined,
      cantSplit: page ? true : undefined,
      children: row.map((c, i) => new d.TableCell({
        borders,
        shading: r === 0 ? { type: d.ShadingType.CLEAR, color: "auto", fill: "F6F3EE" } : undefined,
        children: [new d.Paragraph({
          // Numbers keep their direction; words go with the language (T1449).
          alignment: isNumeric(t, i, r === 0) ? d.AlignmentType.RIGHT : d.AlignmentType.START,
          ...(rtl && !isNumeric(t, i, false) ? words(c, { bold: r === 0, size: 18 }) : { children: [new d.TextRun({ text: c, bold: r === 0, size: 18 })] }),
        })],
      })),
    })),
  });
  const h = (text: string, level: (typeof d.HeadingLevel)[keyof typeof d.HeadingLevel], pageBreakBefore?: boolean) =>
    new d.Paragraph({ ...words(text), heading: level, keepNext: true, pageBreakBefore });
  const p = (text: string, opts: { italic?: boolean; color?: string } = {}) =>
    new d.Paragraph(words(text, { size: 20, ...opts }));
  const figure = ({ width, height, png }: Extract<Block, { kind: "figure" }>["figure"]) => {
    const mmToPx = (mm: number) => mm * 96 / 25.4;
    const scale = page ? Math.min(1, mmToPx((landscape ? 297 : 210) - 2 * marginMm(page)) / width,
      mmToPx((landscape ? 210 : 297) - 2 * marginMm(page) - 15) / height) : Math.min(1, 600 / width);
    return png ? [new d.Paragraph({ children: [new d.ImageRun({ type: "png", data: png,
      transformation: { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) } })] })] : [];
  };
  type Child = InstanceType<typeof d.Paragraph> | InstanceType<typeof d.Table>;
  const block = (b: Block): Child[] => {
    switch (b.kind) {
      case "table": return [...(b.newPage ? [new d.Paragraph({ pageBreakBefore: true, keepNext: true, spacing: { after: 0 }, children: [new d.TextRun({ text: "", size: 2 })] })] : []), table(b.table), p("")];
      case "figure": return figure(b.figure);
      case "heading": return [h(`${b.text}${b.note ? ` · ${b.note}` : ""}`, d.HeadingLevel.HEADING_2, b.newPage)];
      case "step": return [h(b.text, d.HeadingLevel.HEADING_3)];
      case "list": return b.items.map((text) => new d.Paragraph({ ...words(text), bullet: { level: 0 } }));
      case "note": return [p(b.text, { italic: true, color: "6B655C" })];
      default: return [p(b.text)];
    }
  };

  // Word sets the page direction per section, so parts of the same direction share one.
  const sections: { wide: boolean; children: Child[] }[] = [{ wide: landscape, children: [
    new d.Paragraph({ ...words(m.title), heading: d.HeadingLevel.TITLE }),
    ...(m.subtitle ? [p(m.subtitle)] : []),
    ...(m.description ? [p(m.description)] : []),
    ...m.meta.map(([k, v]) => new d.Paragraph({ bidirectional: rtl, children: [new d.TextRun({ text: `${k}: `, bold: true, size: 20, rightToLeft: rtl }), new d.TextRun({ text: v, size: 20 })] })),
    p(m.disclaimer, { italic: true, color: "6B655C" }),
  ] }];
  for (const part of parts) {
    const wide = page ? landscape : !!part.wide;
    if (sections[sections.length - 1].wide !== wide) sections.push({ wide, children: [] });
    sections[sections.length - 1].children.push(h(part.title, d.HeadingLevel.HEADING_1), ...part.blocks.flatMap(block));
  }
  const doc = new d.Document({
    creator: "Open Process Design",
    title: m.title,
    styles: { default: { document: { run: { font: { ascii: "Calibri", hAnsi: "Calibri", eastAsia: "Calibri", cs: "Calibri", ...scriptOf(lang)?.word } } } } },
    sections: sections.map(({ wide, children }) => ({
      properties: { page: {
        size: { orientation: wide ? d.PageOrientation.LANDSCAPE : d.PageOrientation.PORTRAIT, ...(page ? { width: twips(210), height: twips(297) } : {}) },
        margin: page && { top: twips(marginMm(page)), bottom: twips(marginMm(page)), left: twips(marginMm(page)), right: twips(marginMm(page)), header: twips(5), footer: twips(5) },
      } },
      headers: page && { default: new d.Header({ children: [new d.Paragraph({ ...words(page.header, { size: 16 }), alignment: d.AlignmentType.CENTER })] }) },
      footers: page && { default: new d.Footer({ children: [new d.Paragraph({ alignment: d.AlignmentType.CENTER, children: [
        new d.TextRun({ size: 16, children: [d.PageNumber.CURRENT, " / ", d.PageNumber.TOTAL_PAGES] }),
      ] })] }) },
      children,
    })),
  });
  return d.Packer.toBlob(doc);
}
