import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";
import { captureChartAnalysis } from "@/results/chartAnalysis";
import { useRun } from "@/state/RunProvider";
import { ChartFromAnalysis } from "./ChartFromAnalysis";

/** T–x–y and P–x–y diagrams of a pair, each with its x–y diagram. */
export function PhaseDiagram() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { document } = useRun();
  const { outcome, run, ready } = useCalculation("diagram");
  const [type, setType] = useState<"txy" | "pxy">("txy");
  const [pair, setPair] = useState([doc.components[0]?.id ?? "", doc.components[1]?.id ?? ""]);
  const [pressure, setPressure] = useState(101325);
  const [temperature, setTemperature] = useState(350);
  const [asked, setAsked] = useState<{ type: "txy" | "pxy"; name: string }>({ type: "txy", name: "" });
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  const submit = () => {
    setAsked({ type, name: doc.components.find((c) => c.id === pair[0])?.name ?? pair[0] });
    const publish = captureChartAnalysis(document, doc, { kind: "phase", type, pair, constant: type === "txy" ? pressure : temperature });
    void run(doc, { type, i: pair[0], j: pair[1], ...(type === "txy" ? { pressure } : { temperature }) }).then(publish);
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={submit}
      blocked={options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different") : undefined}
      inputs={<>
        <Choice label={t("analysis.phase.type")} value={type} onChange={(v) => setType(v as "txy")}
          options={["txy", "pxy"].map((v) => ({ value: v, label: t(`analysis.phase.${v}`) }))} />
        <Choice label={t("analysis.phase.first")} value={pair[0]} options={options} onChange={(v) => setPair([v, pair[1]])} />
        <Choice label={t("analysis.phase.second")} value={pair[1]} options={options} onChange={(v) => setPair([pair[0], v])} />
        {type === "txy"
          ? <QuantityField label={t("flowsheet.specs.pressure")} name="pressure" value={pressure} onCommit={(v) => v && setPressure(v)} />
          : <QuantityField label={t("flowsheet.specs.temperature")} name="temperature" value={temperature} onCommit={(v) => v && setTemperature(v)} />}
      </>}>
      {(result) => <Diagrams result={result} {...asked} />}
    </ToolLayout>
  );
}

function Diagrams({ result, type, name }: { result: AnalysisResult; type: "txy" | "pxy"; name: string }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const kind = type === "txy" ? "temperature" : "pressure";
  const c = result.columns!;
  const show = (v: number) => units.toDisplay(kind, v);
  const points = (x: string, y: string, map = show): [number, number][] =>
    c[x].values.flatMap((v, k) => (v === null || c[y].values[k] === null ? [] : [[v, map(c[y].values[k]!)] as [number, number]]));
  const lines: Line[] = [
    { id: "bubble", name: t("analysis.phase.bubble"), color: "var(--opd-series-1)", points: points("x", "bubble") },
    { id: "dew", name: t("analysis.phase.dew"), color: "var(--opd-series-2)", points: points("x", "dew") }];
  const azeotropes = (result.azeotropes ?? []).map((a) => ({ x: a.x.value, value: a[kind].value }));
  const label = (a: { x: number; value: number }) =>
    `${t("analysis.azeotrope")} ${formatNumber(a.x, i18n.resolvedLanguage, 3)} · ${formatNumber(show(a.value), i18n.resolvedLanguage, units.digits(kind))} ${units.unit(kind)}`;
  return (
    <div className="grid gap-4 2xl:grid-cols-2">
      <Card title={t(`analysis.phase.${type}`)}>
        <ChartFromAnalysis kind="phase" result={result} />
        <XYChart title={t(`analysis.phase.${type}`)} lines={lines} xRange={[0, 1]} xLabel={t("analysis.phase.fraction", { name })}
          yLabel={`${t(`flowsheet.specs.${kind}`)} [${units.unit(kind)}]`} marks={azeotropes.map((a) => ({ x: a.x, y: show(a.value), label: label(a) }))} />
      </Card>
      <Card title={t("analysis.phase.xy")}>
        <XYChart title={t("analysis.phase.xy")} square xRange={[0, 1]} yRange={[0, 1]} xLabel={t("analysis.phase.liquid", { name })} yLabel={t("analysis.phase.vapor", { name })}
          lines={[{ id: "xy", name: t("analysis.phase.equilibrium"), color: "var(--opd-series-1)", points: points("x", "y", (v) => v) },
            { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] }]}
          marks={azeotropes.map((a) => ({ x: a.x, y: a.x, label: t("analysis.azeotrope") }))} />
      </Card>
    </div>
  );
}
