import { escapeHtml, htmlPage } from "@/report/render";

export interface SafetyPrint {
  title: string; lang: string; statement: string;
  facts: [string, string][];
  /** Empty tables are left out. */
  tables: { title: string; head: string[]; rows: string[][] }[];
}

/** Print-ready safety record (T270), in the style of the process report. */
export function safetyHtml(m: SafetyPrint): string {
  const cell = (text: string) => escapeHtml(text).replace(/\n/g, "<br>");
  const table = (t: SafetyPrint["tables"][number]) => `<h2>${escapeHtml(t.title)}</h2><table><thead><tr>${t.head.map((h) => `<th>${cell(h)}</th>`).join("")}</tr></thead><tbody>${
    t.rows.map((r) => `<tr>${r.map((c) => `<td>${cell(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  return htmlPage(m.title, m.lang, `<h1>${escapeHtml(m.title)}</h1>
<dl>${m.facts.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd>`).join("")}</dl>
<p class="note">${escapeHtml(m.statement)}</p>
${m.tables.filter((t) => t.rows.length).map(table).join("\n")}`, "A4 landscape");
}
