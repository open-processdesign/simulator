/**
 * Columns of the equipment, line and instrument lists (T281–T283), shared by the Results
 * sections, their CSV files and the design report (T285), so that all three say the same.
 */
import type { TFunction } from "i18next";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { pidOf, reading, type Instrument, type PidValve } from "@/pid/model";
import type { Units } from "@/report/model";
import type { RunResults } from "@/state/RunProvider";
import { equipmentList, lineList, type EquipmentRow, type LineRow, type Margins } from "./documents";
import { resultName } from "./UnitResults";

export interface Column {
  key: string;
  label: string;
  numeric: boolean;
}

export interface List {
  columns: Column[];
  /** Cells as shown on screen. */
  rows: string[][];
  /** Cells for the CSV file: numbers with full precision, null where there is no value. */
  values: (string | number | null)[][];
}

interface Field<T> { key: keyof T & string; name?: string; kind?: string; text?: (row: T) => string }

function list<T extends object>(rows: T[], fields: Field<T>[], t: TFunction, units: Units, lang: string | undefined): List {
  const unit = (kind?: string) => (kind && units.unit(kind) !== "–" ? ` [${units.unit(kind)}]` : "");
  const raw = (row: T, f: Field<T>) => row[f.key] as string | number | undefined;
  const text = (row: T, f: Field<T>) => {
    if (f.text) return f.text(row);
    const v = raw(row, f);
    return v === undefined ? "–" : f.kind ? formatNumber(units.toDisplay(f.kind, v as number), lang, units.digits(f.kind)) : String(v);
  };
  return {
    columns: fields.map((f) => ({ key: f.key, label: t(`engineering_lists.${f.name ?? f.key}`) + unit(f.kind), numeric: !!f.kind && !f.text })),
    rows: rows.map((r) => fields.map((f) => text(r, f))),
    values: rows.map((r) => fields.map((f) => (!f.kind || f.text ? text(r, f) : raw(r, f) === undefined ? null : units.toDisplay(f.kind, raw(r, f) as number)))),
  };
}

const DESIGN = [{ key: "design_temperature", kind: "temperature" }, { key: "design_pressure", kind: "pressure_difference" }] as const;

export function equipmentTable(doc: Flowsheet, results: RunResults, margins: Margins, t: TFunction, units: Units, lang: string | undefined): List {
  const power = (v: number) => formatNumber(units.toDisplay("power", v), lang, units.digits("power"));
  return list<EquipmentRow>(equipmentList(doc, results, margins), [
    { key: "tag" }, { key: "type", text: (r) => t(`units.${r.type}`, { defaultValue: r.type }) }, { key: "service" },
    { key: "temperature_min", kind: "temperature" }, { key: "temperature_max", kind: "temperature" }, { key: "pressure_max", kind: "pressure" },
    ...DESIGN,
    // A column has two duties, so each is named.
    { key: "duties", name: "duty", kind: "power", text: ({ duties }) => duties.map((d) => (duties.length > 1 ? `${resultName(t, d.name)}: ` : "") + power(d.value)).join("; ") || "–" },
    { key: "power", kind: "power" },
  ], t, units, lang);
}

export function lineTable(doc: Flowsheet, results: RunResults, margins: Margins, t: TFunction, units: Units, lang: string | undefined): List {
  return list<LineRow>(lineList(doc, results, margins), [
    { key: "line" }, { key: "from" }, { key: "to" }, { key: "phase", text: (r) => t(`engineering_lists.phases.${r.phase}`) },
    ...(["temperature", "pressure", "mass_flow", "volumetric_flow", "density"] as const).map((key) => ({ key, kind: key })),
    ...DESIGN,
  ], t, units, lang);
}

export interface InstrumentRow { tag: string; on: string; instrument?: Instrument; valve?: PidValve; linked: string[] }

/** Instruments and valves of the P&ID by loop number; `linked` names the valve moved or the controllers that move it. */
export function instrumentRows(doc: Flowsheet): InstrumentRow[] {
  const { instruments, valves } = pidOf(doc);
  const loop = (tag: string) => Number(tag.slice(tag.lastIndexOf("-") + 1));
  return [
    ...instruments.map((i) => ({ tag: i.id, on: i.measures.id, instrument: i, linked: i.valve ? [i.valve] : [] })),
    ...valves.map((v) => ({ tag: v.id, on: v.stream, valve: v, linked: instruments.filter((i) => i.valve === v.id).map((i) => i.id) })),
  ].sort((a, b) => loop(a.tag) - loop(b.tag) || a.tag.localeCompare(b.tag, "en"));
}

/** Instrument list with the solved value of instruments on streams. */
export function instrumentTable(doc: Flowsheet, results: RunResults | null, t: TFunction, units: Units, lang: string | undefined): List {
  const service = ({ instrument: i, valve: v }: InstrumentRow) => i ? `${t(`pid.variables.${i.variable}`)} · ${t(`pid.functions.${i.function}`)}` : t(`pid.valves.${v!.type}`);
  const value = ({ instrument: i }: InstrumentRow) => {
    const read = i && reading(i, results?.streams);
    return read ? `${formatNumber(units.toDisplay(read.name, read.value), lang, units.digits(read.name))} ${units.unit(read.name)}` : "–";
  };
  const fields: [string, (r: InstrumentRow) => string][] = [
    ["tag", (r) => r.tag],
    ["service", service],
    ["on", (r) => r.on],
    ["place", ({ instrument: i }) => (i ? t(`pid.places.${i.place}`) + (i.shared ? ` · ${t("instrument_list.shared")}` : "") : "–")],
    ["linked", (r) => r.linked.join(", ") || "–"],
    ["fail", ({ valve: v }) => (v?.fail ? t(`pid.fails.${v.fail}`) : "–")],
    ["value", value],
  ];
  const rows = instrumentRows(doc).map((r) => fields.map(([, text]) => text(r)));
  return { columns: fields.map(([key]) => ({ key, label: t(`instrument_list.${key}`), numeric: key === "value" })), rows, values: rows };
}
