import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { isOpen } from "@/assignment/assignment";
import { InputBlock, InputRow } from "@/components/InputTable";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { specUnit } from "../catalog";
import { calculatedValue } from "./calculated";

const PAIR = ["u_overall", "area"];
const ONE_OF = ["hot_outlet_temperature", "cold_outlet_temperature", "duty", "ua", ...PAIR];

/**
 * Inputs of the exchanger of two streams (T1456): the hot and the cold side next to each other, under
 * the names of their streams. One of the thermal values is given; U and A together count as one.
 */
export function ExchangerInputs({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const results = run.state === "done" && !stale ? run.results ?? null : null;
  const open = (name: string) => isOpen(doc, "unit", unit.id, name);
  const has = (name: string) => unit.specs?.[name] !== undefined;
  const field = (name: string, row = false) => {
    const others = !ONE_OF.includes(name) ? [] : ONE_OF.filter((o) => o !== name && !(PAIR.includes(name) && PAIR.includes(o)));
    return <QuantityField key={name} label={t(`flowsheet.specs.${name}`)} name={name} row={row} bare={!row}
      value={unit.specs?.[name]?.value} calculated={calculatedValue(unit, name, doc, results)}
      disabled={readOnly || !open(name) || (!has(name) && others.some((o) => has(o) && !open(o)))}
      onCommit={(v) => dispatch({ type: "set_spec", id: unit.id, name, quantity: v === null ? null : { value: v, unit: specUnit(name) },
        exclusive: v === null ? undefined : others.filter(open) })} />;
  };
  const sides = (hot: ReactNode, cold: ReactNode) => <div className="grid grid-cols-2 gap-2">{hot}{cold}</div>;
  const line = (side: "hot" | "cold") => {
    const id = (port: string) => doc.streams.find((s) => [s.to, s.from].some((e) => e.unit === unit.id && e.port === `${side}_${port}`))?.id ?? "–";
    return <span className="min-w-0"><span className="block font-semibold">{t(`equipment_window.${side}_side`)}</span>
      <span className="num block truncate text-xs text-muted">{id("in")} → {id("out")}</span></span>;
  };
  const sized = unit.options?.geometry !== undefined;
  return <>
    <InputRow label={t("equipment_window.streams")}>{sides(line("hot"), line("cold"))}</InputRow>
    <InputRow label={t("flowsheet.specs.pressure_drop")}>{sides(field("hot_pressure_drop"), field("cold_pressure_drop"))}</InputRow>
    <InputBlock><p><span className="font-semibold">{t("flowsheet.groups.hx_spec")}</span> <span className="text-xs text-muted">{t(sized ? "equipment_window.at_most_one" : "equipment_window.one_of")}</span></p></InputBlock>
    <InputRow label={t("equipment_window.outlet_temperature")}>{sides(field("hot_outlet_temperature"), field("cold_outlet_temperature"))}</InputRow>
    {field("duty", true)}
    {field("ua", true)}
    <InputRow label={`${t("flowsheet.specs.u_overall")} × ${t("flowsheet.specs.area")}`}>{sides(field("u_overall"), field("area"))}</InputRow>
  </>;
}
