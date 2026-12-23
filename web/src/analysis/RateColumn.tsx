import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { PACKING, RATES } from "./ColumnHydraulics";
import { Card, Choice, KeyFigures, pointsOf, ToolLayout, useCalculation, ValueTable } from "./shared";

const FIELDS = Object.fromEntries(Object.entries({ ...PACKING, ...RATES }).filter(([key]) => key !== "hetp"));
const color = (k: number) => `var(--opd-series-${(k % 8) + 1})`;

/** Packed column with film equations instead of ideal stages (T159J2). */
export function RateColumn() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run: solved, stale } = useRun();
  const { outcome, run, ready } = useCalculation("rate_column");
  const columns = doc.units.filter((u) => u.type === "distillation_column");
  const [unit, setUnit] = useState(columns[0]?.id ?? "");
  const [sizes, setSizes] = useState<Record<string, number | null>>({ height_above: null, height_below: null, diameter: null });
  const [settings, setSettings] = useState(() => Object.fromEntries(Object.entries(FIELDS).map(([k, [, v]]) => [k, v])));
  const results = solved.state === "done" && !stale ? solved.results : null;
  const request = { unit, ...settings, critical_tension: settings.critical_tension / 1000, ...Object.fromEntries(Object.entries(sizes).filter(([, v]) => v)) };
  const size = (key: string, label: string) => (
    <QuantityField label={label} name="length" value={sizes[key] ?? undefined} onCommit={(v) => setSizes({ ...sizes, [key]: v })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={() => void run({ ...doc, results }, request)}
      blocked={!columns.length ? t("analysis.hydraulics.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined}
      inputs={<>
        <Choice label={t("analysis.hydraulics.column")} value={unit} options={columns.map((u) => ({ value: u.id, label: u.id }))} onChange={setUnit} />
        {size("height_above", t("analysis.rate_column.height_above"))}
        {size("height_below", t("analysis.rate_column.height_below"))}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.rate_column.height_help")}</p>
        {size("diameter", t("analysis.hydraulics.diameter"))}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.hydraulics.diameter_help")}</p>
        {Object.entries(FIELDS).map(([key, [kind]]) => (
          <QuantityField key={key} label={t(`analysis.hydraulics.${key}`)} name={kind} value={settings[key]}
            onCommit={(v) => v !== null && setSettings({ ...settings, [key]: v })} />
        ))}
        <p className="text-xs text-subtle">{t("analysis.hydraulics.packing_help")}</p>
        <p className="text-xs text-subtle">{t("analysis.rate_column.help")}</p>
      </>}>
      {(result) => <Profiles result={result} />}
    </ToolLayout>
  );
}

function Profiles({ result }: { result: AnalysisResult }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const c = result.columns!, v = result.values!, species = result.species!;
  const names = Object.fromEntries(doc.components.map((x) => [x.id, x.name]));
  const name = (id: string) => names[id] ?? id;
  const show = (kind: string) => (x: number) => units.toDisplay(kind, x);
  const xLabel = t("analysis.rate_column.depth", { unit: units.unit("length") });
  const products = (["distillate", "bottoms"] as const).flatMap((p) => (["rate_based", "ideal_stages"] as const).map((s) => ({ p, s })));
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.hydraulics.diameter"), kind: "length", value: v.diameter.value, digits: 2 },
        { label: t("analysis.rate_column.height_above"), kind: "length", value: v.height_above.value, digits: 2 },
        { label: t("analysis.rate_column.height_below"), kind: "length", value: v.height_below.value, digits: 2 },
        { label: t("flowsheet.specs.condenser_duty"), kind: "power", value: v.condenser_duty.value },
        { label: t("flowsheet.specs.reboiler_duty"), kind: "power", value: v.reboiler_duty.value }]} />
      <Card title={t("analysis.rate_column.products")}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted"><tr>
              <th className="px-2 py-1.5 text-left font-medium">{t("analysis.rate_column.component")}</th>
              {products.map(({ p, s }) => <th key={p + s} className="px-2 py-1.5 text-right font-medium">{t(`analysis.rate_column.${p}`)} · {t(`analysis.rate_column.${s}`)}</th>)}
            </tr></thead>
            <tbody>{species.map((id, k) => (
              <tr key={id} className="border-b border-border last:border-b-0">
                <th scope="row" className="!bg-transparent px-2 py-1 text-left font-normal">{name(id)}</th>
                {products.map(({ p, s }) => <td key={p + s} className="num px-2 py-1 text-right">{formatNumber(result.compositions![p][s][k], i18n.resolvedLanguage, 4)}</td>)}
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Card>
      <Card title={t("analysis.rate_column.liquid")}>
        <XYChart title={t("analysis.rate_column.liquid")} xLabel={xLabel} yLabel={t("analysis.rate_column.fraction")} yRange={[0, 1]}
          lines={species.map((id, k) => ({ id, name: name(id), color: color(k), points: pointsOf(c.depth, c[`x_${id}`], show("length")) }))} />
      </Card>
      <Card title={t("analysis.rate_column.temperature")}>
        <XYChart title={t("analysis.rate_column.temperature")} xLabel={xLabel} yLabel={units.unit("temperature")}
          lines={[{ id: "T", name: t("flowsheet.specs.temperature"), color: color(0), points: pointsOf(c.depth, c.temperature, show("length"), show("temperature")) }]} />
      </Card>
      <Card title={t("analysis.rate_column.table")}>
        <ValueTable columns={[{ label: t("analysis.rate_column.position"), kind: "length" }, { label: t("flowsheet.specs.temperature"), kind: "temperature" },
          { label: t("analysis.rate_column.liquid_flow"), kind: "molar_flow" }, { label: t("analysis.rate_column.vapor_flow"), kind: "molar_flow" },
          { label: t("analysis.hydraulics.wetted_share"), kind: "fraction", digits: 3 }]}
          rows={c.depth.values.map((d, k) => [d, c.temperature.values[k], c.liquid_flow.values[k], c.vapor_flow.values[k], c.wetted_share.values[k]])} />
      </Card>
    </>
  );
}
