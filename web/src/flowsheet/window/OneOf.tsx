import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { isOpen } from "@/assignment/assignment";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import type { RunResults } from "@/state/RunProvider";
import { specUnit, type SpecGroup } from "../catalog";
import { calculatedValue } from "./calculated";

/**
 * Inputs of which exactly one is given (T1454): all of them stand below each other, a value in one
 * empties the others, and what the run found for the others is written in grey.
 */
export function OneOf({ unit, group, results }: { unit: Unit; group: SpecGroup; results: RunResults | null }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const several = group.options.length > 1;
  const locked = !!doc.assignment && !group.options.some((o) => isOpen(doc, "unit", unit.id, o));
  const fields = group.options.map((name) => (
    <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name} disabled={locked}
      value={unit.specs?.[name]?.value} calculated={calculatedValue(unit, name, doc, results)}
      onCommit={(v) => dispatch({ type: "set_spec", id: unit.id, name, quantity: v === null ? null : { value: v, unit: specUnit(name) },
        exclusive: group.options.filter((o) => o !== name) })} />
  ));
  if (!several) return <>{fields}</>;
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-1.5 border-0 border-l-2 border-border-strong p-0 pl-3">
      <legend className="float-left mb-0.5 w-full p-0 text-sm font-semibold">{t(`flowsheet.groups.${group.key}`)}{" "}
        <span className="text-xs font-normal text-muted">{t(group.optional ? "equipment_window.at_most_one" : "equipment_window.one_of")}</span></legend>
      {fields}
    </fieldset>
  );
}
