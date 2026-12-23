import { Download } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { fileName } from "@/state/persistence";
import { useUnits } from "@/units/UnitSetProvider";
import { downloadText, tableCsv } from "./csv";
import { DEFAULT_MARGINS, equipmentList, lineList, type EquipmentRow, type Margins } from "./documents";
import { resultName } from "./UnitResults";

type Column<T> = { key: keyof T & string; kind?: string; label: string; text?: (row: T) => string };

/** Equipment list (T281) or line list (T282) with design margins and a CSV copy. */
export function DocumentsSection({ doc, results, kind }: { doc: Flowsheet; results: RunResults; kind: "equipment" | "lines" }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const [margins, setMargins] = useState<Margins>(DEFAULT_MARGINS);
  const show = (k: string, v: number | undefined) => (v === undefined ? "–" : formatNumber(units.toDisplay(k, v), i18n.resolvedLanguage, units.digits(k)));
  const label = (key: string, k?: string) => `${t(`engineering_lists.${key}`)}${k && units.unit(k) !== "–" ? ` [${units.unit(k)}]` : ""}`;
  const rows = kind === "equipment" ? equipmentList(doc, results, margins) : lineList(doc, results, margins);
  const duty = (all: EquipmentRow["duties"]) => all.length === 0 ? "–"
    : all.map((d) => (all.length > 1 ? `${resultName(t, d.name)}: ` : "") + show("power", d.value)).join("; ");
  const columns: Column<Record<string, unknown>>[] = (kind === "equipment" ? [
    { key: "tag", label: label("tag") }, { key: "type", label: label("type"), text: (r) => t(`units.${r.type}`, { defaultValue: String(r.type) }) },
    { key: "service", label: label("service") },
    { key: "temperature_min", kind: "temperature", label: label("temperature_min", "temperature") },
    { key: "temperature_max", kind: "temperature", label: label("temperature_max", "temperature") },
    { key: "pressure_max", kind: "pressure", label: label("pressure_max", "pressure") },
    { key: "design_temperature", kind: "temperature", label: label("design_temperature", "temperature") },
    { key: "design_pressure", kind: "pressure_difference", label: label("design_pressure", "pressure_difference") },
    { key: "duties", label: label("duty", "power"), text: (r) => duty(r.duties as EquipmentRow["duties"]) }, { key: "power", kind: "power", label: label("power", "power") },
  ] : [
    { key: "line", label: label("line") }, { key: "from", label: label("from") }, { key: "to", label: label("to") },
    { key: "phase", label: label("phase"), text: (r) => t(`engineering_lists.phases.${r.phase}`) },
    { key: "temperature", kind: "temperature", label: label("temperature", "temperature") },
    { key: "pressure", kind: "pressure", label: label("pressure", "pressure") },
    { key: "mass_flow", kind: "mass_flow", label: label("mass_flow", "mass_flow") },
    { key: "volumetric_flow", kind: "volumetric_flow", label: label("volumetric_flow", "volumetric_flow") },
    { key: "density", kind: "density", label: label("density", "density") },
    { key: "design_temperature", kind: "temperature", label: label("design_temperature", "temperature") },
    { key: "design_pressure", kind: "pressure_difference", label: label("design_pressure", "pressure_difference") },
  ]) as Column<Record<string, unknown>>[];
  const records = rows as unknown as Record<string, unknown>[];
  const cell = (c: Column<Record<string, unknown>>, r: Record<string, unknown>) =>
    c.text ? c.text(r) : c.kind ? show(c.kind, r[c.key] as number | undefined) : String(r[c.key] ?? "–");
  const exportCsv = () => downloadText(tableCsv([{ headers: columns.map((c) => c.label),
    rows: records.map((r) => columns.map((c) => (c.kind ? (r[c.key] === undefined ? null : units.toDisplay(c.kind, r[c.key] as number)) : cell(c, r)))) }],
  i18n.resolvedLanguage), fileName(doc).replace(/\.opd\.json$/, kind === "equipment" ? "-equipment-list.csv" : "-line-list.csv"));
  const margin = (key: keyof Margins, k: string) => (
    <QuantityField label={t(`engineering_lists.margin_${key}`)} name={k} value={margins[key]} onCommit={(v) => v !== null && setMargins({ ...margins, [key]: v })} />
  );
  return (
    <div className="flex flex-col gap-3">
      <div className="grid max-w-3xl gap-2 sm:grid-cols-3">
        {margin("pressure", "fraction")}
        {margin("minimum_pressure", "pressure_difference")}
        {margin("temperature", "temperature_difference")}
      </div>
      <p className="max-w-3xl text-xs text-subtle">{t("engineering_lists.margin_help")}</p>
      <div className="flex justify-end">
        <Button type="button" variant="secondary" size="sm" onClick={exportCsv}><Download aria-hidden />{t("engineering_lists.export")}</Button>
      </div>
      <div className="overflow-x-auto rounded-md border border-border bg-surface">
        <table className="w-full text-sm" aria-label={t(`results.sections.${kind === "equipment" ? "equipment" : "lines"}.title`)}>
          <thead className="border-b border-border text-xs text-muted">
            <tr>{columns.map((c) => <th key={c.key} className={`px-2 py-1.5 font-medium ${c.kind ? "text-right" : "text-left"}`}>{c.label}</th>)}</tr>
          </thead>
          <tbody>{records.map((r, k) => (
            <tr key={k} className="border-b border-border last:border-b-0">
              {columns.map((c) => <td key={c.key} className={`px-2 py-1 ${c.kind ? "num text-right" : ""}`}>{cell(c, r)}</td>)}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
