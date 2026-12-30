import type { TFunction } from "i18next";
import { isNumber, lineSegments, type Line } from "@/analysis/charts";
import type { Flowsheet } from "@/opd/types";
import type { Profile } from "@/state/RunProvider";
import { conversion, type Kind, type UnitSet } from "@/units/units";
import type { ChartField } from "./chartSource";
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
    values: data.values.map(value => isNumber(value) ? display?.toDisplay(value) ?? value : undefined),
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

export function chartLines(x: ChartField, ys: ChartField[]): Line[] {
  return ys.map((y, index) => {
    const segments = lineSegments(x.values, y.values);
    return {
      id: y.key, name: y.label, color: `var(--opd-series-${(index % 8) + 1})`,
      points: segments.flat(), segments,
    };
  });
}
