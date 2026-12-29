/**
 * The parts a report is made of. The short report (T132) holds the run; the design report
 * (T285) adds the P&ID, the engineering lists, the materials schedule and the calculation
 * steps. Both renderers, print and Word, draw the same parts.
 */
import type { TFunction } from "i18next";
import type { Flowsheet } from "@/opd/types";
import type { Margins } from "@/results/documents";
import { equipmentTable, instrumentTable, lineTable, type List } from "@/results/lists";
import { TRACE_STEPS } from "@/results/traceCatalog";
import { traceName } from "@/results/traceName";
import { traceLabel, traceTable, traceValue } from "@/results/traceValue";
import { formatNumber } from "@/lib/format";
import type { RunResults } from "@/state/RunProvider";
import type { ReportModel, Table, Units } from "./model";

export interface Figure { svg: string; width: number; height: number; png?: Uint8Array | null }

export type Block =
  | { kind: "table"; table: Table }
  | { kind: "figure"; figure: Figure }
  | { kind: "heading"; text: string; note?: string }
  | { kind: "step"; text: string }
  | { kind: "text" | "note" | "equation"; text: string }
  | { kind: "list"; items: string[] };

export interface Part {
  key: PartKey;
  title: string;
  /** Printed on a landscape page. */
  wide?: boolean;
  blocks: Block[];
}

/** Parts of the design report in their order; the last one, the messages, always stays. */
export const PARTS = ["components", "flowsheet", "pid", "streams", "units", "balance", "evidence", "equipment", "lines", "instruments",
  "materials", "advice", "calculations", "issues"] as const;
export type PartKey = (typeof PARTS)[number];

/** Which parts this flowsheet and its results can fill. */
export function availableParts(doc: Flowsheet, results: RunResults): PartKey[] {
  const has: Partial<Record<PartKey, boolean>> = {
    pid: hasPid(doc), instruments: hasPid(doc),
    balance: !!results.balance,
    equipment: doc.units.some((u) => u.type !== "feed" && u.type !== "product"),
    materials: !!doc.safety?.materials?.length,
    advice: !doc.assignment,
    calculations: Object.keys(results.traces ?? {}).length > 0,
  };
  return PARTS.filter((key) => has[key] ?? true);
}

export const hasPid = (doc: Flowsheet) => !!doc.pid && doc.pid.instruments.length + doc.pid.valves.length > 0;

/** Cut a table with many columns into several that fit the page; the first `fixed` columns repeat. */
export function splitTable(table: Table, fixed: number, most: number): Table[] {
  const free = table.head.length - fixed;
  if (free <= most) return [table];
  const pick = <T,>(row: T[], from: number) => [...row.slice(0, fixed), ...row.slice(fixed + from, fixed + from + most)];
  return Array.from({ length: Math.ceil(free / most) }, (_, k) => ({
    head: pick(table.head, k * most), rows: table.rows.map((r) => pick(r, k * most)),
    numeric: table.numeric && pick(table.numeric, k * most),
  }));
}

const tables = (list: Table[]): Block[] => list.map((table) => ({ kind: "table", table }));

/** The parts every report has: the process, the drawing and the results of the run. */
export function standardParts(m: ReportModel, figure: Figure): Part[] {
  const streams = m.streams.head.length - 2;
  return [
    { key: "components", title: m.labels.components, blocks: tables([{ ...m.components, numeric: m.components.head.map(() => false) }]) },
    { key: "flowsheet", title: m.labels.flowsheet, blocks: [{ kind: "figure", figure }] },
    { key: "streams", title: m.labels.streams, wide: streams > 5, blocks: tables(splitTable(m.streams, 2, streams > 5 ? 8 : 5)) },
    { key: "units", title: m.labels.units, blocks: m.units.flatMap((u): Block[] => [{ kind: "heading", text: u.id, note: u.type }, { kind: "table", table: u.table }]) },
    ...(m.balance ? [{ key: "balance" as const, title: m.labels.balance, blocks: [...(m.balanceBasis ? [{ kind: "note" as const, text: m.balanceBasis }] : []), ...tables([m.balance])] }] : []),
    { key: "issues", title: m.labels.issues, blocks: [m.issues.length ? { kind: "list", items: m.issues } : { kind: "text", text: m.labels.no_issues }] },
  ];
}

const listTable = (list: List): Table => ({ head: list.columns.map((c) => c.label), rows: list.rows, numeric: list.columns.map((c) => c.numeric) });

/** The parts only the design report has. */
export function designParts(doc: Flowsheet, results: RunResults, margins: Margins, pid: Figure | null, t: TFunction, units: Units, lang: string | undefined): Part[] {
  const args = [t, units, lang] as const;
  const q = (kind: string, v: number | undefined) => (v === undefined ? "–" : formatNumber(units.toDisplay(kind, v), lang, units.digits(kind)));
  const basis: Block = { kind: "note", text: [
    ...([["pressure", "fraction"], ["minimum_pressure", "pressure_difference"], ["temperature", "temperature_difference"]] as const)
      .map(([key, kind]) => `${t(`engineering_lists.margin_${key}`)}: ${q(kind, margins[key])}${units.unit(kind) === "–" ? "" : ` ${units.unit(kind)}`}.`),
    t("engineering_lists.margin_help")].join(" ") };
  const parts: Part[] = [];
  if (pid) parts.push({ key: "pid", title: t("report.pid"), blocks: [{ kind: "figure", figure: pid }, { kind: "note", text: t("pid.note") }] });
  parts.push({ key: "equipment", title: t("results.sections.equipment.title"), wide: true, blocks: [{ kind: "table", table: listTable(equipmentTable(doc, results, margins, ...args)) }, basis] });
  parts.push({ key: "lines", title: t("results.sections.lines.title"), wide: true, blocks: [{ kind: "table", table: listTable(lineTable(doc, results, margins, ...args)) }, basis] });
  parts.push({ key: "instruments", title: t("results.sections.instruments.title"), wide: true, blocks: [{ kind: "table", table: listTable(instrumentTable(doc, results, ...args)) }] });
  parts.push({ key: "materials", title: t("analysis.material_schedule.title"), wide: true, blocks: [
    { kind: "table", table: materialTable(doc, t, units, q) }, { kind: "note", text: t("analysis.material_schedule.help") }] });
  parts.push({ key: "calculations", title: t("results.sections.steps.title"), blocks: calculations(doc, results, ...args) });
  return parts;
}

function materialTable(doc: Flowsheet, t: TFunction, units: Units, q: (kind: string, v: number | undefined) => string): Table {
  const name = (key: string) => t(`analysis.material_schedule.${key}`);
  const columns: [string, boolean][] = [
    [name("of"), false], [name("part"), false], [name("material"), false], [name("lining_or_coating"), false],
    [`${name("design_temperature")} [${units.unit("temperature")}]`, true], [`${name("design_pressure")} [${units.unit("pressure")}]`, true],
    [name("corrosion_allowance"), true], [name("reference"), false], [name("status"), false],
  ];
  const join = (values: (string | null | undefined)[]) => values.filter(Boolean).join(", ") || "–";
  return {
    head: columns.map(([label]) => label), numeric: columns.map(([, numeric]) => numeric),
    rows: (doc.safety?.materials ?? []).map((r) => [r.node.id, name(`parts.${r.part}`), [r.material, r.grade].filter(Boolean).join(" ") || "–", r.lining_or_coating || "–",
      q("temperature", r.design_temperature), q("pressure", r.design_pressure), r.corrosion_allowance === undefined ? "–" : q("dimensionless", r.corrosion_allowance * 1000),
      join([r.reference.document, r.reference.edition, r.reference.clause, r.reference.page]), join([name(`statuses.${r.status}`), r.name, r.date])]),
  };
}

/** The calculation steps of each unit: equation, numbers and tables, with the sources once at the end. */
function calculations(doc: Flowsheet, results: RunResults, t: TFunction, units: Units, lang: string | undefined): Block[] {
  const traces = Object.entries(results.traces ?? {});
  const sources = [...new Set(traces.flatMap(([, trace]) => trace.references ?? []))];
  return [
    ...traces.flatMap(([id, trace]): Block[] => [
      { kind: "heading", text: traceName(t, id), note: t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" }) },
      ...trace.steps.flatMap((step, n): Block[] => {
        const values = Object.entries(step.values ?? {}).map(([name, v]) => {
          const shown = traceValue(name, v.unit, v.value, units, lang);
          return `${traceLabel(t, name)} = ${shown.text}${shown.unit && shown.unit !== "–" ? ` ${shown.unit}` : ""}`;
        });
        const table = traceTable(step, t, units, lang);
        const equation = TRACE_STEPS[step.key]?.equation;
        return [
          { kind: "step", text: `${n + 1}. ${t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}` },
          ...(equation ? [{ kind: "equation" as const, text: equation }] : []),
          ...(values.length ? [{ kind: "text" as const, text: values.join("; ") }] : []),
          ...(table ? tables(splitTable({ ...table, numeric: table.head.map((_, k) => k > 0) }, 1, 6)) : []),
        ];
      }),
    ]),
    ...(sources.length ? [{ kind: "heading" as const, text: t("trace.references") }, { kind: "list" as const, items: sources.map((r) => t(`trace.refs.${r}`, { defaultValue: r })) }] : []),
  ];
}

export const inOrder = (parts: Part[], wanted: readonly PartKey[]) =>
  PARTS.filter((key) => wanted.includes(key)).flatMap((key) => parts.filter((p) => p.key === key));
