import type { TFunction } from "i18next";
import { isNumber, lineSegments, type Line } from "@/analysis/charts";
import type { Column } from "@/engine/bootstrap";
import type { Flowsheet, StudyVariable } from "@/opd/types";
import type { Profile, StudyResults } from "@/state/RunProvider";
import { conversion, kindOf, type Kind, type UnitSet } from "@/units/units";
import type { AxisFormat, ChartDefinition, ChartField } from "./chartSource";
import type { ResultSelection } from "./tableSelection";
import { resultName } from "./UnitResults";

const nativeKinds: Partial<Record<string, Kind>> = {
  K: "temperature", Pa: "pressure", "mol/s": "molar_flow", W: "power",
  m: "length", m3: "volume", kg: "mass", s: "time", "kg/s": "mass_flow",
  "m3/s": "volumetric_flow", "J/mol": "molar_energy", "1": "fraction",
};

export function nativeField(key: string, label: string,
  data: Pick<ChartField, "unit" | "values"> & { quantity?: Kind }, set: UnitSet, stage = false): ChartField {
  const hinted = data.quantity;
  const kind = hinted && conversion(hinted, "SI").unit === data.unit ? hinted
    : Object.hasOwn(nativeKinds, data.unit) ? nativeKinds[data.unit] : undefined;
  const display = kind && !stage ? conversion(kind, set) : undefined;
  return {
    key, label, kind: stage ? "stage" : kind ?? "unknown",
    unit: stage ? "" : data.unit === "1" ? "1" : display?.unit ?? data.unit,
    values: data.values.map(value => {
      const converted = isNumber(value) ? display?.toDisplay(value) ?? value : undefined;
      return isNumber(converted) ? converted : null;
    }),
  };
}

export function profileFields(profile: Profile, doc: Flowsheet, t: TFunction, set: UnitSet) {
  const { axis, series } = profile;
  const stage = axis.name === "stage";
  const axisName = stage ? t("profiles.stage")
    : t("flowsheet.specs." + axis.name, { defaultValue: resultName(t, axis.name) });
  return [nativeField("@axis", axisName, axis, set, stage), ...Object.entries(series).map(([key, data]) => {
    const match = /^([xy])_(.+)$/.exec(key);
    const component = match && doc.components.find(c => c.id === match[2]);
    const label = match ? match[1] + " " + (component?.name ?? match[2])
      : key === "liquid_flow" || key === "vapor_flow" ? t("analysis.rate_column." + key)
      : key === "second_liquid" ? t("unit_models.second_liquid")
      : key === "vapor_temperature" || key === "interface_temperature" ? t("unit_models.temperature_" + key.split("_")[0])
      : resultName(t, key);
    // Profile rows are indexed by the engine axis. A short series leaves trailing gaps.
    return nativeField(key, label, { unit: data.unit, values: axis.values.map((_, i) => data.values[i]) }, set);
  })];
}

export function tableFields(table: ResultSelection, set: UnitSet): ChartField[] {
  return table.fields.flatMap(({ key, label, kind, unit, nativeUnit }, index) => {
    const nativeUnits = nativeUnit ? [...new Set(table.records.flatMap(record => nativeUnit(record.id) ?? []))] : [];
    // With no common source unit the field cannot describe a numeric axis.
    if (nativeUnits && nativeUnits.length > 1) return [];
    if (nativeUnits?.[0] && nativeUnits[0] !== "1") return [nativeField(key, label, {
      unit: nativeUnits[0], values: table.records.map(record => record.values[index]),
    }, set)];
    const source = conversion(kind, table.view.set);
    const target = conversion(kind, set);
    return [{
      key, label, kind, unit: target.unit === "–" ? "1" : target.unit,
      values: table.records.map(record => {
        const value = record.values[index];
        if (!isNumber(value) || table.view.set === set || unit === target.unit) return value;
        return target.toDisplay(source.fromDisplay(value));
      }),
    }];
  });
}

export const fieldLabel = ({ label, unit }: ChartField) => unit ? `${label} [${unit === "1" ? "–" : unit}]` : label;

export const compatible = (a: ChartField, b: ChartField) =>
  a === b || (a.kind !== "unknown" && a.kind === b.kind && a.unit === b.unit);

export function chartLines(x: ChartField, ys: ChartField[], definition?: ChartDefinition): Line[] {
  return ys.map((y, index) => {
    const segments = lineSegments(x.values, y.values);
    return {
      id: y.key, name: y.label, color: `var(--opd-series-${(index % 8) + 1})`,
      points: segments.flat(), segments, dots: definition?.format?.points,
      right: definition?.y2?.includes(y.key),
    };
  });
}

export const badLogCount = (axis: AxisFormat | undefined, fields: ChartField[]) => axis?.log
  ? [...new Set(fields)].reduce((count, field) => count + field.values.filter(v => isNumber(v) && v <= 0).length, 0) : 0;

export const validLimits = (axis?: AxisFormat) => !axis ||
  [axis.min, axis.max].every(v => v === undefined || isNumber(v) && (!axis.log || v > 0))
  && (axis.min === undefined || axis.max === undefined || axis.min < axis.max);

export function studyShortLabel(t: TFunction, v: StudyVariable) {
  return v.kind === "stream" && v.field.startsWith("recovery.") ? `${t("studyGoals.recovery")} · ${v.field.slice(9)}`
    : v.kind === "stream" && v.field === "waste_mass" ? t("studyGoals.waste_mass")
    : v.kind === "plant" && ["product_mass", "power", "npv"].includes(v.field) ? t(`studyGoals.${v.field}`)
    : v.kind === "formula" ? v.id : v.kind === "plant" ? t(`analysis.study.plant.${v.id}.${v.field}`)
    : t(`flowsheet.specs.${v.field}`, { defaultValue: t(`properties.${v.field}`, { defaultValue: v.field }) });
}

export function studyLabel(t: TFunction, v: StudyVariable) {
  const label = studyShortLabel(t, v);
  return v.kind === "unit" || v.kind === "stream" ? `${v.id} · ${label}` : label;
}

/** The sweep as columns for its existing data table, CSV, and chart. Failed rows keep their input. */
export function sweepColumns(sweep: StudyResults["sensitivity"], label: (v: StudyVariable) => string): Record<string, Column> | undefined {
  if (!sweep?.rows.length) return undefined;
  const solved = sweep.rows.find(row => "outputs" in row);
  return Object.fromEntries([["input", { label: label(sweep.input), unit: sweep.rows[0].input.unit,
    values: sweep.rows.map(row => row.input.value) }],
  ...sweep.outputs.map((v, index) => [`output_${index}`, { label: label(v), unit: solved?.outputs[index]?.unit ?? "1",
    values: sweep.rows.map(row => "outputs" in row ? row.outputs[index]?.value ?? null : null) }])]);
}

const variableKey = ({ kind, id, field }: StudyVariable) => JSON.stringify([kind, id, field]);

export function sensitivityFields(sweep: NonNullable<StudyResults["sensitivity"]>, t: TFunction, set: UnitSet) {
  const data = sweepColumns(sweep, variable => studyLabel(t, variable));
  if (!data || !sweep.rows.some(row => "outputs" in row)) return [];
  const field = (key: string, column: Column, v: StudyVariable) =>
    nativeField(key + variableKey(v), column.label ?? v.field, { ...column, quantity: kindOf(v.field) }, set);
  return [field("input/", data.input, sweep.input),
    ...sweep.outputs.map((output, index) => field("output/", data[`output_${index}`], output))];
}
