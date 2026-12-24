import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { specUnit } from "../catalog";
import { ComponentEditor } from "./ComponentEditor";
import { RowsEditor } from "./RowsEditor";
import { unitModel } from ".";

const SELECT = "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";

/** Options and further specifications of a unit described in this folder. An empty field takes the engine's usual value. */
export function ModelSettings({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const model = unitModel(unit.type);
  if (!model?.settings.length) return null;
  const setOption = (name: string, value: string) => dispatch({ type: "set_options", id: unit.id, options: { [name]: value || undefined } });
  const option = (name: string, first: string) => String(unit.options?.[name] ?? first);
  const firstOf = (name: string) => model.settings.flatMap((s) => ("option" in s && s.option === name ? s.values[0] : []))[0] ?? "";
  // A specification of one stream (`pressure_drop_hot_1`) shows only when that stream is connected.
  const connected = (spec: string) => {
    const port = [...model.inlets, ...model.outlets].find((p) => p !== "in" && p !== "out" && spec.endsWith(`_${p}`));
    return !port || doc.streams.some((s) => [s.to, s.from].some((end) => end.unit === unit.id && end.port === port));
  };
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("unit_models.settings")}</legend>
      {model.settings.filter((s) => (!("when" in s) || !s.when || option(s.when[0], firstOf(s.when[0])) === s.when[1]) && (!("spec" in s) || connected(s.spec))).map((s) => {
        if ("spec" in s) {
          return <QuantityField key={`${unit.id}-${s.spec}`} label={t(`flowsheet.specs.${s.spec}`)} name={s.spec} value={unit.specs?.[s.spec]?.value}
            onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name: s.spec, quantity: value === null ? null : { value, unit: specUnit(s.spec) } })} />;
        }
        if ("table" in s) return <RowsEditor key={s.table} title={t(`unit_models.${s.table}`)} setting={s} rows={(unit.options?.[s.table] as Record<string, number>[] | undefined) ?? []}
          onChange={(rows) => dispatch({ type: "set_options", id: unit.id, options: { [s.table]: rows.length ? rows : undefined } })} />;
        if ("perComponent" in s) return <ComponentEditor key={s.perComponent} setting={s} components={doc.components} options={unit.options ?? {}}
          onChange={(options) => dispatch({ type: "set_options", id: unit.id, options })} />;
        const name = "option" in s ? s.option : s.component;
        return (
          <label key={name} className="flex items-center justify-between gap-2 text-sm text-muted">
            {t(`unit_models.${name}`)}
            <select value={option(name, "option" in s ? s.values[0] : "")} onChange={(e) => setOption(name, e.target.value)} className={SELECT}>
              {"option" in s ? s.values.map((v) => <option key={v} value={v}>{t(`unit_models.${name}_${v}`)}</option>)
                : [<option key="" value="">{t("unit_models.choose")}</option>, ...doc.components.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)]}
            </select>
          </label>
        );
      })}
      <p className="text-xs text-subtle">{t(`unit_models.help.${unit.type}`, { defaultValue: t("unit_models.empty_help") })}</p>
    </fieldset>
  );
}
