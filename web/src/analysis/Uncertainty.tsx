import { StudyBudget } from "./StudyBudget";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import type { StudyVariable } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, ToolLayout, useCalculation, type Outcome } from "./shared";
import { List, NeedRun, Range, VariableChoice, useNames, useOptions } from "./StudyTools";
import type { StudyOption } from "./study";

interface UncertainInput { variable?: StudyVariable; distribution: "uniform" | "normal"; lower?: number; upper?: number }
interface Asked { inputs: StudyVariable[]; outputs: StudyVariable[] }

const MAX_POINTS = 200; // of a curve in the chart

/** A first range: ± 5 K for a temperature, else ± 5 %. */
function around(option: StudyOption | undefined): { lower?: number; upper?: number } {
  if (!option?.value) return { lower: undefined, upper: undefined };
  const half = option.unit === "K" ? 5 : 0.05 * Math.abs(option.value);
  return { lower: option.value - half, upper: option.value + half };
}

/** Spread of the results when inputs are not known exactly (T159I). */
export function Uncertainty() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { label } = useNames();
  const { inputs: options, outputs, solved } = useOptions();
  const { outcome, run, ready } = useCalculation("uncertainty");
  const [inputs, setInputs] = useState<UncertainInput[]>([{ distribution: "uniform" }]);
  const [observe, setObserve] = useState<{ variable?: StudyVariable }[]>([{}]);
  const [samples, setSamples] = useState("100");
  const [asked, setAsked] = useState<Asked>({ inputs: [], outputs: [] });
  const complete = inputs.length > 0 && inputs.every((i) => i.variable && i.lower !== undefined && i.upper !== undefined && i.lower < i.upper)
    && observe.length > 0 && observe.every((o) => o.variable);
  const calculate = () => {
    const chosen = { inputs: inputs.map((i) => i.variable!), outputs: observe.map((o) => o.variable!) };
    setAsked(chosen);
    void run(doc, { inputs, outputs: chosen.outputs, samples: Number(samples) });
  };
  // The engine names its columns input_0, output_0, …; the table and CSV show the quantities.
  const named: Outcome = outcome.state !== "done" || !outcome.result.columns ? outcome : { state: "done", result: { ...outcome.result,
    columns: Object.fromEntries(Object.entries(outcome.result.columns).map(([key, column]) => {
      const [group, k] = key.split("_");
      const variable = (group === "input" ? asked.inputs : asked.outputs)[Number(k)];
      return [key, variable ? { ...column, label: label(variable) } : column];
    })) } };
  return (
    <ToolLayout outcome={named} ready={ready} blocked={complete ? undefined : t("analysis.study.incomplete")} onRun={calculate} inputs={<>
      <StudyBudget doc={doc} mode="uncertainty" request={complete ? { inputs, outputs: observe.map(o => o.variable), samples: Number(samples) } : undefined} />
      <List title={t("analysis.uncertainty.input")} items={inputs} onChange={setInputs} blank={{ distribution: "uniform" }} max={8}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.input")} value={item.variable} options={options} onChange={(o) => set({ variable: o?.variable, ...around(o) })} />
          <Choice label={t("analysis.uncertainty.distribution")} value={item.distribution} onChange={(v) => set({ distribution: v as UncertainInput["distribution"] })}
            options={["uniform", "normal"].map((v) => ({ value: v, label: t(`analysis.uncertainty.${v}`) }))} />
          <Range variable={item.variable} item={item} set={set} />
        </>}
      </List>
      <p className="text-xs text-subtle">{t("analysis.uncertainty.help")}</p>
      <NeedRun show={!solved} />
      <List title={t("analysis.study.output")} items={observe} onChange={setObserve} blank={{}} max={6}>
        {(item, set) => <VariableChoice label={t("analysis.study.result")} value={item.variable} options={outputs} onChange={(o) => set({ variable: o?.variable })} />}
      </List>
      <Choice label={t("analysis.uncertainty.samples")} value={samples} onChange={setSamples} options={["50", "100", "200", "500"].map((v) => ({ value: v, label: v }))} />
      <p className="text-xs text-subtle">{t("analysis.uncertainty.time")}</p>
    </>}>
      {(result) => <Spread result={result} asked={asked} />}
    </ToolLayout>
  );
}

function Spread({ result, asked }: { result: AnalysisResult; asked: Asked }) {
  const { t, i18n } = useTranslation();
  const names = useNames();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  return (
    <div className="grid gap-4 2xl:grid-cols-2">
      {result.statistics!.map((s, k) => {
        const variable = asked.outputs[k];
        const unit = names.unit(variable, s.unit);
        const show = (v: number) => names.show(variable, v);
        const digits = units.digits(variable.field);
        const values = (result.columns![`output_${k}`].values as number[]).map(show).sort((a, b) => a - b);
        const step = Math.max(1, Math.ceil(values.length / MAX_POINTS));
        const title = t("analysis.uncertainty.distribution_of", { name: names.label(variable) });
        // A deviation is a difference: no offset between temperature scales.
        const figures = [["mean", show(s.mean)], ["deviation", Math.abs(show(s.mean + s.deviation) - show(s.mean))], ["low", show(s.low)], ["high", show(s.high)]] as const;
        return (
          <Card key={k} title={names.label(variable)}>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
              {figures.map(([key, value]) => (
                <div key={key}>
                  <dt className="text-xs text-muted">{t(`analysis.uncertainty.${key}`)}</dt>
                  <dd className="num text-base">{formatNumber(value, lang, digits)}{unit && <span className="ml-1 text-xs text-muted">{unit}</span>}</dd>
                </div>
              ))}
            </dl>
            <XYChart title={title} xLabel={names.label(variable) + (unit && ` [${unit}]`)} yLabel={t("analysis.uncertainty.share")} yRange={[0, 100]}
              lines={[{ id: "share", name: names.label(variable), color: `var(--opd-series-${k + 1})`,
                points: values.flatMap((v, n): [number, number][] => (n % step && n < values.length - 1 ? [] : [[v, (100 * (n + 0.5)) / values.length]])) }]} />
            <table className="text-sm">
              <caption className="pb-1 text-left text-xs font-medium text-subtle">{t("analysis.uncertainty.influence")}</caption>
              <tbody>{asked.inputs.map((input, n) => {
                const r = s.correlation[n];
                return (
                  <tr key={n} className="border-b border-border last:border-b-0">
                    <th scope="row" className="!bg-transparent py-1 pr-3 text-left font-normal text-muted">{names.label(input)}</th>
                    <td className="num py-1 text-right">{r === null ? t("analysis.uncertainty.no_influence") : `${r > 0 ? "+" : ""}${formatNumber(r, lang, 2)}`}</td>
                  </tr>
                );
              })}</tbody>
            </table>
            <p className="text-xs text-subtle">{t("analysis.uncertainty.influence_help")}</p>
          </Card>
        );
      })}
    </div>
  );
}
