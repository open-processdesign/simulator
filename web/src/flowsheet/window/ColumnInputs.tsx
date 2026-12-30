import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { isOpen } from "@/assignment/assignment";
import { InputBlock, InputRow, tableInput } from "@/components/InputTable";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { specUnit } from "../catalog";
import { COLUMN_SURROUNDINGS } from "../portSpec";
import { ComponentPicker } from "../ComponentPicker";
import { calculatedValue } from "./calculated";

/** Rows for the inputs of a column: a specification, a choice, a heading. */
function useRows(unit: Unit) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const results = run.state === "done" && !stale ? run.results ?? null : null;
  const locked = readOnly || !!doc.assignment;
  const setOptions = (options: Record<string, unknown>) => dispatch({ type: "set_options", id: unit.id, options });
  const spec = (name: string, { kind = name, bare = false }: { kind?: string; bare?: boolean } = {}) => (
    <QuantityField key={name} label={t(`flowsheet.specs.${name}`)} name={kind} field={name} row={!bare} bare={bare}
      value={unit.specs?.[name]?.value} calculated={calculatedValue(unit, name, doc, results)} disabled={readOnly || !isOpen(doc, "unit", unit.id, name)}
      onCommit={(v) => dispatch({ type: "set_spec", id: unit.id, name, quantity: v === null ? null : { value: v, unit: specUnit(kind) || "1" } })} />
  );
  const select = (name: string, label: string, value: string, choices: [value: string, text: string][], onChange: (value: string) => void) => (
    <select data-field={name} aria-label={label} disabled={locked} value={value} onChange={(e) => onChange(e.target.value)} className={tableInput}>
      {choices.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
    </select>
  );
  const component = (name: string, label: string) => select(name, label, String(unit.options?.[name] ?? ""),
    [["", t("flowsheet.column_target.choose")], ...doc.components.map((c): [string, string] => [c.id, c.name])], (v) => setOptions({ [name]: v || undefined }));
  const heading = (text: string, note?: ReactNode) => <InputBlock><p className="font-semibold">{text}</p>{note && <p className="text-xs text-muted">{note}</p>}</InputBlock>;
  return { t, doc, dispatch, spec, select, component, heading, setOptions, locked };
}

/** Shortcut column (T1457): the two keys next to each other, each with its recovery; what the design finds stands below in grey. */
export function ShortcutInputs({ unit }: { unit: Unit }) {
  const { t, doc, spec, component, heading, locked } = useRows(unit);
  const keys = ["light_key", "heavy_key"] as const;
  const pair = (cells: ReactNode[]) => <div className="grid grid-cols-2 gap-2">{cells}</div>;
  return <>
    {heading(t("flowsheet.keys"), t("flowsheet.column_note"))}
    {doc.components.length > 0 && <InputRow label={t("equipment_window.component")}>
      {pair(keys.map((key) => <div key={key} className="min-w-0"><span aria-hidden className="block text-xs text-muted">{t(`flowsheet.specs.${key}`)}</span>{component(key, t(`flowsheet.specs.${key}`))}</div>))}
    </InputRow>}
    <InputRow label={t("equipment_window.key_recovery")}>{pair([spec("lk_recovery", { bare: true }), spec("hk_recovery", { bare: true })])}</InputRow>
    <InputBlock><fieldset disabled={locked} className="min-w-0"><ComponentPicker /></fieldset></InputBlock>
    {spec("reflux_ratio_factor")}
    {spec("pressure")}
    {spec("pressure_drop")}
    {spec("condenser_temperature")}
    <InputBlock><p className="text-xs text-muted">{t("equipment_window.stages_found")}</p></InputBlock>
  </>;
}

/**
 * Column calculated stage by stage (T1457). Condenser and reboiler each have a type, a mode and a
 * value. The engine finds one of the two values itself when a purity or a recovery is asked for.
 */
export function ColumnInputs({ unit }: { unit: Unit }) {
  const { t, doc, dispatch, spec, select, component, heading, setOptions } = useRows(unit);
  const metric = String(unit.options?.column_target_metric ?? "fixed");
  const kettle = unit.options?.reboiler_type !== "thermosiphon";
  const connected = (port: string) => doc.streams.some((s) => [s.to, s.from].some((e) => e.unit === unit.id && e.port === port));
  const column = (key: string) => t(`flowsheet.column_target.${key}`);
  /** Asks for a purity or recovery in place of `value`, which the engine then finds between two limits. */
  const mode = (name: string, label: string, value: string, target: "purity" | "recovery") => <>
    <InputRow label={label}>{select(name, label, metric === target ? target : "fixed",
      [["fixed", t(`flowsheet.specs.${value}`)], [target, `${column(target)} (${t("equipment_window.finds", { name: t(`flowsheet.specs.${value}`) })})`]],
      (v) => setOptions({ column_target_metric: v }))}</InputRow>
    {metric !== target ? spec(value) : <>
      <InputRow label={column("component")}>{component("column_target_component", column("component"))}</InputRow>
      <InputRow label={column("product")}>{select("column_target_product", column("product"), String(unit.options?.column_target_product ?? "distillate"),
        (["distillate", "bottoms"] as const).map((p) => [p, t(`flowsheet.ports.${p}`)]), (v) => setOptions({ column_target_product: v }))}</InputRow>
      {["column_target_fraction", ...(target === "purity" ? ["target_reflux_min", "target_reflux_max"] : ["target_distillate_min", "target_distillate_max"])].map((n) => spec(n))}
    </>}
  </>;
  return <>
    {heading(t("equipment_window.stages"), t("equipment_window.stages_from_top"))}
    {spec("number_of_stages")}
    {spec("feed_stage")}
    {["in2", "in3"].filter(connected).map((port) => spec(`feed_stage_${port}`, { kind: "feed_stage" }))}
    {["liquid_side_draw", "vapor_side_draw"].filter(connected).flatMap((port) => [spec(`${port}_stage`, { kind: "feed_stage" }), spec(`${port}_rate`, { kind: "molar_flow" })])}
    {spec("pressure")}
    {heading(t("equipment_window.condenser"))}
    <InputRow label={t("flowsheet.condenser_type.label")}>{select("condenser_type", t("flowsheet.condenser_type.label"), unit.options?.condenser_type === "partial" ? "partial" : "total",
      (["total", "partial"] as const).map((v) => [v, t(`flowsheet.condenser_type.${v}`)]), (v) => { setOptions({ condenser_type: v }); if (v === "partial" && unit.specs?.condenser_subcooling) dispatch({ type: "set_spec", id: unit.id, name: "condenser_subcooling", quantity: null }); })}</InputRow>
    {unit.options?.condenser_type !== "partial" && spec("condenser_subcooling")}
    {spec("condenser_pressure_drop")}
    {spec("reflux_pump_pressure")}
    {mode("condenser_mode", t("equipment_window.condenser_mode"), "reflux_ratio", "purity")}
    {heading(t("equipment_window.reboiler"))}
    <InputRow label={t("flowsheet.reboiler_type.label")}>{select("reboiler_type", t("flowsheet.reboiler_type.label"), kettle ? "kettle" : "thermosiphon",
      (["kettle", "thermosiphon"] as const).map((v) => [v, t(`flowsheet.reboiler_type.${v}`)]), (v) => setOptions({ reboiler_type: v }))}</InputRow>
    {!kettle && spec("reboiler_vapor_fraction", { kind: "vapor_fraction" })}
    {spec("bottoms_pump_pressure")}
    {mode("reboiler_mode", t("equipment_window.reboiler_mode"), "distillate_rate", "recovery")}
    {heading(t("equipment_window.heat_loss"))}
    {["heat_loss_area", "heat_loss_coefficient", "ambient_temperature"].map((name) => spec(name))}
    {COLUMN_SURROUNDINGS.some((name) => unit.specs?.[name]) && <InputBlock><p role="note" className="text-xs text-warn-text">{t("equipment_window.unproven")}</p></InputBlock>}
  </>;
}
