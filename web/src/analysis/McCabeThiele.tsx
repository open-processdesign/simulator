import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { XYChart, type Line } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

/** McCabe–Thiele construction for a solved binary column (T144B). */
export function McCabeThiele() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run: solved, stale } = useRun();
  const { outcome, run, ready } = useCalculation("diagram");
  const columns = doc.units.filter((u) => u.type === "distillation_column" || u.type === "shortcut_column");
  const [unit, setUnit] = useState(columns[0]?.id ?? "");
  const results = solved.state === "done" && !stale ? solved.results : null;
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run({ ...doc, results }, { type: "mccabe_thiele", unit })}
      blocked={!columns.length ? t("analysis.mccabe.need_column") : !results ? t("analysis.hydraulics.need_run") : undefined}
      inputs={<>
        <Choice label={t("analysis.hydraulics.column")} value={unit} options={columns.map((u) => ({ value: u.id, label: u.id }))} onChange={setUnit} />
        <p className="text-xs text-subtle">{t("analysis.mccabe.help")}</p>
      </>}>
      {(result) => <Construction result={result} name={doc.components.find((c) => c.id === result.light)?.name ?? ""} />}
    </ToolLayout>
  );
}

function Construction({ result, name }: { result: AnalysisResult; name: string }) {
  const { t } = useTranslation();
  const c = result.columns!, v = result.values!;
  const at = (key: string) => v[key]!.value;
  const crossing: [number, number] = [at("crossing_x"), at("crossing_y")];
  const line = (id: string, color: string, points: [number, number][], extra: Partial<Line> = {}): Line =>
    ({ id, name: t(`analysis.mccabe.${id}`), color, points, ...extra });
  const corner = (key: string): [number, number] => [at(key), at(key)];
  const lines = [
    line("equilibrium", "var(--opd-series-1)", pointsOf(c.x, c.y)),
    line("operating", "var(--opd-series-3)", [corner("distillate_fraction"), crossing, corner("bottoms_fraction")]),
    line("feed", "var(--opd-series-4)", [corner("feed_fraction"), crossing]),
    ...(c.step_x.values.length ? [line("steps", "var(--opd-series-2)", pointsOf(c.step_x, c.step_y))] : []),
    ...(c.column_x ? [line("column", "var(--opd-text)", pointsOf(c.column_x, c.column_y), { dots: true })] : []),
    { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] as [number, number][] }];
  const figures: [string, number][] = [["stages", 1], ["minimum_stages", 1], ["feed_stage", 0], ["feed_quality", 2],
    ["reflux_ratio", 2], ["minimum_reflux_ratio", 2], ["distillate_fraction", 4], ["bottoms_fraction", 4]];
  return (
    <>
      <KeyFigures items={figures.map(([key, digits]) => ({ label: t(`analysis.mccabe.${key}`), kind: "number", value: v[key]?.value ?? null, digits }))} />
      <Card title={t("analysis.mccabe.chart")}>
        <XYChart title={t("analysis.mccabe.chart")} square xRange={[0, 1]} yRange={[0, 1]} lines={lines}
          xLabel={t("analysis.phase.liquid", { name })} yLabel={t("analysis.phase.vapor", { name })} />
        <p className="text-xs text-subtle">{t("analysis.mccabe.note")}</p>
      </Card>
    </>
  );
}
