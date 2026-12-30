import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { commandButton, commands } from "@/lib/commands";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";
import type { Margins } from "./documents";
import { equipmentTable, lineTable } from "./lists";
import { ListTable } from "./ListTable";

/** Design margins, the same for both lists and the design report. */
export function MarginFields({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();
  const { margins } = useWorkspace();
  const margin = (key: keyof Margins, k: string) => (
    <QuantityField label={t(`engineering_lists.margin_${key}`)} name={k} value={margins[key]} onCommit={(v) => v !== null && setWorkspace({ margins: { ...margins, [key]: v } })} />
  );
  return (
    <>
      <div className={`grid max-w-3xl gap-2 ${compact ? "" : "sm:grid-cols-3"}`}>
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
  const report = commandButton(kind === "equipment" ? commands.reportSheets : commands.reportStreams,
    { results, current: true, traces: false, instruments: false, equipment: kind === "equipment", assignment: !!doc.assignment }, undefined);
  return (
    <div className="flex flex-col gap-3">
      <MarginFields />
      <ListTable list={list} doc={doc} title={t(`results.sections.${kind}.title`)} file={kind === "equipment" ? "equipment-list" : "line-list"} />
      <div><Button variant="secondary" onClick={report.onClick}>{report.label}</Button></div>
    </div>
  );
}
