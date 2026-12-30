import type { TFunction } from "i18next";
import { renderToStaticMarkup } from "react-dom/server";
import { XYChart } from "@/analysis/charts";
import { bookOf, loadAdvice } from "@/advice/load";
import { loadEvidence } from "@/evidence/load";
import type { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { readChartBook } from "@/results/chartBook";
import { badLogCount, chartLines, compatible, fieldLabel, validLimits } from "@/results/chartData";
import { chartSvg } from "@/results/chartFiles";
import { resolveChart } from "@/results/chartGallery";
import type { ChartField } from "@/results/chartSource";
import { fileName } from "@/state/persistence";
import type { useRun } from "@/state/RunProvider";
import type { Workspace } from "@/state/workspace";
import type { useUnits } from "@/units/UnitSetProvider";
import { advicePart } from "./advice";
import { evidencePart } from "./evidence";
import type { FrozenReport } from "./export";
import { flowsheetSvg } from "./figure";
import { buildReport } from "./model";
import { availableParts, designParts, pageTables, pickResults, sheetPart, standardParts, type Block, type Part, type reportRun } from "./parts";
import { reportHtml, type ReportPage } from "./render";
import type { ReportDesign, SectionKey } from "./template";

export const TITLES: Record<SectionKey, string> = {
  components: "report.components", flowsheet: "report.flowsheet", pid: "report.pid", streams: "results.stream_table",
  units: "results.unit_results", balance: "balance.title", evidence: "results.sections.evidence.title",
  equipment: "results.sections.equipment.title", lines: "results.sections.lines.title",
  instruments: "results.sections.instruments.title", materials: "analysis.material_schedule.title",
  calculations: "results.sections.steps.title", advice: "results.sections.advice.title", issues: "results.messages",
  charts: "ribbon_extra.plots", sheets: "datasheet.button",
};

type Run = NonNullable<ReturnType<typeof reportRun>>;
type Current = ReturnType<typeof useRun>;
type Selected = { streams: string[]; units: string[] };
const plantSections = new Set<SectionKey>(["balance", "evidence", "advice", "materials", "pid", "instruments"]);

export function reportScope(doc: Flowsheet, source: Run, design: ReportDesign, selected: Selected) {
  const { results, identity } = source;
  const scoped = identity.scope !== "full";
  const streamIds = new Set(design.streams === "all" ? Object.keys(results.streams) : selected.streams);
  const unitIds = new Set(design.units === "all" ? doc.units.map(unit => unit.id) : selected.units);
  const streams = doc.streams.filter(s => streamIds.has(s.id) && Object.hasOwn(results.streams, s.id));
  const units = doc.units.filter(u => unitIds.has(u.id) && u.type !== "feed" && u.type !== "product"
    && (!scoped || Object.hasOwn(results.units, u.id) || identity.scope !== "full" && identity.scope.units.includes(u.id)));
  const ids = units.map(u => u.id);
  const shown = { ...results, streams: pickResults(results.streams, streams.map(s => s.id)),
    units: pickResults(results.units, ids), traces: results.traces && pickResults(results.traces, ids) };
  const available = new Set<SectionKey>(availableParts({ ...doc, units, streams }, shown));
  if (!streams.length) for (const part of ["streams", "lines", "evidence"] as const) available.delete(part);
  if (!Object.keys(shown.units).length) available.delete("units");
  if (units.length) available.add("sheets");
  if (!doc.components.length) available.delete("components");
  const book = readChartBook(doc);
  if (!book || book.definitions.some(chart => chart.report)) available.add("charts");
  return { streams, units, shown, book, reason: (key: SectionKey) => {
    if (scoped && plantSections.has(key)) return key === "balance" ? "scope.preview" : "run_history.outside_scope";
    if (available.has(key)) return undefined;
    if (["units", "equipment", "sheets"].includes(key) && design.units === "selected" && !selected.units.length) return "scope_run.selection";
    return "report_publish.unavailable";
  } };
}

type Scope = ReturnType<typeof reportScope>;
type BuildOptions = {
  source: Run; current: Current; design: ReportDesign; scope: Scope; look: Workspace;
  t: TFunction; units: ReturnType<typeof useUnits>; lang: string; client: ReturnType<typeof useEngine>["client"];
};

export async function freezeReport({ source, current, design, scope, look, t, units, lang, client }: BuildOptions): Promise<FrozenReport> {
  const { doc, identity, issues, results } = source;
  const date = new Date(identity.finishedAt ?? identity.startedAt);
  const wanted = (key: SectionKey) => design.sections.some(s => s.key === key && s.on) && !scope.reason(key);
  const workDoc = { ...doc, streams: scope.streams, units: scope.units };
  const model = buildReport(workDoc, scope.shown, issues, t, units, lang, date);
  if (scope.streams.some(stream => stream.label)) {
    model.streams.rows.unshift([t("flowsheet.id"), "", ...scope.streams.map(stream => stream.label ?? stream.id)]);
  }
  model.subtitle = t("report.design");
  const scopeLabel = identity.scope === "full" ? t("run_history.full") : t("run_history.selected", {
    units: identity.scope.units.join(", "), streams: identity.scope.streams.join(", "),
  });
  model.meta.push(
    [t("xy_keep.run"), t("table_view.run", { id: identity.id })],
    [t("report_publish.scope"), scopeLabel],
    [t("table_view.set"), units.set],
  );
  if (design.streams === "selected") model.meta.push([t("table_view.streams"), scope.streams.map(s => s.id).join(", ") || "–"]);
  if (design.units === "selected") model.meta.push([t("table_view.units"), scope.units.map(u => u.id).join(", ") || "–"]);
  if (design.project.trim()) model.meta.unshift([t("report_publish.project"), design.project.trim()]);
  if (design.author.trim()) model.meta.unshift([t("report_publish.author"), design.author.trim()]);
  const page: ReportPage = { orientation: design.page, margin: design.margin, header: `${doc.name} · ${t("table_view.run", { id: identity.id })}` };
  const draw = (pid: boolean) => flowsheetSvg(doc, scope.shown, look, pid ? { value: (kind, v) =>
    `${formatNumber(units.toDisplay(kind, v), lang, units.digits(kind))} ${units.unit(kind)}` } : undefined);
  const parts = standardParts(model, wanted("flowsheet") ? draw(false) : null, false);
  for (const block of parts.find(part => part.key === "units")?.blocks ?? []) {
    if (block.kind !== "heading") continue;
    const label = scope.units.find(unit => unit.id === block.text)?.label;
    if (label) block.note = [block.note, label].filter(Boolean).join(" · ");
  }
  // Preserve the drawing and topology for lists, but use only the report's selected results.
  parts.push(...designParts(workDoc, scope.shown, look.margins, wanted("pid") ? draw(true) : null, t, units, lang));
  if (wanted("sheets")) parts.push(sheetPart(workDoc, scope.shown, issues, scope.units.map(u => u.id), t, units, lang, date));
  if (wanted("charts")) parts.push({ key: "charts", title: t(TITLES.charts), blocks: chartBlocks(doc, current, scope.book, t, lang) });
  if (wanted("evidence")) {
    const evidence = client ? await loadEvidence(client, doc, results).then(evidence => ({ evidence }),
      (error: unknown) => ({ error: String(error) })) : { error: t("engine.loading") };
    parts.push(evidencePart(evidence, scope.shown, true, t, units, lang));
  }
  if (wanted("advice")) {
    const found = client ? await loadAdvice(client, doc, results).catch((error: unknown) => ({ error: String(error) })) : { error: t("engine.loading") };
    parts.push(advicePart(found, bookOf(results), look.hiddenRules, t, units, lang));
  }
  const chosen = design.sections.filter(s => s.on).map(({ key }): Part => {
    const part = !scope.reason(key) && parts.find(item => item.key === key);
    return part ? pageTables(part, design.page === "landscape") : {
      key, title: t(TITLES[key]), blocks: [{ kind: "note", text: t(scope.reason(key) ?? "report_publish.unavailable") }],
    };
  });
  return { model, parts: chosen, page, lang, html: reportHtml(model, chosen, lang, page),
    name: fileName(doc).replace(/\.opd\.json$/, "-design-report.docx") };
}

function chartBlocks(doc: Flowsheet, current: Current, book: Scope["book"], t: TFunction, lang: string): Block[] {
  if (!book) return [{ kind: "note", text: t("xy_keep.invalid_book") }];
  return book.definitions.filter(chart => chart.report).flatMap(chart => {
    const pinned = book.pinned[chart.id];
    const resolved = pinned ? { values: pinned } : resolveChart(chart.source, undefined, doc, current, t, chart.units);
    const { values, missing, reason } = resolved;
    const format = chart.format ?? {};
    const title = format.title?.trim() || chart.name;
    const head: Block = { kind: "heading", text: title };
    const explain = (key: string, options = {}) => [head, { kind: "note", text: t(key, options) } as Block];
    if (!values) return explain(missing ? "xy_keep.missing" : reason ?? "xy_chart.source", { name: missing ?? title });
    const find = (key: string) => values.fields.find(field => field.key === key);
    const keys = [chart.x, ...chart.y, ...(chart.y2 ?? [])];
    const fields = keys.map(find);
    if (fields.some(field => !field) || !chart.y.length) {
      return explain("xy_keep.missing", { name: keys.filter((_, i) => !fields[i]).join(", ") || title });
    }
    const [x, ...ys] = fields as ChartField[];
    const left = ys.slice(0, chart.y.length);
    const right = ys.slice(chart.y.length);
    const mismatch = left.find(field => !compatible(left[0], field)) ?? right.find(field => !compatible(right[0], field));
    if (mismatch) return explain("xy_chart.dimensions", { first: fieldLabel(left[0]), second: fieldLabel(mismatch) });
    if (![format.x, format.y, format.right].every(validLimits)) return explain("xy_keep.bad_limits");
    for (const [axis, n] of [["X", badLogCount(format.x, [x])], ["Y", badLogCount(format.y, left)], ["Y₂", badLogCount(format.right, right)]] as const) {
      if (n) return explain("xy_keep.bad_log", { axis, n });
    }
    const lines = chartLines(x, ys, chart);
    if (!lines.some(line => !line.right && line.points.length) || right.length && !lines.some(line => line.right && line.points.length)) {
      return explain("xy_chart.points");
    }
    const label = (field: ChartField, custom?: string, many?: string) => fieldLabel({ ...field, label: custom?.trim() || many || field.label });
    const labels = { title: "", x: label(x, format.x?.title), y: label(left[0], format.y?.title, left.length > 1 ? "Y" : undefined),
      right: right.length ? label(right[0], format.right?.title, right.length > 1 ? "Y₂" : undefined) : undefined };
    const markup = renderToStaticMarkup(<XYChart title={title} xLabel={labels.x} yLabel={labels.y} yRightLabel={labels.right}
      lines={lines} xValues={x.values} integerX={x.kind === "stage"} xOptions={format.x} yOptions={format.y} rightOptions={format.right}
      grid={format.grid} legend={false} thin />);
    const parsed = new DOMParser().parseFromString(markup, "text/html").querySelector("svg")!;
    const { svgText, width, height } = chartSvg(parsed, labels, format.legend === false ? [] : lines, []);
    const detail = [t(pinned ? "xy_keep.pinned" : "xy_keep.live"), t("table_view.run", { id: values.run.id }),
      new Date(values.run.date).toLocaleString(lang), chart.units, values.context].filter(Boolean).join(" · ");
    return [head, { kind: "note", text: detail }, { kind: "figure", figure: { svg: svgText, width, height } }];
  });
}
