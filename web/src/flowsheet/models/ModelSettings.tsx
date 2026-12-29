import { InputBlock, InputRow, tableInput } from "@/components/InputTable";
import { ComponentPicker } from "../ComponentPicker";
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
export function ModelSettings({ unit, row = false }: { unit: Unit; row?: boolean }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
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
  const locked = readOnly || !!doc.assignment;
  const fields = model.settings.filter((s) => (!("when" in s) || !s.when || option(s.when[0], firstOf(s.when[0])) === s.when[1]) && (!("spec" in s) || connected(s.spec))).map((s) => {
        if ("spec" in s) {
          return <QuantityField key={`${unit.id}-${s.spec}`} label={t(`flowsheet.specs.${s.spec}`)} name={s.spec} value={unit.specs?.[s.spec]?.value} row={row} disabled={locked}
            onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name: s.spec, quantity: value === null ? null : { value, unit: specUnit(s.spec) } })} />;
        }
        if ("table" in s || "perComponent" in s) {
          const key = "table" in s ? s.table : s.perComponent;
          const editor = "table" in s
            ? <RowsEditor title={t(`unit_models.${s.table}`)} setting={s} rows={(unit.options?.[s.table] as Record<string, number>[] | undefined) ?? []}
                onChange={(rows) => dispatch({ type: "set_options", id: unit.id, options: { [s.table]: rows.length ? rows : undefined } })} />
            : (!row || doc.components.length) ? <ComponentEditor setting={s} components={doc.components} options={unit.options ?? {}}
                onChange={(options) => dispatch({ type: "set_options", id: unit.id, options })} /> : null;
          const content = <fieldset data-holds={"table" in s ? s.table : [s.perComponent, ...s.columns.map((c) => c.key)].join(" ")} disabled={locked} className="min-w-0">{editor}</fieldset>;
          return row && editor ? <InputBlock key={key}>{content}</InputBlock> : editor && <div key={key}>{content}</div>;
        }
        const name = "option" in s ? s.option : s.component;
        const label = t(`unit_models.${name}`);
        const control = <select data-field={name} aria-label={row ? label : undefined} value={option(name, "option" in s ? s.values[0] : "")}
          disabled={locked} onChange={(e) => setOption(name, e.target.value)} className={row ? tableInput : SELECT}>
          {"option" in s ? s.values.map((v) => <option key={v} value={v}>{t(`unit_models.${name}_${v}`)}</option>)
            : [<option key="" value="">{t("unit_models.choose")}</option>, ...doc.components.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)]}
        </select>;
        return row ? <InputRow key={name} label={label}>{control}</InputRow>
          : <label key={name} className="flex items-center justify-between gap-2 text-sm text-muted">{label}{control}</label>;
      });
  const picker = !locked && model.settings.some((s) => "component" in s || "perComponent" in s) && <ComponentPicker />;
  if (row) return <>{fields}{picker && <InputBlock>{picker}</InputBlock>}</>;
  return <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
    <legend className="px-1 text-sm font-semibold">{t("unit_models.settings")}</legend>
    {fields}{picker}
    <p className="text-xs text-subtle">{t(`unit_models.help.${unit.type}`, { defaultValue: t("unit_models.empty_help") })}</p>
  </fieldset>;
}
