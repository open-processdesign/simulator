import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { readData, readFile, type FileProblem, type Layout } from "./regressionData";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

const SYMBOL: Record<string, string> = { nrtl_alpha: "α", nrtl_a: "a", nrtl_b: "b", wilson_a: "a", wilson_b: "b", uniquac_b: "b", margules_a: "A", vanlaar_a: "A", kij: "k" };

/** Fits the binary parameters of the document's property method to measured VLE data (T150B). */
export function RegressionTool() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("regress");
  const [pair, setPair] = useState([doc.components[0]?.id ?? "", doc.components[1]?.id ?? ""]);
  const [layout, setLayout] = useState<Layout>("isothermal");
  const [fixed, setFixed] = useState({ temperature: 323.15, pressure: 101325 });
  const [text, setText] = useState("");
  const [asked, setAsked] = useState<{ pair: string[]; isothermal: boolean }>({ pair, isothermal: true });
  const picker = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState<FileProblem | null>(null);
  const load = async (file: File | undefined) => {
    if (!file) return;
    const read = readFile(await file.text(), units.toDisplay, units.fromDisplay);
    setProblem("problem" in read ? read : null);
    if ("problem" in read) return;
    setLayout(read.layout);
    setText(read.text);
  };
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  const constant = layout === "isobaric" ? "pressure" : "temperature";
  const data = readData(text, layout, fixed[constant], units.fromDisplay);
  const columns = [...(layout === "isothermal" ? [] : [`T [${units.unit("temperature")}]`]), ...(layout === "isobaric" ? [] : [`P [${units.unit("pressure")}]`]), "x", "y"];
  const blocked = options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different")
    : data.row !== null ? t("analysis.regression.bad_row", { row: data.row }) : !data.points.length ? t("analysis.regression.need_data") : undefined;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => {
        setAsked({ pair, isothermal: new Set(data.points!.map((p) => p.temperature)).size === 1 });
        void run(doc, { i: pair[0], j: pair[1], data: data.points });
      }}
      inputs={<>
        <Choice label={t("analysis.phase.first")} value={pair[0]} options={options} onChange={(v) => setPair([v, pair[1]])} />
        <Choice label={t("analysis.phase.second")} value={pair[1]} options={options} onChange={(v) => setPair([pair[0], v])} />
        <Choice label={t("analysis.regression.layout")} value={layout} onChange={(v) => setLayout(v as Layout)}
          options={["isothermal", "isobaric", "both"].map((v) => ({ value: v, label: t(`analysis.regression.${v}`) }))} />
        {layout !== "both" && <QuantityField label={t(`flowsheet.specs.${constant}`)} name={constant} value={fixed[constant]}
          onCommit={(v) => v && setFixed({ ...fixed, [constant]: v })} />}
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.regression.data")}: {columns.join(", ")}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={9} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <div>
          <Button type="button" variant="secondary" size="sm" onClick={() => picker.current?.click()}>{t("analysis.regression.open_file")}</Button>
          <input ref={picker} type="file" hidden accept=".csv,.tsv,.txt,text/csv,text/plain" aria-label={t("analysis.regression.open_file")}
            onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
        {problem && <p role="alert" className="text-xs text-error">{t(`analysis.regression.file_${problem.problem}`, { ...problem })}</p>}
        <p className="text-xs text-subtle">{t("analysis.regression.file_help")}</p>
        <p className="text-xs text-subtle">{t("analysis.regression.data_help", { name: options.find((o) => o.value === pair[0])?.label ?? "" })}</p>
      </>}>
      {(result) => <Fit key={JSON.stringify(result.parameters)} result={result} {...asked} />}
    </ToolLayout>
  );
}

function Fit({ result, pair, isothermal }: { result: AnalysisResult; pair: string[]; isothermal: boolean }) {
  const { t, i18n } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const units = useUnits();
  const [saved, setSaved] = useState(false);
  const c = result.columns!;
  const name = (id: string) => doc.components.find((k) => k.id === id)?.name ?? id;
  const P = (v: number) => units.toDisplay("pressure", v);
  const sorted = (points: [number, number][]) => [...points].sort((a, b) => a[0] - b[0]);
  const liquid = t("analysis.phase.liquid", { name: name(pair[0]) });
  const measured = { dots: true, dashed: false };
  const vapour = c.y.values.some((v) => v !== null);
  const pressure: Line[] = isothermal ? [
    { id: "bubble", name: t("analysis.regression.fit_x"), color: "var(--opd-series-1)", points: sorted(pointsOf(c.x, c.pressure_calculated, undefined, P)) },
    { id: "dew", name: t("analysis.regression.fit_y"), color: "var(--opd-series-2)", points: sorted(pointsOf(c.y_calculated, c.pressure_calculated, undefined, P)) },
    { id: "x", name: t("analysis.regression.measured_x"), color: "var(--opd-series-1)", ...measured, points: pointsOf(c.x, c.pressure, undefined, P) },
    ...(vapour ? [{ id: "y", name: t("analysis.regression.measured_y"), color: "var(--opd-series-2)", ...measured, points: pointsOf(c.y, c.pressure, undefined, P) }] : []),
  ] : [
    { id: "error", name: t("analysis.regression.deviation"), color: "var(--opd-series-1)", ...measured,
      points: c.x.values.map((x, k) => [x!, 100 * (c.pressure_calculated.values[k]! / c.pressure.values[k]! - 1)]) },
    { id: "zero", name: "0", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 0]] }];
  const title = t(isothermal ? "analysis.phase.pxy" : "analysis.regression.deviation");
  const number = (v: number, key: string) => formatNumber(v, i18n.resolvedLanguage, key.endsWith("_b") ? 2 : 4);
  const cell = "px-2 py-1 text-right";
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.regression.pressure_deviation"), kind: "percent", value: 100 * result.pressure_deviation! },
        { label: t("analysis.regression.vapor_deviation"), kind: "number", value: result.vapor_deviation ?? null, digits: 4 },
        ...(result.consistency ? [{ label: t("analysis.regression.consistency"), kind: "number", value: result.consistency.index, digits: 0 }] : []),
        { label: t("analysis.regression.points"), kind: "number", value: c.x.values.length, digits: 0 }]} />
      <Card title={t("analysis.regression.parameters", { package: doc.thermo.package })}>
        <table className="max-w-xl text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className="px-2 py-1.5 text-left font-medium">{t("analysis.regression.parameter")}</th>
            <th className={cell}>{t("analysis.regression.value")}</th><th className={cell}>{t("analysis.regression.error")}</th>
          </tr></thead>
          <tbody>{result.parameters!.map((p) => {
            const error = result.standard_errors?.find((e) => e.name === p.name && e.i === p.i && e.j === p.j)?.value;
            const both = p.name === "kij" || p.name === "nrtl_alpha";
            return (
              <tr key={`${p.name}${p.i}${p.j}`} className="border-b border-border last:border-b-0">
                <td className="px-2 py-1">{SYMBOL[p.name]} · {name(p.i)} {both ? "–" : "→"} {name(p.j)}{p.name.endsWith("_b") && " [K]"}</td>
                <td className={`num ${cell}`}>{number(p.value, p.name)}</td>
                <td className={`num ${cell}`}>{error == null ? "–" : `± ${number(error, p.name)}`}</td>
              </tr>
            );
          })}</tbody>
        </table>
        {!readOnly && !doc.assignment && (
          <div className="flex items-center gap-3">
            <Button type="button" size="sm" disabled={saved} onClick={() => { dispatch({ type: "set_parameters", parameters: result.parameters! }); setSaved(true); }}>
              {t("analysis.regression.save")}
            </Button>
            <span role="status" className="text-sm text-muted">{saved && t("analysis.regression.saved")}</span>
          </div>
        )}
      </Card>
      <div className="grid gap-4 2xl:grid-cols-2">
        <Card title={title}>
          <XYChart title={title} lines={pressure} xRange={[0, 1]} xLabel={isothermal ? t("analysis.phase.fraction", { name: name(pair[0]) }) : liquid}
            yLabel={isothermal ? `${t("flowsheet.specs.pressure")} [${units.unit("pressure")}]` : "%"} />
        </Card>
        {vapour && (
          <Card title={t("analysis.phase.xy")}>
            <XYChart title={t("analysis.phase.xy")} square xRange={[0, 1]} yRange={[0, 1]} xLabel={liquid} yLabel={t("analysis.phase.vapor", { name: name(pair[0]) })}
              lines={[{ id: "fit", name: t("analysis.regression.fit"), color: "var(--opd-series-1)", points: sorted(pointsOf(c.x, c.y_calculated)) },
                { id: "data", name: t("analysis.regression.measured"), color: "var(--opd-series-2)", ...measured, points: pointsOf(c.x, c.y) },
                { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] }]} />
          </Card>
        )}
      </div>
    </>
  );
}
