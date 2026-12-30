import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import { parseNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { RecordedCurve } from "./RecordedCurve";
import { useSolvedStream } from "./SafetyTools";
import { Card, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";
import { captureChartAnalysis } from "@/results/chartAnalysis";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { ChartFromAnalysis } from "./ChartFromAnalysis";

/** An example curve (m³/h, m, %, m) so that the tool can be tried; users enter their pump's own. */
const EXAMPLE = [[0, 52], [36, 50, 45, 1.5], [72, 45, 68, 2.2], [108, 37, 76, 3.2], [144, 26, 70, 4.6], [180, 12, 55, 6.5]];

type Point = { flow: number; head: number; efficiency?: number; npsh?: number };

/** Rows of flow, head, efficiency [%] and NPSH required, in the user's units; the first bad row is named. */
export function parseCurve(text: string, flowToSI: (v: number) => number, lengthToSI: (v: number) => number): { points: Point[]; row: number | null } {
  const points: Point[] = [];
  const lines = text.split(/\r?\n/);
  for (let k = 0; k < lines.length; k++) {
    const cells = lines[k].trim().split(/[\t;]+|\s+/).filter(Boolean);
    if (!cells.length) continue;
    const values = cells.map(parseNumber);
    if (cells.length < 2 || cells.length > 4 || values.some((v) => v === null)) return { points, row: k + 1 };
    const [flow, head, efficiency, npsh] = values as number[];
    points.push({ flow: flowToSI(flow), head: lengthToSI(head),
      ...(efficiency !== undefined && efficiency > 0 ? { efficiency: efficiency / 100 } : {}),
      ...(npsh !== undefined ? { npsh: lengthToSI(npsh) } : {}) });
  }
  return { points, row: null };
}

/** Operating point of a pump on the system curve of a solved liquid stream (T200, T201). */
export function PumpCurve() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("pumps");
  const { stream, solved, blocked: notSolved, picker } = useSolvedStream();
  const { doc } = useFlowsheet();
  const { document, identity } = useRun();
  const lang = i18n.resolvedLanguage;
  const show = (kind: string, si: number) => Number(units.toDisplay(kind, si).toPrecision(6)).toLocaleString(lang, { useGrouping: false, maximumFractionDigits: 6 });
  const [text, setText] = useState(() => EXAMPLE.map(([q, h, e, n]) =>
    [show("volumetric_flow", q / 3600), show("length", h), ...(e === undefined ? [] : [e, show("length", n)])].join("\t")).join("\n"));
  const [f, setF] = useState<Record<string, number | undefined>>({ speed_ratio: 1, static_head: 15, pressure_rise: 0, length: 100, diameter: 0.1023,
    roughness: 4.6e-5, suction_height: 2 });
  const file = useRef<HTMLInputElement>(null);
  const curve = parseCurve(text, (v) => units.fromDisplay("volumetric_flow", v), (v) => units.fromDisplay("length", v));
  const blocked = notSolved ?? (curve.row !== null ? t("analysis.pump.bad_row", { row: curve.row })
    : curve.points.length < 3 ? t("analysis.pump.need_points") : undefined);

  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.pump.${key}`)} name={kind} value={f[key]} onCommit={(v) => setF({ ...f, [key]: v ?? undefined })} />
  );
  const request = () => ({
    type: "operating_point", stream, curve: curve.points, speed_ratio: f.speed_ratio ?? 1,
    static_head: f.static_head ?? 0, pressure_rise: f.pressure_rise ?? 0,
    ...(f.length && f.diameter ? { line: { length: f.length, diameter: f.diameter, roughness: f.roughness ?? 0 } } : {}),
    suction: { ...(f.suction_pressure !== undefined ? { pressure: f.suction_pressure } : {}), height: f.suction_height ?? 0,
      ...(f.suction_length && f.diameter ? { line: { length: f.suction_length, diameter: f.diameter, roughness: f.roughness ?? 0 } } : {}) },
  });
  const load = async (picked: File | undefined) => { if (picked) setText(await picked.text()); };

  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => {
      const publish = captureChartAnalysis(document, doc, { kind: "pump", stream }, identity?.id);
      void run(solved, request()).then(publish);
    }}
      inputs={<>
        {picker}
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.pump.curve_rows", { flow: units.unit("volumetric_flow"), length: units.unit("length") })}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={7} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <div>
          <Button type="button" variant="secondary" size="sm" onClick={() => file.current?.click()}>{t("analysis.pump.open_file")}</Button>
          <input ref={file} type="file" hidden accept=".csv,.tsv,.txt,text/csv,text/plain" aria-label={t("analysis.pump.open_file")}
            onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
        <RecordedCurve set="pump_catalog" onLoad={(r) => setText((r.curve as Required<Point>[]).map((p) => [show("volumetric_flow", p.flow), show("length", p.head), show("number", p.efficiency * 100), show("length", p.npsh)].join("\t")).join("\n"))} />
        <p className="text-xs text-subtle">{t("analysis.pump.curve_help")}</p>
        {field("speed_ratio", "number")}
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          <legend className="text-sm font-medium">{t("analysis.pump.system")}</legend>
          {field("static_head", "length")}
          {field("pressure_rise", "pressure_difference")}
          {field("length", "length")}
          {field("diameter", "diameter")}
          {field("roughness", "roughness")}
        </fieldset>
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          <legend className="text-sm font-medium">{t("analysis.pump.suction")}</legend>
          {field("suction_pressure", "pressure")}
          {field("suction_height", "length")}
          {field("suction_length", "length")}
          <p className="text-xs text-subtle">{t("analysis.pump.suction_help")}</p>
        </fieldset>
      </>}>
      {(r) => {
        const v = (key: string) => r.values?.[key]?.value ?? null;
        const figure = (key: string, kind: string, digits?: number) => ({ label: t(`analysis.pump.${key}`), kind, value: v(key), digits });
        const c = r.columns!;
        const point = v("flow") !== null ? [{ x: units.toDisplay("volumetric_flow", v("flow")!), y: units.toDisplay("length", v("head")!), label: t("analysis.pump.operating_point") }] : [];
        const flow = (q: number) => units.toDisplay("volumetric_flow", q), head = (h: number) => units.toDisplay("length", h);
        return (
          <>
            {v("flow") !== null && <KeyFigures items={[
              figure("flow", "volumetric_flow"), figure("head", "length", 2), figure("efficiency", "fraction", 3),
              figure("shaft_power", "power"), figure("npsh_available", "length", 2), figure("npsh_required", "length", 2),
              figure("npsh_margin", "length", 2), figure("stream_flow", "volumetric_flow"), figure("roughness", "roughness"),
            ]} />}
            <Card title={t("analysis.pump.chart")}>
              <ChartFromAnalysis kind="pump" result={r} />
              <XYChart title={t("analysis.pump.chart")} xLabel={t("analysis.pump.flow_axis", { unit: units.unit("volumetric_flow") })}
                yLabel={t("analysis.pump.head_axis", { unit: units.unit("length") })} marks={point}
                lines={[
                  { id: "pump", name: t("analysis.pump.pump_curve"), color: "var(--opd-series-1)", points: pointsOf(c.flow, c.pump_head, flow, head) },
                  { id: "system", name: t("analysis.pump.system_curve"), color: "var(--opd-series-2)", points: pointsOf(c.flow, c.system_head, flow, head) },
                  ...(c.npsh_required ? [{ id: "npsh", name: t("analysis.pump.npsh_required"), color: "var(--opd-series-3)", dashed: true, points: pointsOf(c.flow, c.npsh_required, flow, head) }] : []),
                ]} />
            </Card>
            <p className="text-xs text-subtle">{t("analysis.pump.note")}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
