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
  downcomer_area_fraction: ["fraction", 0.12], tray_efficiency: ["fraction", 0.7], flooding_target: ["fraction", 0.8], calming_zone: ["diameter", 0.05]};

/** Layout of one sieve tray (T211): value name and unit kind. */
const LAYOUT: [string, string, number?][] = [
  ["column_area", "area"], ["active_area", "area"], ["downcomer_area", "area"], ["perforated_area", "area"], ["hole_area", "area"],
  ["weir_length", "length", 3], ["weir_ratio", "fraction", 3], ["downcomer_width", "length", 3], ["flow_path_length", "length", 3],
  ["hole_count", "number", 0], ["hole_pitch", "diameter"], ["downcomer_residence", "time", 1]];

/** The surface and constants are the example packing of Stichlmair, Bravo and Fair (1989); users enter their own. */
export const PACKING: Record<string, [string, number]> = {
  hetp: ["length", 0.5], specific_area: ["number", 260], voidage: ["fraction", 0.68], c1: ["number", 32], c2: ["number", 7], c3: ["number", 1],
  flooding_target: ["fraction", 0.7]};
export const RATES: Record<string, [string, number]> = { packing_size: ["diameter", 0.025], critical_tension: ["number", 61] };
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
  const [source, setSource] = useState<"hetp" | "rates">("hetp");
  const [rates, setRates] = useState(() => Object.fromEntries(Object.entries(RATES).map(([k, [, v]]) => [k, v])));
  const [light, setLight] = useState("");
  const [heavy, setHeavy] = useState("");
  const byRates = internals === "packing" && source === "rates";
  const names = [{ value: "", label: t("analysis.hydraulics.automatic") }, ...doc.components.map((c) => ({ value: c.id, label: c.name }))];
  const request = { unit, internals, ...settings, ...(diameter ? { diameter } : {}),
    ...(byRates ? { height_from: "rates", packing_size: rates.packing_size, critical_tension: rates.critical_tension / 1000, ...(light ? { light } : {}), ...(heavy ? { heavy } : {}) } : {}) };
  const results = solved.state === "done" && !stale ? solved.results : null;
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run({ ...doc, results }, request)}
      blocked={!columns.length ? t("analysis.hydraulics.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined}
      inputs={<>
        <Choice label={t("analysis.hydraulics.column")} value={unit} options={columns.map((u) => ({ value: u.id, label: u.id }))} onChange={setUnit} />
        <Choice label={t("analysis.hydraulics.internals")} value={internals}
          options={Object.keys(FIELDS).map((v) => ({ value: v, label: t(`analysis.hydraulics.${v}`) }))}
          onChange={(v) => { setInternals(v as Internals); setSettings(defaults(v as Internals)); }} />
        <QuantityField label={t("analysis.hydraulics.diameter")} name="length" value={diameter ?? undefined} onCommit={setDiameter} />
        <p className="-mt-1 text-xs text-subtle">{t("analysis.hydraulics.diameter_help")}</p>
        {internals === "packing" && <Choice label={t("analysis.hydraulics.height_from")} value={source}
          options={(["hetp", "rates"] as const).map((v) => ({ value: v, label: t(`analysis.hydraulics.from_${v}`) }))} onChange={(v) => setSource(v as typeof source)} />}
        {Object.entries(FIELDS[internals]).filter(([key]) => !(byRates && key === "hetp")).map(([key, [kind]]) => (
          <QuantityField key={internals + key} label={t(`analysis.hydraulics.${key}`)} name={kind} value={settings[key]}
            onCommit={(v) => v !== null && setSettings({ ...settings, [key]: v })} />
        ))}
        {byRates && <>
          {Object.entries(RATES).map(([key, [kind]]) => (
            <QuantityField key={key} label={t(`analysis.hydraulics.${key}`)} name={kind} value={rates[key]} onCommit={(v) => v !== null && setRates({ ...rates, [key]: v })} />
          ))}
          <Choice label={t("analysis.hydraulics.light")} value={light} options={names} onChange={setLight} />
          <Choice label={t("analysis.hydraulics.heavy")} value={heavy} options={names} onChange={setHeavy} />
          <p className="text-xs text-subtle">{t("analysis.hydraulics.rates_help")}</p>
        </>}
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
        ...(v.mean_hetp ? [{ label: t("analysis.hydraulics.mean_hetp"), kind: "length", value: v.mean_hetp.value, digits: 2 }] : []),
        { label: t("analysis.hydraulics.total_drop"), kind: "pressure_difference", value: v.pressure_drop?.value ?? null }]} />
      <Card title={t("analysis.hydraulics.chart")}>
        <XYChart title={t("analysis.hydraulics.chart")} xLabel={t("profiles.stage")} yLabel={t("analysis.hydraulics.share")} yRange={[0, top]} lines={[...lines,
          { id: "limit", name: t("analysis.hydraulics.limit"), color: "var(--opd-error)", dashed: true, points: [[stage[0], 100], [stage[stage.length - 1], 100]] }]} />
      </Card>
      {c.hetp && <Card title={t("analysis.hydraulics.heights")}>
        <XYChart title={t("analysis.hydraulics.heights")} xLabel={t("profiles.stage")} yLabel="m" lines={["hetp", "gas_height", "liquid_height"].map((n, k) => ({
          id: n, name: t(`analysis.hydraulics.${n}`), color: `var(--opd-series-${k + 1})`, points: stage.map((s, j) => [s, c[n].values[j]!]) }))} />
      </Card>}
      {trays && v.hole_pitch && <Card title={t("analysis.hydraulics.layout")}>
        <KeyFigures items={LAYOUT.map(([key, kind, digits]) => ({ label: t(`analysis.hydraulics.${key}`), kind, value: v[key]?.value ?? null, digits }))} />
      </Card>}
      <Card title={t("analysis.hydraulics.table")}>
        <ValueTable columns={[{ label: t("profiles.stage"), kind: "number", digits: 0 }, ...names.map((n) => ({ label: t(`analysis.hydraulics.${n}`), kind: "fraction", digits: 3 })),
          trays ? { label: t("flowsheet.specs.pressure_drop"), kind: "pressure_difference" } : { label: `${t("analysis.columns.pressure_gradient")} [Pa/m]`, kind: "number", digits: 0 },
          ...(c.hetp ? [{ label: t("analysis.hydraulics.hetp"), kind: "length", digits: 3 }, { label: t("analysis.hydraulics.wetted_share"), kind: "fraction", digits: 3 }] : [])]}
          rows={stage.map((s, j) => [s, ...names.map((n) => c[n].values[j]), (c.pressure_drop ?? c.pressure_gradient).values[j],
            ...(c.hetp ? [c.hetp.values[j], c.wetted_share.values[j]] : [])])} />
      </Card>
    </>
  );
}
