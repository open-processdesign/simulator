import type { ReportModel, Table } from "./model";

export const escapeHtml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function htmlTable(t: Table, numeric = true): string {
  const head = `<tr>${t.head.map((h, i) => `<th${numeric && i > 1 ? ' class="n"' : ""}>${escapeHtml(h)}</th>`).join("")}</tr>`;
  const rows = t.rows.map((r) => `<tr>${r.map((c, i) => `<td${numeric && i > 0 ? ' class="n"' : ""}>${escapeHtml(c)}</td>`).join("")}</tr>`).join("");
  return `<table><thead>${head}</thead><tbody>${rows}</tbody></table>`;
}

/** Self-contained page for the print dialog, which saves it as PDF. */
export function htmlPage(title: string, lang: string, body: string, size = "A4"): string {
  return `<!DOCTYPE html><html lang="${escapeHtml(lang)}"><head><meta charset="utf-8"><title>${escapeHtml(title)}</title><style>
@page { size: ${size}; margin: 16mm; }
body { font: 10pt/1.4 Helvetica, Arial, sans-serif; color: #1F1D1A; }
h1 { font-size: 18pt; margin: 0 0 4pt; } h2 { font-size: 12pt; margin: 14pt 0 4pt; border-bottom: 1px solid #D9733B; padding-bottom: 2pt; }
h3 { font-size: 10pt; margin: 8pt 0 2pt; }
table { border-collapse: collapse; margin: 2pt 0 6pt; } th, td { border: 1px solid #E6E1D8; padding: 2pt 5pt; text-align: left; }
th { background: #F6F3EE; font-weight: 600; } .n { text-align: right; font-variant-numeric: tabular-nums; }
dl { display: grid; grid-template-columns: max-content auto; gap: 1pt 10pt; margin: 4pt 0; } dt { color: #6B655C; } dd { margin: 0; }
.fig svg { max-width: 100%; height: auto; } .note { color: #6B655C; font-size: 8.5pt; } .unit { break-inside: avoid; }
</style></head><body>
${body}
</body></html>`;
}

/** Process report, print-ready (A4). */
export function reportHtml(m: ReportModel, figureSvg: string, lang: string): string {
  return htmlPage(m.title, lang, `<h1>${escapeHtml(m.title)}</h1>${m.description ? `<p>${escapeHtml(m.description)}</p>` : ""}
<dl>${m.meta.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd>`).join("")}</dl>
<p class="note">${escapeHtml(m.disclaimer)}</p>
<h2>${escapeHtml(m.labels.components)}</h2>${htmlTable(m.components, false)}
<h2>${escapeHtml(m.labels.flowsheet)}</h2><div class="fig">${figureSvg}</div>
<h2>${escapeHtml(m.labels.streams)}</h2>${htmlTable(m.streams)}
<h2>${escapeHtml(m.labels.units)}</h2>${m.units.map((u) => `<div class="unit"><h3>${escapeHtml(u.id)} ${u.type ? `<span class="note">${escapeHtml(u.type)}</span>` : ""}</h3>${htmlTable(u.table)}</div>`).join("")}
${m.balance ? `<h2>${escapeHtml(m.labels.balance)}</h2>${htmlTable(m.balance)}` : ""}
<h2>${escapeHtml(m.labels.issues)}</h2>${m.issues.length ? `<ul>${m.issues.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>` : `<p>${escapeHtml(m.labels.no_issues)}</p>`}`);
}

/** Print the report from a hidden frame; the user picks "Save as PDF" in the dialog. */
export function printHtml(html: string): void {
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  document.body.appendChild(frame);
  const win = frame.contentWindow!;
  win.document.open();
  win.document.write(html);
  win.document.close();
  const go = () => {
    win.focus();
    win.print();
    setTimeout(() => frame.remove(), 1000);
  };
  if (win.document.readyState === "complete") setTimeout(go, 50);
  else frame.onload = go;
}

/** Word (.docx) report with the same content; `docx` is loaded only here. */
export async function reportDocx(m: ReportModel, png: Uint8Array | null, size: { width: number; height: number }): Promise<Blob> {
  const d = await import("docx");
  const border = { style: d.BorderStyle.SINGLE, size: 4, color: "E6E1D8" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const table = (t: Table, numeric = true) => new d.Table({
    rows: [t.head, ...t.rows].map((row, r) => new d.TableRow({
      tableHeader: r === 0,
      children: row.map((c, i) => new d.TableCell({
        borders,
        shading: r === 0 ? { type: d.ShadingType.CLEAR, color: "auto", fill: "F6F3EE" } : undefined,
        children: [new d.Paragraph({
          alignment: numeric && i > (r === 0 ? 1 : 0) ? d.AlignmentType.RIGHT : d.AlignmentType.LEFT,
          children: [new d.TextRun({ text: c, bold: r === 0, size: 18 })],
        })],
      })),
    })),
  });
  const h = (text: string, level: (typeof d.HeadingLevel)[keyof typeof d.HeadingLevel]) => new d.Paragraph({ text, heading: level });
  const p = (text: string, opts: { italic?: boolean; color?: string } = {}) =>
    new d.Paragraph({ children: [new d.TextRun({ text, size: 20, ...opts })] });
  const maxW = 600; // points on A4 with margins
  const scale = Math.min(1, maxW / size.width);

  const children: (InstanceType<typeof d.Paragraph> | InstanceType<typeof d.Table>)[] = [
    new d.Paragraph({ text: m.title, heading: d.HeadingLevel.TITLE }),
    ...(m.description ? [p(m.description)] : []),
    ...m.meta.map(([k, v]) => new d.Paragraph({ children: [new d.TextRun({ text: `${k}: `, bold: true, size: 20 }), new d.TextRun({ text: v, size: 20 })] })),
    p(m.disclaimer, { italic: true, color: "6B655C" }),
    h(m.labels.components, d.HeadingLevel.HEADING_1), table(m.components, false),
    h(m.labels.flowsheet, d.HeadingLevel.HEADING_1),
    ...(png ? [new d.Paragraph({ children: [new d.ImageRun({ type: "png", data: png,
      transformation: { width: Math.round(size.width * scale), height: Math.round(size.height * scale) } })] })] : []),
    h(m.labels.streams, d.HeadingLevel.HEADING_1), table(m.streams),
    h(m.labels.units, d.HeadingLevel.HEADING_1),
    ...m.units.flatMap((u) => [h(`${u.id}${u.type ? ` · ${u.type}` : ""}`, d.HeadingLevel.HEADING_2), table(u.table)]),
    ...(m.balance ? [h(m.labels.balance, d.HeadingLevel.HEADING_1), table(m.balance)] : []),
    h(m.labels.issues, d.HeadingLevel.HEADING_1),
    ...(m.issues.length ? m.issues.map((i) => new d.Paragraph({ text: i, bullet: { level: 0 } })) : [p(m.labels.no_issues)]),
  ];
  const wide = m.streams.head.length > 7;
  const doc = new d.Document({
    creator: "Open Process Design",
    title: m.title,
    styles: { default: { document: { run: { font: "Calibri" } } } },
    sections: [{
      properties: { page: { size: { orientation: wide ? d.PageOrientation.LANDSCAPE : d.PageOrientation.PORTRAIT } } },
      children,
    }],
  });
  return d.Packer.toBlob(doc);
}
