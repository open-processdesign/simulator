import { useTranslation } from "react-i18next";
import { DOUBLE_PIPE } from "@/analysis/models/heat";
import { useLabel } from "@/analysis/models/label";
import type { ChoiceField, Field, ModelDef, NumberField } from "@/analysis/models/types";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";

type Geometry = { type: string } & Record<string, number | string>;

/** Exchanger types beside the shell-and-tube bundle: the calculator that has their fields, and what is not geometry in it. */
const TYPES: Record<string, { def: ModelDef; start: Record<string, number> }> = {
  double_pipe: { def: DOUBLE_PIPE, start: { hairpins: 4, branches: 1 } },
};
const NOT_GEOMETRY = ["max_pressure_drop"];
const fieldsOf = (def: ModelDef) => def.fields.filter((f: Field): f is NumberField | ChoiceField => "key" in f && !f.when && ("kind" in f || "options" in f) && !NOT_GEOMETRY.includes(f.key));

export const geometryType = (unit: Unit) => (unit.options?.geometry as Geometry | undefined)?.type;

/** Chooses a double-pipe (or later another) geometry that gives U, area and pressure drops to the exchanger (T418). */
export function GeometryTypes({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const type = geometryType(unit);
  const geometry = unit.options?.geometry as Geometry | undefined;
  if (geometry && !type) return null; // a shell-and-tube bundle is on
  const set = (next: Geometry | undefined) => dispatch({ type: "set_options", id: unit.id, options: { geometry: next } });
  const choose = (next: string) => {
    if (!next) return set(undefined);
    const { def, start } = TYPES[next];
    const values = Object.fromEntries(fieldsOf(def).flatMap((f) => (f.start === undefined ? [] : [[f.key, f.start]])));
    set({ type: next, ...values, ...start });
  };
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("exchanger_types.label")}</legend>
      <label className="flex items-center justify-between gap-2 text-sm text-muted">
        {t("exchanger_types.type")}
        <select value={type ?? ""} onChange={(e) => choose(e.target.value)}
          className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
          <option value="">{t("exchanger_types.none")}</option>
          {Object.keys(TYPES).map((name) => <option key={name} value={name}>{t(`exchanger_types.${name}`)}</option>)}
        </select>
      </label>
      {geometry && type && TYPES[type] && <Fields def={TYPES[type].def} geometry={geometry} set={set} />}
      {type && <p className="text-xs text-subtle">{t("exchanger_types.hint")}</p>}
    </fieldset>
  );
}

function Fields({ def, geometry, set }: { def: ModelDef; geometry: Geometry; set: (next: Geometry) => void }) {
  const label = useLabel(def.tool);
  return fieldsOf(def).map((f) => ("options" in f ? (
    <label key={f.key} className="flex items-center justify-between gap-2 text-sm text-muted">
      {label(f.key)}
      <select value={String(geometry[f.key] ?? f.start)} onChange={(e) => set({ ...geometry, [f.key]: e.target.value })}
        className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
        {f.options.map((o) => <option key={o} value={o}>{label(`${f.key}_${o}`)}</option>)}
      </select>
    </label>
  ) : (
    <QuantityField key={f.key} label={label(f.key)} name={f.kind} value={geometry[f.key] as number | undefined}
      onCommit={(v) => {
        const next = { ...geometry };
        if (v === null) delete next[f.key];
        else next[f.key] = f.whole ? Math.round(v) : v;
        set(next);
      }} />
  )));
}
