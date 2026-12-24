import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { Unit } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { specUnit } from "./catalog";

const FIELDS = ["air_temperature", "process_coefficient", "rows", "passes", "face_velocity", "tube_length", "fan_efficiency"];

/** Air side and tube bundle of an air cooler (T210). An empty field takes the engine's usual value, named in the help. */
export function AirSideEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.air_side.label")}</legend>
      {FIELDS.map((name) => (
        <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name} value={unit.specs?.[name]?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name, quantity: value === null ? null : { value, unit: specUnit(name) } })} />
      ))}
      <p className="text-xs text-subtle">{t("flowsheet.air_side.help")}</p>
      <p className="text-xs text-subtle">{t("analysis.air_cooler.coefficient_help")}</p>
      <p className="text-xs text-subtle">{t("analysis.air_cooler.help")}</p>
    </fieldset>
  );
}
