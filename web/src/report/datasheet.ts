/**
 * Equipment datasheets (T219, D154): one page per unit of the last run with its identification,
 * operating conditions, entered specifications and options, results, the assumptions behind the
 * numbers and an empty revision block. All values are converted to the current unit set and
 * labelled with their unit; nothing is calculated here.
 */
import type { TFunction } from "i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { isRtl } from "@/i18n/scripts";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { resultName } from "@/results/UnitResults";
import type { RunResults } from "@/state/RunProvider";
import { kindOf } from "@/units/units";
import type { Table, Units } from "./model";

export interface Datasheet {
  title: string;
  meta: [string, string][];
  sections: { title: string; table: Table }[];
  assumptions: string[];
  revision: Table;
  labels: Record<"assumptions" | "revision", string>;
}

const STREAM_ROWS = ["temperature", "pressure", "molar_flow", "mass_flow", "volumetric_flow", "density", "viscosity"] as const;

/** Options of a unit as "path: value" rows; numbers are SI as stored in the file. */
function flatten(value: unknown, path = ""): [string, string][] {
  if (value !== null && typeof value === "object" && !Array.isArray(value)) {
    return Object.entries(value as Record<string, unknown>).flatMap(([k, v]) => flatten(v, path ? `${path}.${k}` : k));
  }
  return [[path, Array.isArray(value) ? JSON.stringify(value) : String(value)]];
}

export function buildDatasheet(doc: Flowsheet, results: RunResults, issues: EngineIssue[], id: string, t: TFunction,
  units: Units, lang: string | undefined, now = new Date()): Datasheet {
  const unit = doc.units.find((u) => u.id === id)!;
  const show = (kind: string, v: number | undefined) => (v === undefined ? "–" : formatNumber(units.toDisplay(kind, v), lang, units.digits(kind)));
  const frac = (v: number | undefined) => (v === undefined ? "–" : formatNumber(v, lang, 4));
  const connected = doc.streams.filter((s) => (s.to.unit === id || s.from.unit === id) && results.streams[s.id]);
  const sections: Datasheet["sections"] = [];

  if (connected.length) {
    const port = (s: (typeof connected)[number]) => s.to.unit === id
      ? `${t("datasheet.inlet")} · ${t(`flowsheet.ports.${s.to.port}`, { defaultValue: s.to.port })}`
      : `${t("datasheet.outlet")} · ${t(`flowsheet.ports.${s.from.port}`, { defaultValue: s.from.port })}`;
    const rows: string[][] = [
      [t("datasheet.connection"), "", ...connected.map(port)],
      ...STREAM_ROWS.filter((f) => connected.some((s) => results.streams[s.id][f] !== undefined))
        .map((f) => [t(`flowsheet.specs.${f}`, { defaultValue: t(`properties.${f}`, { defaultValue: f }) }), units.unit(f),
          ...connected.map((s) => show(f, results.streams[s.id][f]?.value))]),
      [t("flowsheet.specs.vapor_fraction"), "–", ...connected.map((s) => frac(results.streams[s.id].vapor_fraction?.value))],
      ...doc.components.map((c) => [`x ${c.name}`, "–", ...connected.map((s) => frac(results.streams[s.id].mole_fractions?.[c.id]))]),
    ];
    sections.push({ title: t("datasheet.conditions"), table: { head: [t("flowsheet.stream"), t("results.unit_col"), ...connected.map((s) => s.id)], rows } });
  }

  const specs = Object.entries(unit.specs ?? {});
  if (specs.length) {
    sections.push({ title: t("datasheet.specifications"), table: { head: [t("csv.quantity"), t("csv.value"), t("results.unit_col")],
      rows: specs.map(([name, q]) => [t(`flowsheet.specs.${name}`, { defaultValue: name }), show(kindOf(name), q.value), units.unit(kindOf(name))]) } });
  }
  const values = results.units[id];
  if (values && Object.keys(values).length) {
    sections.push({ title: t("datasheet.results"), table: { head: [t("csv.quantity"), t("csv.value"), t("results.unit_col")],
      rows: Object.entries(values).map(([name, q]) => [resultName(t, name), show(name, q.value), units.unit(name)]) } });
  }
  const options = flatten(unit.options ?? {}).filter(([path]) => path);
  if (options.length) {
    sections.push({ title: t("datasheet.options"), table: { head: [t("csv.quantity"), t("csv.value")], rows: options } });
  }

  const package_ = t(`thermo.packages.${doc.thermo.package}.name`, { defaultValue: doc.thermo.package });
  const own = issues.filter((i) => i.target?.id === id).map((i) => issueText(t, i));
  return {
    title: t("datasheet.title", { id }),
    meta: [
      [t("datasheet.tag"), id],
      [t("datasheet.type"), t(`units.${unit.type}`, { defaultValue: unit.type })],
      ...(unit.label ? [[t("datasheet.service"), unit.label] as [string, string]] : []),
      [t("datasheet.process"), doc.name],
      [t("report.date"), now.toLocaleString(lang, { dateStyle: "medium" })],
      [t("report.status"), results.converged ? t("report.converged") : t("report.not_converged")],
    ],
    sections,
    assumptions: [
      t("datasheet.steady", { engine: results.engine_version }),
      t("datasheet.property", { package: package_ }),
      t("datasheet.margin"),
      ...(options.length ? [t("datasheet.si_options")] : []),
      ...own,
    ],
    revision: { head: [t("datasheet.rev"), t("report.date"), t("datasheet.description"), t("datasheet.prepared"), t("datasheet.checked"), t("datasheet.approved")],
      rows: [["0", "", "", "", "", ""], ["", "", "", "", "", ""]] },
    labels: { assumptions: t("datasheet.assumptions"), revision: t("datasheet.revision") },
  };
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function table(t: Table, numeric: boolean): string {
  const head = `<tr>${t.head.map((h, i) => `<th${numeric && i > 1 ? ' class="n"' : ""}>${esc(h)}</th>`).join("")}</tr>`;
  const rows = t.rows.map((r) => `<tr>${r.map((c, i) => `<td${numeric && i > 0 ? ' class="n"' : ""}>${esc(c)}</td>`).join("")}</tr>`).join("");
  return `<table><thead>${head}</thead><tbody>${rows}</tbody></table>`;
}

/** Print-ready HTML (A4), one datasheet per page; the print dialog saves it as PDF. */
export function datasheetHtml(sheets: Datasheet[], title: string, disclaimer: string, lang: string): string {
  const page = (d: Datasheet) => `<section class="sheet"><h1>${esc(d.title)}</h1>
<dl>${d.meta.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>
${d.sections.map((s) => `<h2>${esc(s.title)}</h2>${table(s.table, s.table.head.length > 2)}`).join("\n")}
<h2>${esc(d.labels.assumptions)}</h2><ul>${d.assumptions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>
<h2>${esc(d.labels.revision)}</h2>${table(d.revision, false)}
<p class="note">${esc(disclaimer)}</p></section>`;
  return `<!DOCTYPE html><html lang="${esc(lang)}" dir="${isRtl(lang) ? "rtl" : "ltr"}"><head><meta charset="utf-8"><title>${esc(title)}</title><style>
@page { size: A4; margin: 14mm; }
body { font: 9.5pt/1.35 Helvetica, Arial, sans-serif; color: #1F1D1A; }
.sheet { break-after: page; } .sheet:last-child { break-after: auto; }
h1 { font-size: 15pt; margin: 0 0 4pt; } h2 { font-size: 10.5pt; margin: 10pt 0 3pt; border-bottom: 1px solid #D9733B; padding-bottom: 2pt; }
table { border-collapse: collapse; margin: 2pt 0 4pt; width: 100%; } th, td { border: 1px solid #E6E1D8; padding: 2pt 4pt; text-align: start; }
th { background: #F6F3EE; font-weight: 600; } .n { text-align: right; font-variant-numeric: tabular-nums; direction: ltr; unicode-bidi: isolate; } td:empty { height: 12pt; }
dl { display: grid; grid-template-columns: max-content auto; gap: 1pt 10pt; margin: 4pt 0; } dt { color: #6B655C; } dd { margin: 0; }
.note { color: #6B655C; font-size: 8pt; }
</style></head><body>
${sheets.map(page).join("\n")}
</body></html>`;
}

/** Units of the last run that get a datasheet: everything but feeds and products. */
export function datasheetUnits(doc: Flowsheet, results: RunResults): string[] {
  return doc.units.filter((u) => u.type !== "feed" && u.type !== "product" && (results.units[u.id] || doc.streams.some((s) => s.to.unit === u.id))).map((u) => u.id);
}
