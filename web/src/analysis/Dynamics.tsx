import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult, Column } from "@/engine/bootstrap";
import type { StudyVariable } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Card, Choice, pointsOf, ToolLayout, useCalculation, ValueTable, type Outcome } from "./shared";
import { List, NeedRun, useNames, useOptions, VariableChoice } from "./StudyTools";
import { keyOf } from "./study";

interface Vessel { stream: string; residence_time?: number }
interface Change { variable?: StudyVariable; value?: number; time?: number }
interface Controller { measure?: StudyVariable; manipulate?: StudyVariable; gain?: number; integral_time?: number; setpoint?: number; lower?: number; upper?: number }
interface Asked { outputs: StudyVariable[]; controllers: Controller[] }

/** Response of the flowsheet over time, with hold-up in chosen streams and PI controllers (T159F2). */
export function Dynamics() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const { label, unit } = useNames();
  const { inputs: options, outputs: results, solved } = useOptions();
  // Plant totals need equipment sizes, which do not change over time.
  const outputs = results.filter((o) => o.variable.kind !== "plant");
  const { outcome, run, ready } = useCalculation("dynamics");
  const [vessels, setVessels] = useState<Vessel[]>([{ stream: "", residence_time: 300 }]);
  const [changes, setChanges] = useState<Change[]>([{ time: 0 }]);
  const [controllers, setControllers] = useState<Controller[]>([]);
  const [observe, setObserve] = useState<{ variable?: StudyVariable }[]>([{}]);
  const [duration, setDuration] = useState(1800);
  const [steps, setSteps] = useState("150");
  const [asked, setAsked] = useState<Asked>({ outputs: [], controllers: [] });
  const complete = vessels.length > 0 && vessels.every((v) => v.stream && v.residence_time) && changes.length > 0 && changes.every((c) => c.variable && c.value !== undefined)
    && controllers.every((c) => c.measure && c.manipulate && c.gain !== undefined) && observe.length > 0 && observe.every((o) => o.variable);
  /** Display units per SI unit; the gain is entered in display units of both quantities. */
  const slope = (v: StudyVariable) => units.toDisplay(v.field, 1) - units.toDisplay(v.field, 0);
  const calculate = () => {
    const chosen = observe.map((o) => o.variable!);
    setAsked({ outputs: chosen, controllers });
    void run(doc, { vessels, outputs: chosen, duration, steps: Number(steps), changes: changes.map((c) => ({ ...c, time: c.time ?? 0 })),
      controllers: controllers.map((c) => ({ ...c, gain: (c.gain! * slope(c.measure!)) / slope(c.manipulate!) })) });
  };
  const named: Outcome = outcome.state !== "done" || !outcome.result.columns ? outcome : { state: "done", result: { ...outcome.result,
    columns: Object.fromEntries(Object.entries(outcome.result.columns).map(([key, column]) => {
      const [group, k] = key.split("_");
      const variable = group === "output" ? asked.outputs[Number(k)] : group === "manipulated" ? asked.controllers[Number(k)]?.manipulate : undefined;
      return [key, variable ? { ...column, label: label(variable) } : column];
    })) } };
  const gainLabel = (c: Controller) => {
    const both = c.measure && c.manipulate ? [unit(c.manipulate) || "1", unit(c.measure) || "1"] : null;
    return t("analysis.dynamics.gain") + (both ? ` [${both[0]}/${both[1].includes("/") ? `(${both[1]})` : both[1]}]` : "");
  };
  return (
    <ToolLayout outcome={named} ready={ready} blocked={complete ? undefined : t("analysis.dynamics.incomplete")} onRun={calculate} inputs={<>
      <NeedRun show={!solved} />
      <List title={t("analysis.dynamics.vessel")} items={vessels} onChange={setVessels} blank={{ stream: "", residence_time: 300 }} max={8}>
        {(item, set) => <>
          <Choice label={t("analysis.dynamics.stream")} value={item.stream} onChange={(stream) => set({ stream })}
            options={[{ value: "", label: t("analysis.study.choose") }, ...doc.streams.map((s) => ({ value: s.id, label: s.label ? `${s.id} · ${s.label}` : s.id }))]} />
          <QuantityField label={t("analysis.dynamics.residence_time")} name="time" value={item.residence_time} onCommit={(v) => set({ residence_time: v ?? undefined })} />
        </>}
      </List>
      <p className="text-xs text-subtle">{t("analysis.dynamics.vessel_help")}</p>
      <List title={t("analysis.dynamics.change")} items={changes} onChange={setChanges} blank={{ time: 0 }} max={8}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.input")} value={item.variable} options={options} onChange={(o) => set({ variable: o?.variable, value: o?.value })} />
          <QuantityField key={item.variable ? keyOf(item.variable) : ""} label={t("analysis.dynamics.value")} name={item.variable?.field ?? "number"} value={item.value} onCommit={(v) => set({ value: v ?? undefined })} />
          <QuantityField label={t("analysis.dynamics.at")} name="time" value={item.time} onCommit={(v) => set({ time: v ?? undefined })} />
        </>}
      </List>
      <List title={t("analysis.dynamics.controller")} items={controllers} onChange={setControllers} blank={{ gain: 1, integral_time: 300 }} max={4}>
        {(item, set) => {
          const measured = item.measure?.field ?? "number", moved = item.manipulate?.field ?? "number";
          const y = item.measure ? keyOf(item.measure) : "", u = item.manipulate ? keyOf(item.manipulate) : "";
          return <>
            <VariableChoice label={t("analysis.dynamics.measure")} value={item.measure} options={outputs} onChange={(o) => set({ measure: o?.variable, setpoint: undefined })} />
            <VariableChoice label={t("analysis.dynamics.manipulate")} value={item.manipulate} options={options} onChange={(o) => set({ manipulate: o?.variable, lower: undefined, upper: undefined })} />
            <QuantityField label={gainLabel(item)} name="number" value={item.gain} onCommit={(v) => set({ gain: v ?? undefined })} />
            <QuantityField label={t("analysis.dynamics.integral_time")} name="time" value={item.integral_time} onCommit={(v) => set({ integral_time: v ?? undefined })} />
            <QuantityField key={`s${y}`} label={t("analysis.dynamics.setpoint")} name={measured} value={item.setpoint} onCommit={(v) => set({ setpoint: v ?? undefined })} />
            <QuantityField key={`l${u}`} label={t("analysis.study.lower")} name={moved} value={item.lower} onCommit={(v) => set({ lower: v ?? undefined })} />
            <QuantityField key={`h${u}`} label={t("analysis.study.upper")} name={moved} value={item.upper} onCommit={(v) => set({ upper: v ?? undefined })} />
          </>;
        }}
      </List>
      {controllers.length > 0 && <p className="text-xs text-subtle">{t("analysis.dynamics.controller_help")}</p>}
      <List title={t("analysis.study.output")} items={observe} onChange={setObserve} blank={{}} max={6}>
        {(item, set) => <VariableChoice label={t("analysis.study.result")} value={item.variable} options={outputs} onChange={(o) => set({ variable: o?.variable })} />}
      </List>
      <QuantityField label={t("analysis.dynamics.duration")} name="time" value={duration} onCommit={(v) => v && setDuration(v)} />
      <Choice label={t("analysis.dynamics.steps")} value={steps} onChange={setSteps} options={["50", "150", "300", "600"].map((v) => ({ value: v, label: v }))} />
      <p className="text-xs text-subtle">{t("analysis.dynamics.help")}</p>
    </>}>
      {(result) => <Response result={result} asked={asked} />}
    </ToolLayout>
  );
}

function Response({ result, asked }: { result: AnalysisResult; asked: Asked }) {
  const { t } = useTranslation();
  const names = useNames();
  const units = useUnits();
  const time = result.columns!.time;
  const showTime = (v: number) => units.toDisplay("time", v);
  const xLabel = t("analysis.pid.time", { unit: units.unit("time") });
  const chart = (key: string, variable: StudyVariable, column: Column, color: number, setpoint?: number) => {
    const unit = names.unit(variable, column.unit), name = names.label(variable);
    const show = (v: number) => names.show(variable, v);
    const values = column.values.filter((v): v is number => v !== null);
    const lines: Line[] = [{ id: key, name, color: `var(--opd-series-${color})`, points: pointsOf(time, column, showTime, show) }];
    if (setpoint !== undefined) lines.push({ id: "setpoint", name: t("analysis.dynamics.setpoint"), color: "var(--opd-series-2)", dashed: true,
      points: [time.values[0]!, time.values[time.values.length - 1]!].map((x) => [showTime(x), show(setpoint)]) });
    return (
      <Card key={key} title={name}>
        <XYChart title={name} xLabel={xLabel} yLabel={unit || name} lines={lines} />
        <ValueTable columns={["start", "end", "lowest", "highest"].map((k) => ({ label: t(`analysis.dynamics.${k}`), kind: variable.field }))}
          rows={[[values[0], values[values.length - 1], Math.min(...values), Math.max(...values)]]} />
      </Card>
    );
  };
  return (
    <div className="grid gap-4 2xl:grid-cols-2">
      {asked.outputs.map((v, k) => {
        const n = asked.controllers.findIndex((c) => c.measure && keyOf(c.measure) === keyOf(v));
        return chart(`output_${k}`, v, result.columns![`output_${k}`], 1, n < 0 ? undefined : result.setpoints?.[n]);
      })}
      {asked.controllers.map((c, k) => chart(`manipulated_${k}`, c.manipulate!, result.columns![`manipulated_${k}`], 3))}
    </div>
  );
}
