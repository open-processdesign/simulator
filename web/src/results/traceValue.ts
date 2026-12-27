import type { TFunction } from "i18next";
import { formatNumber } from "@/lib/format";
import type { Units } from "@/report/model";
import type { TraceStep } from "@/state/RunProvider";
import { COUNTS, fixedUnit, RESIDUALS, TRACE_STEPS, traceKind } from "./traceCatalog";

/** A traced number in the current unit set; counts carry no unit. */
export function traceValue(name: string, unit: string, value: number, units: Units, lang: string | undefined) {
  if (COUNTS.has(name)) return { text: formatNumber(value, lang, Number.isInteger(value) ? 0 : 2), unit: "" };
  const fixed = fixedUnit(name, unit);
  if (fixed) return { text: formatNumber(value * fixed.factor, lang, fixed.digits), unit: fixed.unit };
  const kind = traceKind(name, unit);
  const v = units.toDisplay(kind, value);
  const text = (kind === "fraction" || RESIDUALS.has(name)) && v !== 0 && (Math.abs(v) < 1e-3 || Math.abs(v) >= 1e6)
    ? v.toExponential(3).replace(".", lang === "tr" ? "," : ".")
    : formatNumber(v, lang, units.digits(kind));
  return { text, unit: units.unit(kind) };
}

/** Name of a traced value. Columns ν_1, ν_2, … hold the coefficients of each reaction. */
export const traceLabel = (t: TFunction, name: string) =>
  t(`trace.values.${name.replace(/^ν_\d+$/, "ν_i")}`, { defaultValue: name, i: name.slice(2) });

/** Name of a trace: a unit by its id, a recycle loop by the stream at which it is cut, and the optimiser (T1408). */
export function traceName(t: TFunction, id: string) {
  const [group, stream] = id.split("/");
  return group === "recycle" && stream ? t("trace.names.recycle", { id: stream }) : group === "stream" && stream ? t("trace.names.stream", { id: stream })
    : id === "study/optimiser" ? t("trace.names.optimiser") : id;
}

/** Name of a row: ports, utilities and equipment are named in the language of the user; "U-1/pump" is the pump of U-1. */
export function rowLabel(t: TFunction, rows: string, label: string) {
  if (rows === "stream") return t(`flowsheet.ports.${label}`, { defaultValue: label });
  if (rows === "utility") return t(`analysis.utilities.names.${label}`, { defaultValue: label });
  if (rows === "phase") return t(`trace.phases.${label}`, { defaultValue: label });
  if (rows !== "equipment") return label;
  const [unit, ...rest] = label.split("/");
  return `${unit} · ${t(`analysis.costs.names.${rest.join("/")}`, { defaultValue: rest.join("/") })}`;
}

/** The table of a step, ready to show: header cells and rows, the first cell naming the row. */
export function traceTable(step: TraceStep, t: TFunction, units: Units, lang: string | undefined) {
  if (!step.table) return undefined;
  const rows = TRACE_STEPS[step.key]?.rows ?? "component";
  const { columns } = step.table;
  const unit = (c: { name: string; unit: string }) => { const u = fixedUnit(c.name, c.unit)?.unit ?? units.unit(traceKind(c.name, c.unit)); return u !== "–" ? ` [${u}]` : ""; };
  return {
    head: [t(`trace.rows.${rows}`), ...columns.map((c) => traceLabel(t, c.name) + unit(c))],
    rows: step.table.rows.map((r) => [rowLabel(t, rows, r.label),
      ...r.values.map((v, k) => traceValue(columns[k].name, columns[k].unit, v, units, lang).text)]),
  };
}
