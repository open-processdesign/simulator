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
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

/** An example map so that the tool can be tried (rpm, m³/s, kJ/kg, %); users enter their machine's own. */
const LINE = [[2, 52, 72], [2.5, 50, 78], [3, 45, 80], [3.5, 36, 76], [3.8, 28, 68]];
const EXAMPLE = [8000, 9000, 10000, 11000].flatMap((n) => LINE.map(([q, h, e]) => [n, (q * n) / 1e4, h * (n / 1e4) ** 2, e]));

export interface SpeedLine { speed: number; points: { flow: number; head: number; efficiency: number }[] }

/** Rows of speed, flow, head [kJ/kg] and efficiency [%], grouped by speed; the first bad row is named. */
export function parseMap(text: string, flowToSI: (v: number) => number): { lines: SpeedLine[]; row: number | null } {
  const lines = new Map<number, SpeedLine>();
  const rows = text.split(/\r?\n/);
  for (let k = 0; k < rows.length; k++) {
    const cells = rows[k].trim().split(/[\t;]+|\s+/).filter(Boolean);
    if (!cells.length) continue;
    const values = cells.map(parseNumber);
    if (cells.length !== 4 || values.some((v) => v === null || v <= 0)) return { lines: [...lines.values()], row: k + 1 };
    const [speed, flow, head, efficiency] = values as number[];
    if (!lines.has(speed)) lines.set(speed, { speed, points: [] });
    lines.get(speed)!.points.push({ flow: flowToSI(flow), head: head * 1000, efficiency: efficiency / 100 });
  }
  return { lines: [...lines.values()], row: null };
}

/** Operating point of a compressor on its performance map, with surge and choke limits (T202, T203). */
export function CompressorMap() {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("compressor_map");
  const { stream, solved, blocked: notSolved, picker } = useSolvedStream();
  const number = (v: number, digits = 5) => Number(v.toPrecision(digits)).toLocaleString(i18n.resolvedLanguage, { useGrouping: false, maximumFractionDigits: 6 });
  const [text, setText] = useState(() => EXAMPLE.map(([n, q, h, e]) => [n, number(units.toDisplay("volumetric_flow", q)), number(h), e].join("\t")).join("\n"));
  const [mode, setMode] = useState("rate");
  const [f, setF] = useState<Record<string, number | undefined>>({ speed: 10000, pressure: 3e5 });
  const file = useRef<HTMLInputElement>(null);
  const map = parseMap(text, (v) => units.fromDisplay("volumetric_flow", v));
  const blocked = notSolved ?? (map.row !== null ? t("analysis.compressor_map.bad_row", { row: map.row })
    : map.lines.length < 2 || map.lines.some((l) => l.points.length < 3) ? t("analysis.compressor_map.need_lines") : undefined);
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.compressor_map.${key}`)} name={kind} value={f[key]} onCommit={(v) => setF({ ...f, [key]: v ?? undefined })} />
  );
  const request = () => ({
    type: mode, stream, lines: map.lines, ...(mode === "rate" ? { speed: f.speed } : { pressure: f.pressure }),
    ...(f.reference_temperature !== undefined || f.reference_molar_mass !== undefined ? { reference: { temperature: f.reference_temperature, molar_mass: f.reference_molar_mass,
      ...(f.reference_compressibility !== undefined ? { compressibility: f.reference_compressibility } : {}) } } : {}),
  });
  const load = async (picked: File | undefined) => { if (picked) setText(await picked.text()); };
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(solved, request())}
      inputs={<>
        {picker}
        <Choice label={t("analysis.compressor_map.mode")} value={mode} onChange={setMode}
          options={["rate", "speed"].map((value) => ({ value, label: t(`analysis.compressor_map.modes.${value}`) }))} />
        {mode === "rate" ? field("speed", "number") : field("pressure", "pressure")}
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.compressor_map.rows", { flow: units.unit("volumetric_flow") })}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={10} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <div>
          <Button type="button" variant="secondary" size="sm" onClick={() => file.current?.click()}>{t("analysis.compressor_map.open_file")}</Button>
          <input ref={file} type="file" hidden accept=".csv,.tsv,.txt,text/csv,text/plain" aria-label={t("analysis.compressor_map.open_file")}
            onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
        <RecordedCurve set="compressor_catalog" onLoad={(r) => setText((r.lines as SpeedLine[]).flatMap((l) => l.points.map((p) => [l.speed, number(units.toDisplay("volumetric_flow", p.flow)), number(p.head / 1000), number(p.efficiency * 100)].join("\t"))).join("\n"))} />
        <p className="text-xs text-subtle">{t("analysis.compressor_map.rows_help")}</p>
        <fieldset className="flex flex-col gap-2 border-t border-border pt-2">
          <legend className="text-sm font-medium">{t("analysis.compressor_map.reference")}</legend>
          {field("reference_temperature", "temperature")}
          {field("reference_molar_mass", "molar_mass")}
          {field("reference_compressibility", "number")}
          <p className="text-xs text-subtle">{t("analysis.compressor_map.reference_help")}</p>
        </fieldset>
      </>}>
      {(r) => {
        const v = (key: string) => r.values?.[key]?.value ?? null;
        const scaled = (key: string, factor: number) => (v(key) === null ? null : v(key)! * factor);
        const figure = (key: string, kind: string, digits?: number, value = v(key)) => ({ label: t(`analysis.compressor_map.${key}`), kind, value, digits });
        const c = r.compressor_map!;
        const points = (l: { flow: number[]; head: number[] }) => l.flow.map((q, k) => [units.toDisplay("volumetric_flow", q), l.head[k] / 1000] as [number, number]);
        const at = v("machine_flow");
        return (
          <>
            {v("flow") !== null && <KeyFigures items={[
              figure("discharge_pressure", "pressure"), figure("discharge_temperature", "temperature"), figure("power", "power"), figure("speed", "number", 0),
              figure("pressure_ratio", "number", 3), figure("head", "number", 2, scaled("head", 1e-3)), figure("efficiency", "fraction", 3), figure("flow", "volumetric_flow"),
              figure("surge_margin", "number", 1, scaled("surge_margin", 100)), figure("choke_margin", "number", 1, scaled("choke_margin", 100)),
              figure("surge_flow", "volumetric_flow"), figure("choke_flow", "volumetric_flow"),
              ...(v("recycle_flow") !== null ? [figure("recycle_flow", "volumetric_flow")] : []),
              ...(f.reference_temperature !== undefined ? [figure("corrected_speed", "number", 0), figure("corrected_flow", "volumetric_flow")] : []),
            ]} />}
            <Card title={t("analysis.compressor_map.chart")}>
              <XYChart title={t("analysis.compressor_map.chart")} xLabel={t("analysis.compressor_map.flow_axis", { unit: units.unit("volumetric_flow") })}
                yLabel={t("analysis.compressor_map.head_axis")}
                marks={at !== null ? [{ x: units.toDisplay("volumetric_flow", at), y: v("head")! / 1000, label: t("analysis.compressor_map.operating_point") }] : []}
                lines={[
                  ...c.lines.map((l, k) => ({ id: `n${k}`, name: t("analysis.compressor_map.line", { speed: number(l.speed) }), color: `var(--opd-series-${1 + (k % 4)})`, points: points(l) })),
                  { id: "surge", name: t("analysis.compressor_map.surge"), color: "var(--opd-error)", dashed: true, points: points(c.surge) },
                  { id: "choke", name: t("analysis.compressor_map.choke"), color: "var(--opd-warn)", dashed: true, points: points(c.choke) },
                ]} />
            </Card>
            <p className="text-xs text-subtle">{t("analysis.compressor_map.note")}</p>
          </>
        );
      }}
    </ToolLayout>
  );
}
