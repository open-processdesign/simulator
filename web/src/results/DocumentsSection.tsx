import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";
import type { Margins } from "./documents";
import { equipmentTable, lineTable } from "./lists";
import { ListTable } from "./ListTable";

/** Design margins, the same for both lists and the design report. */
export function MarginFields() {
  const { t } = useTranslation();
  const { margins } = useWorkspace();
  const margin = (key: keyof Margins, k: string) => (
    <QuantityField label={t(`engineering_lists.margin_${key}`)} name={k} value={margins[key]} onCommit={(v) => v !== null && setWorkspace({ margins: { ...margins, [key]: v } })} />
  );
  return (
    <>
      <div className="grid max-w-3xl gap-2 sm:grid-cols-3">
        {margin("pressure", "fraction")}
        {margin("minimum_pressure", "pressure_difference")}
        {margin("temperature", "temperature_difference")}
      </div>
      <p className="max-w-3xl text-xs text-subtle">{t("engineering_lists.margin_help")}</p>
    </>
  );
}

/** Equipment list (T281) or line list (T282) with design margins and a CSV copy. */
export function DocumentsSection({ doc, results, kind }: { doc: Flowsheet; results: RunResults; kind: "equipment" | "lines" }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { margins } = useWorkspace();
  const list = (kind === "equipment" ? equipmentTable : lineTable)(doc, results, margins, t, units, i18n.resolvedLanguage);
  return (
    <div className="flex flex-col gap-3">
      <MarginFields />
      <ListTable list={list} doc={doc} title={t(`results.sections.${kind}.title`)} file={kind === "equipment" ? "equipment-list" : "line-list"} />
    </div>
  );
}
