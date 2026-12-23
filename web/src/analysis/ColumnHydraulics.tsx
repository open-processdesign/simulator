import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { XYChart, type Line } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation, ValueTable } from "./shared";

const TRAYS: Record<string, [string, number]> = {
  tray_spacing: ["length", 0.6], weir_height: ["diameter", 0.05], hole_diameter: ["diameter", 0.005], hole_area_fraction: ["fraction", 0.1],
  downcomer_area_fraction: ["fraction", 0.12], tray_efficiency: ["fraction", 0.7], flooding_target: ["fraction", 0.8]};

/** The surface and constants are the example packing of Stichlmair, Bravo and Fair (1989); users enter their own. */
const PACKING: Record<string, [string, number]> = {
  hetp: ["length", 0.5], specific_area: ["number", 260], voidage: ["fraction", 0.68], c1: ["number", 32], c2: ["number", 7], c3: ["number", 1],
  flooding_target: ["fraction", 0.7]};
const FIELDS = { trays: TRAYS, packing: PACKING };
type Internals = keyof typeof FIELDS;

const defaults = (internals: Internals) => Object.fromEntries(Object.entries(FIELDS[internals]).map(([k, [, v]]) => [k, v]));

/** Sieve tray or packing check of a solved rigorous column. */
export function ColumnHydraulics() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run: solved, stale } = useRun();
  const { outcome, run, ready } = useCalculation("hydraulics");
  const columns = doc.units.filter((u) => u.type === "distillation_column");
  const [unit, setUnit] = useState(columns[0]?.id ?? "");
  const [internals, setInternals] = useState<Internals>("trays");
  const [diameter, setDiameter] = useState<number | null>(null);
  const [settings, setSettings] = useState(() => defaults("trays"));
  const results = solved.state === "done" && !stale ? solved.results : null;
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run({ ...doc, results }, { unit, internals, ...settings, ...(diameter ? { diameter } : {}) })}
      blocked={!columns.length ? t("analysis.hydraulics.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined}
      inputs={<>
        <Choice label={t("analysis.hydraulics.column")} value={unit} options={columns.map((u) => ({ value: u.id, label: u.id }))} onChange={setUnit} />
        <Choice label={t("analysis.hydraulics.internals")} value={internals}
          options={Object.keys(FIELDS).map((v) => ({ value: v, label: t(`analysis.hydraulics.${v}`) }))}
          onChange={(v) => { setInternals(v as Internals); setSettings(defaults(v as Internals)); }} />
        <QuantityField label={t("analysis.hydraulics.diameter")} name="length" value={diameter ?? undefined} onCommit={setDiameter} />
        <p className="-mt-1 text-xs text-subtle">{t("analysis.hydraulics.diameter_help")}</p>
        {Object.entries(FIELDS[internals]).map(([key, [kind]]) => (
          <QuantityField key={internals + key} label={t(`analysis.hydraulics.${key}`)} name={kind} value={settings[key]}
            onCommit={(v) => v !== null && setSettings({ ...settings, [key]: v })} />
        ))}
        {internals === "packing" && <p className="text-xs text-subtle">{t("analysis.hydraulics.packing_help")}</p>}
      </>}>
      {(result) => <Hydraulics result={result} />}
    </ToolLayout>
  );
}

function Hydraulics({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const c = result.columns!, v = result.values!;
  const stage = c.stage.values as number[];
  const trays = !!c.weeping;
  const names = trays ? ["flooding", "weeping", "downcomer_backup"] : ["flooding"];
  const lines: Line[] = names.map((n, k) => ({ id: n, name: t(`analysis.hydraulics.${n}`), color: `var(--opd-series-${k + 1})`,
    points: stage.map((s, j) => [s, 100 * c[n].values[j]!]) }));
  const top = Math.max(100, ...lines.flatMap((l) => l.points.map((p) => p[1]))) * 1.08;
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.hydraulics.diameter"), kind: "length", value: v.diameter.value, digits: 2 },
        ...(trays ? [{ label: t("analysis.hydraulics.actual_trays"), kind: "number", value: v.actual_trays.value, digits: 0 }] : []),
        { label: t(trays ? "analysis.hydraulics.height" : "analysis.hydraulics.packed_height"), kind: "length", value: v.height.value, digits: 1 },
        { label: t("analysis.hydraulics.total_drop"), kind: "pressure_difference", value: v.pressure_drop?.value ?? null }]} />
      <Card title={t("analysis.hydraulics.chart")}>
        <XYChart title={t("analysis.hydraulics.chart")} xLabel={t("profiles.stage")} yLabel={t("analysis.hydraulics.share")} yRange={[0, top]} lines={[...lines,
          { id: "limit", name: t("analysis.hydraulics.limit"), color: "var(--opd-error)", dashed: true, points: [[stage[0], 100], [stage[stage.length - 1], 100]] }]} />
      </Card>
      <Card title={t("analysis.hydraulics.table")}>
        <ValueTable columns={[{ label: t("profiles.stage"), kind: "number", digits: 0 }, ...names.map((n) => ({ label: t(`analysis.hydraulics.${n}`), kind: "fraction", digits: 3 })),
          trays ? { label: t("flowsheet.specs.pressure_drop"), kind: "pressure_difference" } : { label: `${t("analysis.columns.pressure_gradient")} [Pa/m]`, kind: "number", digits: 0 }]}
          rows={stage.map((s, j) => [s, ...names.map((n) => c[n].values[j]), (c.pressure_drop ?? c.pressure_gradient).values[j]])} />
      </Card>
    </>
  );
}
