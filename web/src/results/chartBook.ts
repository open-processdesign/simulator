import { isNumber } from "@/analysis/charts";
import type { Flowsheet } from "@/opd/types";
import { UNIT_SETS } from "@/units/units";
import { validLimits } from "./chartData";
import type { ChartBook, ChartDefinition, ChartSource, ChartValues, SavedChart } from "./chartSource";
import { readView } from "./tableSelection";

export const CHART_LIMIT = 16;
export const PIN_LIMIT = 6;
export const PIN_CELLS = 20_000;
const PIN_BYTES = 1024 * 1024;
export const SERIES_LIMIT = 8;
export const emptyBook: ChartBook = { version: 1, definitions: [], pinned: {} };

function validSource(source: ChartSource) {
  switch (source?.kind) {
    case "table": return !!readView(JSON.stringify(source.view));
    case "profile": return typeof source.unitId === "string";
    case "sensitivity": return true;
    case "pump":
    case "phase":
    case "envelope": return typeof source.key === "string";
    default: return false;
  }
}

const keys = (value: unknown): value is string[] => Array.isArray(value) && value.every(k => typeof k === "string");

function validDefinition(chart: SavedChart) {
  if (!chart || typeof chart.id !== "string" || !/^chart-[\w-]+$/.test(chart.id) ||
      typeof chart.name !== "string" || typeof chart.x !== "string" || !validSource(chart.source) ||
      !UNIT_SETS.includes(chart.units) || !keys(chart.y) || chart.y2 !== undefined && !keys(chart.y2)) return false;
  const plotted = [...chart.y, ...chart.y2 ?? []];
  return plotted.length <= SERIES_LIMIT && new Set(plotted).size === plotted.length && !plotted.includes(chart.x)
    && (!chart.format || [chart.format.title, chart.format.x?.title, chart.format.y?.title, chart.format.right?.title]
      .every(title => title === undefined || typeof title === "string"))
    && [chart.format?.x, chart.format?.y, chart.format?.right].every(validLimits);
}

const cells = (values: ChartValues) => values.fields.reduce((sum, field) => sum + field.values.length, 0);
const bytes = (pinned: ChartBook["pinned"]) => new TextEncoder().encode(JSON.stringify(pinned)).length;

function validValues(values: ChartValues) {
  return values && (typeof values.run?.id === "string" || isNumber(values.run?.id)) &&
    typeof values.run?.date === "string" && typeof values.run?.document === "string" &&
    (values.context === undefined || typeof values.context === "string") &&
    (values.categories === undefined || keys(values.categories)) &&
    Array.isArray(values.fields) && values.fields.every(field => field &&
      [field.key, field.label, field.kind, field.unit].every(value => typeof value === "string") &&
      Array.isArray(field.values) && field.values.every(value => value === null || isNumber(value))) &&
    cells(values) <= PIN_CELLS;
}

export function readChartBook(doc: Flowsheet): ChartBook | null {
  const book = doc.drawing?.charts;
  if (book === undefined) return emptyBook;
  if (!book || book.version !== 1 || !Array.isArray(book.definitions) || book.definitions.length > CHART_LIMIT ||
      !book.definitions.every(validDefinition) || !book.pinned || typeof book.pinned !== "object" || Array.isArray(book.pinned)) return null;
  const ids = new Set(book.definitions.map(chart => chart.id));
  const pins = Object.entries(book.pinned);
  if (ids.size !== book.definitions.length || pins.length > PIN_LIMIT ||
      !pins.every(([id, values]) => ids.has(id) && validValues(values)) || bytes(book.pinned) > PIN_BYTES) return null;
  return book;
}

export function pinChart(book: ChartBook, id: string, values: ChartValues) {
  if (cells(values) > PIN_CELLS || !Object.hasOwn(book.pinned, id) && Object.keys(book.pinned).length >= PIN_LIMIT) return null;
  const frozen: ChartValues = { ...values, fields: values.fields.map(field => ({
    ...field, values: field.values.map(value => isNumber(value) ? value : null),
  })) };
  const pinned = { ...book.pinned, [id]: frozen };
  return bytes(pinned) <= PIN_BYTES ? { ...book, pinned } : null;
}

export function putChart(book: ChartBook, chart: ChartDefinition, id: string, name: string) {
  const prior = book.definitions.find(definition => definition.id === id);
  if (!prior && book.definitions.length >= CHART_LIMIT) return null;
  const saved = { ...chart, id, name, report: prior?.report };
  return { ...book, definitions: prior ? book.definitions.map(definition => definition === prior ? saved : definition)
    : [...book.definitions, saved] };
}
