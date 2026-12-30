import type { TFunction } from "i18next";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import type { RunIdentity } from "@/state/runIdentity";
import { conversion, kindOf, KIND_NAMES, UNIT_SETS, type Kind, type UnitSet } from "@/units/units";
import { propertyRows } from "./streamProperties";
import { resultName } from "./UnitResults";

export interface TableView {
  source: "streams" | "units";
  ids: string[];
  fields: string[];
  basis: "molar" | "mass";
  phase: "overall" | "liquid" | "vapour";
  set: UnitSet;
  digits: number;
  filter: string;
  transpose: boolean;
  sort: string;
  descending: boolean;
}

const activeViews = new Map<string, TableView>();

export function rememberTable(document: string, view: TableView) {
  activeViews.delete(document);
  activeViews.set(document, view);
  if (activeViews.size > 12) activeViews.delete(activeViews.keys().next().value!);
}

export function tableView(doc: Flowsheet, document: string) {
  try {
    return activeViews.get(document) ?? readView(localStorage.getItem(tableViewKey(doc)));
  } catch { return null; }
}

export const tableViewKey = (doc: Flowsheet) => "opd.table.v1." + JSON.stringify([doc.name, doc.components.map(c => c.id)]);

/** Formatting-only edits do not change which records and quantities a chart follows. */
export const tableSourceKey = ({ source, ids, fields, basis, phase, filter, sort, descending }: TableView) =>
  JSON.stringify([source, ids, fields, basis, phase, filter.trim(), sort, descending]);

export type TableField = {
  key: string; label: string; unit: string; kind: Kind;
  /** Original units for adapter fields without a registered conversion. */
  nativeUnit?: (id: string) => string | undefined;
  value: (id: string) => number | undefined;
};

export function fieldsFor(doc: Flowsheet, results: RunResults, view: TableView, t: TFunction) {
  const fields: TableField[] = [];
  const add = (key: string, label: string, quantity: string, read: TableField["value"], nativeUnit?: TableField["nativeUnit"]) => {
    const kind = KIND_NAMES.includes(quantity as Kind) ? quantity as Kind : kindOf(quantity);
    const { unit, toDisplay } = conversion(kind, view.set);
    fields.push({ key, label, unit, kind, nativeUnit: kind === "fraction" ? nativeUnit : undefined, value: id => {
      const n = read(id);
      return n === undefined || !Number.isFinite(n) ? undefined : toDisplay(n);
    } });
  };
  if (view.source === "units") {
    for (const key of new Set(Object.values(results.units).flatMap(Object.keys))) {
      add(key, resultName(t, key), key, id => results.units[id]?.[key]?.value, id => results.units[id]?.[key]?.unit);
    }
    return fields;
  }
  const streams = results.streams;
  for (const name of ["temperature", "pressure", "vapor_fraction"] as const) {
    add(name, t("flowsheet.specs." + name), name, id => streams[id]?.[name]?.value);
  }
  const mass = view.basis === "mass";
  const flow = mass ? "mass_flow" : "molar_flow";
  add("flow", t(mass ? "properties.mass_flow" : "flowsheet.specs.molar_flow"), flow, id => streams[id]?.[flow]?.value);
  for (const component of doc.components) {
    add("fraction/" + component.id, (mass ? "w " : "x ") + component.name, "fraction",
      id => streams[id]?.[mass ? "mass_fractions" : "mole_fractions"]?.[component.id]);
  }
  for (const row of propertyRows(streams, doc.components)) {
    if (row.key === "mass_flow" || row.key === "mass_fraction") continue;
    add(row.key + (row.component ? "/" + row.component.id : ""), t("properties." + row.key, { name: row.component?.name }),
      row.quantity ?? "fraction", row.value);
  }
  return fields;
}

export function initialView(source: TableView["source"], results: RunResults, set: UnitSet): TableView {
  return { source, set, ids: Object.keys(results[source]), fields: source === "streams"
    ? ["temperature", "pressure", "flow"] : [...new Set(Object.values(results.units).flatMap(Object.keys))].slice(0, 4),
    basis: "molar", phase: "overall", digits: 4, filter: "", transpose: false, sort: "", descending: false };
}

export function readView(raw: string | null): TableView | null {
  try {
    const v = JSON.parse(raw ?? "null");
    const list = (a: unknown) => Array.isArray(a) && a.every(x => typeof x === "string") && new Set(a).size === a.length;
    return v && ["units", "streams"].includes(v.source) && UNIT_SETS.includes(v.set)
      && ["overall", "liquid", "vapour"].includes(v.phase) && ["molar", "mass"].includes(v.basis)
      && list(v.fields) && list(v.ids) && Number.isInteger(v.digits) && v.digits >= 0 && v.digits <= 10
      && typeof v.filter === "string" && typeof v.sort === "string" && typeof v.transpose === "boolean"
      && typeof v.descending === "boolean" ? v : null;
  } catch { return null; }
}

/** Typed values remain unrounded for plots and workbooks. A selection cannot
 * silently combine a scoped result and objects from its parent run. */
export function tableSelection(doc: Flowsheet, source: RunResults | null, identity: RunIdentity, view: TableView,
  available: TableField[]) {
  const fields = view.fields.map(key => available.find(f => f.key === key)).filter((f): f is TableField => !!f);
  const labels = new Map(doc[view.source].map(o => [o.id, o.label ?? ""]));
  const ids = view.ids.filter(id => (id + " " + (labels.get(id) ?? "")).toLowerCase().includes(view.filter.trim().toLowerCase()));
  const scope = identity.scope;
  const selected = scope === "full" ? [] : scope[view.source];
  const runs = new Set(ids.map(id => scope === "full" || selected.includes(id) ? identity.id
    : scope.sources?.[view.source][id] ?? scope.runId ?? identity.id));
  const records = ids.map(id => {
    const current = source && labels.has(id) && Object.hasOwn(source[view.source], id);
    const vf = source?.streams[id]?.vapor_fraction?.value;
    const reason = !current ? "stale" : view.source === "streams" && view.phase !== "overall"
      && vf !== (view.phase === "liquid" ? 0 : 1) ? "phaseMissing" : null;
    const values = fields.map(f => reason ? undefined : f.value(id));
    return { id, values, reason };
  });
  const index = fields.findIndex(f => f.key === view.sort);
  if (view.sort === "@id" || index >= 0) records.sort((a, b) => {
    const direction = view.descending ? -1 : 1;
    if (view.sort === "@id") return direction * a.id.localeCompare(b.id, "en", { numeric: true });
    const x = a.values[index], y = b.values[index];
    if (x === undefined || y === undefined) return Number(x === undefined) - Number(y === undefined);
    return direction * (x - y);
  });
  const sourceReason = !records.length || !fields.length ? "empty" : fields.length !== view.fields.length ? "missing"
    : records.find(r => r.reason)?.reason ?? (runs.size > 1 ? "mixed" : null);
  const reason = sourceReason ?? (records.some(r => r.values.some(n => n === undefined || !Number.isFinite(n))) ? "missing" : null);
  return { records, fields, sourceReason, reason, view, identity, runId: runs.values().next().value ?? identity.id };
}

export type ResultSelection = ReturnType<typeof tableSelection>;

/** Export and screen share object order, units, headings and transpose. */
export function tableMatrix(table: ResultSelection, corner: string) {
  const rows = [[corner, ...table.fields.map(f => f.label + " [" + f.unit + "]")], ...table.records.map(r =>
    [r.id, ...r.values.map(v => v ?? null)])];
  return table.view.transpose ? rows[0].map((_, i) => rows.map(row => row[i])) : rows;
}

export function cellsFor(table: ResultSelection, lang: string, corner: string) {
  const { digits } = table.view;
  const fmt = new Intl.NumberFormat(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false });
  return tableMatrix(table, corner).map(row => row.map(value => typeof value === "string" ? value :
    value === null ? "—" : fmt.format(Math.abs(value) < 0.5 * 10 ** -digits ? 0 : value)));
}

export function tableTsv(table: ResultSelection, lang: string, corner: string): string | null {
  if (table.reason) return null;
  const heading = (text: string) => (/^\s*[=+@-]/.test(text) ? "'" : "") + text.replace(/[\r\n\t]/g, " ");
  return cellsFor(table, lang, corner).map((row, i) => row.map((cell, j) => i && j ? cell : heading(cell)).join("\t")).join("\n");
}
