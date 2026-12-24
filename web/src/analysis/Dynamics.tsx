import { Download } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { downloadText } from "@/results/csv";
import type { AnalysisResult, Column, PartialResult } from "@/engine/bootstrap";
import type { StudyVariable } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Card, Choice, pointsOf, ToolLayout, useCalculation, ValueTable, type Outcome } from "./shared";
import { List, NeedRun, useNames, useOptions, VariableChoice } from "./StudyTools";
import { keyOf } from "./study";

interface Vessel { stream: string; residence_time?: number }
interface Change { variable?: StudyVariable; value?: number; time?: number; ramp?: number }
interface Controller {
  measure?: StudyVariable; manipulate?: StudyVariable; gain?: number; integral_time?: number; setpoint?: number; lower?: number; upper?: number;
  measurement_time?: number; measurement_delay?: number; actuator_time?: number; rate_limit?: number;
  ff_measure?: StudyVariable; ff_gain?: number;
  master_measure?: StudyVariable; master_gain?: number; master_integral_time?: number; master_setpoint?: number;
  /** Split range: the first input moves over the first half of the signal, the second over the other half. */
  second?: StudyVariable; low_1?: number; high_1?: number; low_2?: number; high_2?: number;
}
interface Asked { outputs: StudyVariable[]; controllers: Controller[]; duration: number }
type Metric = { value: number; unit: string } | null;

/** Response of the flowsheet over time, with hold-up in chosen streams and PI controllers (T159F2), with sensors,
 * actuators, feedforward, cascade and split range (T232–T236), ramps (T237), response measures (T238) and a CSV trend (T239). */
export function Dynamics() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const { label, unit } = useNames();
  const { inputs: options, outputs: results, solved } = useOptions();
  // Plant totals need equipment sizes, which do not change over time.
  const outputs = results.filter((o) => o.variable.kind !== "plant");
  const { outcome, run, ready } = useCalculation("dynamics", true);
  const [vessels, setVessels] = useState<Vessel[]>([{ stream: "", residence_time: 300 }]);
  const [changes, setChanges] = useState<Change[]>([{ time: 0 }]);
  const [controllers, setControllers] = useState<Controller[]>([]);
  const [observe, setObserve] = useState<{ variable?: StudyVariable }[]>([{}]);
  const [duration, setDuration] = useState(1800);
  const [steps, setSteps] = useState("150");
  const [asked, setAsked] = useState<Asked>({ outputs: [], controllers: [], duration: 0 });
  const complete = vessels.length > 0 && vessels.every((v) => v.stream && v.residence_time) && changes.length > 0 && changes.every((c) => c.variable && c.value !== undefined)
    && controllers.every((c) => c.measure && c.manipulate && c.gain !== undefined && (!c.ff_measure || c.ff_gain !== undefined)
      && (!c.master_measure || c.master_gain !== undefined)
      && (!c.second || [c.low_1, c.high_1, c.low_2, c.high_2].every((v) => v !== undefined)))
    && observe.length > 0 && observe.every((o) => o.variable);
  /** Display units per SI unit; the gain is entered in display units of both quantities. */
  const slope = (v: StudyVariable) => units.toDisplay(v.field, 1) - units.toDisplay(v.field, 0);
  const calculate = () => {
    const chosen = observe.map((o) => o.variable!);
    setAsked({ outputs: chosen, controllers, duration });
    void run(doc, { vessels, outputs: chosen, duration, steps: Number(steps), changes: changes.map((c) => ({ ...c, time: c.time ?? 0 })),
      controllers: controllers.map((c) => request(c, slope)) });
  };
  const named: Outcome = outcome.state !== "done" || !outcome.result.columns ? outcome : { state: "done", result: { ...outcome.result,
    columns: Object.fromEntries(Object.entries(outcome.result.columns).map(([key, column]) => {
      const [group, k, j] = key.split("_");
      const c = asked.controllers[Number(k)];
      const variable = group === "output" ? asked.outputs[Number(k)] : group === "manipulated" && !c?.second ? c?.manipulate
        : group === "range" ? (j === "0" ? c?.manipulate : c?.second) : group === "measured" || group === "setpoint" ? c?.measure : undefined;
      const suffix = group === "measured" ? ` (${t("analysis.dynamics.measured")})` : group === "setpoint" ? ` (${t("analysis.dynamics.setpoint")})`
        : group === "manipulated" && c?.second ? t("analysis.dynamics.signal") : "";
      return [key, variable ? { ...column, label: label(variable) + suffix } : suffix ? { ...column, label: suffix } : column];
    })) } };
  const gainLabel = (c: Controller) => {
    const both = c.measure && c.manipulate ? [unit(c.manipulate) || "1", unit(c.measure) || "1"] : null;
    return t("analysis.dynamics.gain") + (both ? ` [${both[0]}/${both[1].includes("/") ? `(${both[1]})` : both[1]}]` : "");
  };
  return (
    <ToolLayout live={(partial) => <Live partial={partial} asked={asked} duration={asked.duration} />} outcome={named} ready={ready} blocked={complete ? undefined : t("analysis.dynamics.incomplete")} onRun={calculate} inputs={<>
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
          <QuantityField label={t("analysis.dynamics.ramp")} name="time" value={item.ramp} onCommit={(v) => set({ ramp: v ?? undefined })} />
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
            {!item.master_measure && <QuantityField key={`s${y}`} label={t("analysis.dynamics.setpoint")} name={measured} value={item.setpoint} onCommit={(v) => set({ setpoint: v ?? undefined })} />}
            {!item.second && <>
              <QuantityField key={`l${u}`} label={t("analysis.study.lower")} name={moved} value={item.lower} onCommit={(v) => set({ lower: v ?? undefined })} />
              <QuantityField key={`h${u}`} label={t("analysis.study.upper")} name={moved} value={item.upper} onCommit={(v) => set({ upper: v ?? undefined })} />
            </>}
            <details className="flex flex-col gap-2 text-sm" open={!!(item.measurement_time || item.measurement_delay || item.actuator_time || item.rate_limit || item.ff_measure || item.master_measure || item.second)}>
              <summary className="cursor-pointer text-xs font-medium text-subtle">{t("analysis.dynamics.more")}</summary>
              <div className="mt-2 flex flex-col gap-2">
                <QuantityField label={t("analysis.dynamics.measurement_time")} name="time" value={item.measurement_time} onCommit={(v) => set({ measurement_time: v ?? undefined })} />
                <QuantityField label={t("analysis.dynamics.measurement_delay")} name="time" value={item.measurement_delay} onCommit={(v) => set({ measurement_delay: v ?? undefined })} />
                <QuantityField label={t("analysis.dynamics.actuator_time")} name="time" value={item.actuator_time} onCommit={(v) => set({ actuator_time: v ?? undefined })} />
                <QuantityField label={t("analysis.dynamics.rate_limit", { unit: item.second ? "1" : unit(item.manipulate ?? { kind: "unit", id: "", field: "" }) || "1" })} name="number"
                  value={item.rate_limit} onCommit={(v) => set({ rate_limit: v ?? undefined })} />
                <VariableChoice label={t("analysis.dynamics.feedforward")} value={item.ff_measure} options={outputs} onChange={(o) => set({ ff_measure: o?.variable })} />
                {item.ff_measure && <QuantityField label={t("analysis.dynamics.ff_gain")} name="number" value={item.ff_gain} onCommit={(v) => set({ ff_gain: v ?? undefined })} />}
                <VariableChoice label={t("analysis.dynamics.master")} value={item.master_measure} options={outputs} onChange={(o) => set({ master_measure: o?.variable, master_setpoint: undefined, setpoint: undefined })} />
                {item.master_measure && <>
                  <QuantityField label={t("analysis.dynamics.master_gain")} name="number" value={item.master_gain} onCommit={(v) => set({ master_gain: v ?? undefined })} />
                  <QuantityField label={t("analysis.dynamics.master_integral_time")} name="time" value={item.master_integral_time} onCommit={(v) => set({ master_integral_time: v ?? undefined })} />
                  <QuantityField key={`m${item.master_measure ? keyOf(item.master_measure) : ""}`} label={t("analysis.dynamics.master_setpoint")} name={item.master_measure.field}
                    value={item.master_setpoint} onCommit={(v) => set({ master_setpoint: v ?? undefined })} />
                </>}
                <VariableChoice label={t("analysis.dynamics.second")} value={item.second} options={options} onChange={(o) => set({ second: o?.variable, lower: undefined, upper: undefined })} />
                {item.second && <>
                  <QuantityField key={`a${u}`} label={t("analysis.dynamics.range_low", { n: 1 })} name={moved} value={item.low_1} onCommit={(v) => set({ low_1: v ?? undefined })} />
                  <QuantityField key={`b${u}`} label={t("analysis.dynamics.range_high", { n: 1 })} name={moved} value={item.high_1} onCommit={(v) => set({ high_1: v ?? undefined })} />
                  <QuantityField key={`c${keyOf(item.second)}`} label={t("analysis.dynamics.range_low", { n: 2 })} name={item.second.field} value={item.low_2} onCommit={(v) => set({ low_2: v ?? undefined })} />
                  <QuantityField key={`d${keyOf(item.second)}`} label={t("analysis.dynamics.range_high", { n: 2 })} name={item.second.field} value={item.high_2} onCommit={(v) => set({ high_2: v ?? undefined })} />
                  <p className="text-xs text-subtle">{t("analysis.dynamics.split_help")}</p>
                </>}
              </div>
            </details>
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

/** The engine's request for one controller, in SI units; gains are entered in display units of both quantities. */
export function request(c: Controller, slope: (v: StudyVariable) => number): Record<string, unknown> {
  const out: Record<string, unknown> = { measure: c.measure, gain: c.gain, integral_time: c.integral_time };
  const optional = (key: string, value: unknown) => { if (value !== undefined && value !== null) out[key] = value; };
  if (c.second) {
    // The signal runs from 0 to 1, so the gain is per display unit of the measure only.
    out.gain = c.gain! * slope(c.measure!);
    out.ranges = [
      { manipulate: c.manipulate, signal_low: 0, signal_high: 0.5, value_low: c.low_1, value_high: c.high_1 },
      { manipulate: c.second, signal_low: 0.5, signal_high: 1, value_low: c.low_2, value_high: c.high_2 },
    ];
  } else {
    out.manipulate = c.manipulate;
    out.gain = (c.gain! * slope(c.measure!)) / slope(c.manipulate!);
    optional("lower", c.lower);
    optional("upper", c.upper);
    if (c.rate_limit !== undefined) out.rate_limit = c.rate_limit / slope(c.manipulate!);
  }
  if (c.second) optional("rate_limit", c.rate_limit);
  if (!c.master_measure) optional("setpoint", c.setpoint);
  optional("measurement_time", c.measurement_time);
  if (c.measurement_delay) out.measurement_delay = c.measurement_delay;
  optional("actuator_time", c.actuator_time);
  if (c.ff_measure) out.feedforward = { measure: c.ff_measure, gain: (c.ff_gain! * slope(c.ff_measure)) / (c.second ? 1 : slope(c.manipulate!)) };
  if (c.master_measure) {
    const master: Record<string, unknown> = { measure: c.master_measure, gain: (c.master_gain! * slope(c.master_measure)) / slope(c.measure!) };
    if (c.master_integral_time !== undefined) master.integral_time = c.master_integral_time;
    if (c.master_setpoint !== undefined) master.setpoint = c.master_setpoint;
    out.master = master;
  }
  if (out.integral_time === undefined) delete out.integral_time;
  return out;
}

/** The curves so far, over the whole time axis, and how far the calculation is (T239). */
function Live({ partial, asked, duration }: { partial: PartialResult; asked: Asked; duration: number }) {
  const { t } = useTranslation();
  const share = partial.step / partial.steps;
  return (
    <>
      <div className="flex items-center gap-3 text-sm text-muted">
        <span aria-hidden>{t("analysis.dynamics.live", { step: partial.step, steps: partial.steps })}</span>
        <progress className="h-1.5 w-48" style={{ accentColor: "var(--opd-accent)" }} value={share} aria-label={t("analysis.dynamics.live_label")} />
      </div>
      <div aria-live="off"><Response result={{ ok: true, issues: [], columns: partial.columns }} asked={asked} until={duration} /></div>
    </>
  );
}

/** With `until`, the response is still being calculated and the time axis ends there. */
function Response({ result, asked, until }: { result: AnalysisResult; asked: Asked; until?: number }) {
  const { t } = useTranslation();
  const names = useNames();
  const units = useUnits();
  const columns = result.columns!;
  const time = columns.time;
  const showTime = (v: number) => units.toDisplay("time", v);
  const xLabel = t("analysis.pid.time", { unit: units.unit("time") });
  const chart = (key: string, variable: StudyVariable, column: Column, color: number, extra: Line[] = []) => {
    const unit = names.unit(variable, column.unit), name = names.label(variable);
    const values = column.values.filter((v): v is number => v !== null);
    const lines: Line[] = [{ id: key, name, color: `var(--opd-series-${color})`, points: pointsOf(time, column, showTime, (v) => names.show(variable, v)) }, ...extra];
    return (
      <Card key={key} title={name}>
        <XYChart title={name} xLabel={xLabel} yLabel={unit || name} lines={lines} xRange={until ? [0, showTime(until)] : undefined} />
        {!until && <ValueTable columns={["start", "end", "lowest", "highest"].map((k) => ({ label: t(`analysis.dynamics.${k}`), kind: variable.field }))}
          rows={[[values[0], values[values.length - 1], Math.min(...values), Math.max(...values)]]} />}
      </Card>
    );
  };
  const overlay = (id: string, name: string, variable: StudyVariable, column: Column | undefined, constant?: number): Line[] => {
    const show = (v: number) => names.show(variable, v);
    if (column) return [{ id, name, color: "var(--opd-series-2)", dashed: true, points: pointsOf(time, column, showTime, show) }];
    if (constant === undefined) return [];
    return [{ id, name, color: "var(--opd-series-2)", dashed: true, points: [time.values[0]!, time.values[time.values.length - 1]!].map((x) => [showTime(x), show(constant)]) }];
  };
  const metrics = (result.metrics ?? []) as Record<string, Metric>[];
  const csv = () => {
    const keys = Object.keys(columns);
    const head = keys.map((k) => `${columns[k].label ?? (k === "time" ? t("analysis.dynamics.time") : k)} [${columns[k].unit}]`);
    const rows = time.values.map((_, i) => keys.map((k) => columns[k].values[i] ?? "").join(","));
    downloadText([head.map((h) => `"${h.replace(/"/g, '""')}"`).join(","), ...rows].join("\n"), "dynamics.csv");
  };
  return (
    <>
      {!until && <div className="flex justify-end">
        <Button type="button" variant="secondary" size="sm" onClick={csv}><Download aria-hidden />{t("analysis.dynamics.export")}</Button>
      </div>}
      {metrics.length > 0 && (
        <Card title={t("analysis.dynamics.metrics")}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border text-xs text-muted"><tr>
                {["result", "final", "max_deviation", "iae", "overshoot", "settling_time"].map((k) => <th key={k} className={`px-2 py-1.5 font-medium ${k === "result" ? "text-left" : "text-right"}`}>{t(`analysis.dynamics.m_${k}`)}</th>)}
              </tr></thead>
              <tbody>{asked.outputs.map((v, k) => {
                const m = metrics[k];
                const value = (x: number) => `${names.show(v, x)} ${names.unit(v, columns[`output_${k}`].unit)}`.trim();
                const deviation = (x: number) => names.show(v, x) - names.show(v, 0);
                return (
                  <tr key={k} className="border-b border-border last:border-b-0">
                    <td className="px-2 py-1">{names.label(v)}</td>
                    <td className="num px-2 py-1 text-right">{m.final ? value(m.final.value) : "–"}</td>
                    <td className="num px-2 py-1 text-right">{m.max_deviation ? deviation(m.max_deviation.value).toPrecision(4) : "–"}</td>
                    <td className="num px-2 py-1 text-right">{m.iae ? (deviation(m.iae.value) / units.toDisplay("time", 1)).toPrecision(4) : "–"}</td>
                    <td className="num px-2 py-1 text-right">{m.overshoot ? (m.overshoot.value * 100).toFixed(1) : "–"}</td>
                    <td className="num px-2 py-1 text-right">{m.settling_time ? showTime(m.settling_time.value).toPrecision(4) : "–"}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
          <p className="text-xs text-subtle">{t("analysis.dynamics.metrics_help", { time: units.unit("time") })}</p>
        </Card>
      )}
      <div className="grid gap-4 2xl:grid-cols-2">
        {asked.outputs.map((v, k) => {
          const n = asked.controllers.findIndex((c) => c.measure && keyOf(c.measure) === keyOf(v));
          const extra = n < 0 ? [] : [
            ...overlay("setpoint", t("analysis.dynamics.setpoint"), v, columns[`setpoint_${n}`], result.setpoints?.[n]),
            ...(columns[`measured_${n}`] ? [{ ...overlay("measured", t("analysis.dynamics.measured"), v, columns[`measured_${n}`])[0], color: "var(--opd-series-4)" }] : []),
          ];
          return chart(`output_${k}`, v, columns[`output_${k}`], 1, extra);
        })}
        {asked.controllers.flatMap((c, k) => c.second
          ? [chart(`range_${k}_0`, c.manipulate!, columns[`range_${k}_0`], 3), chart(`range_${k}_1`, c.second, columns[`range_${k}_1`], 5)]
          : [chart(`manipulated_${k}`, c.manipulate!, columns[`manipulated_${k}`], 3)])}
      </div>
    </>
  );
}
