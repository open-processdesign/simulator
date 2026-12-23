import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

const RULES = ["simc", "ziegler_nichols", "ultimate", "cohen_coon", "manual"];
const heading = "mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle";

/** Tuning and response of a PID loop (T159F). */
export function PidLoop() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("control");
  const [mode, setMode] = useState("PI");
  const [rule, setRule] = useState("simc");
  const [f, setF] = useState<Record<string, number | undefined>>({ gain: 1, time_constant: 60, second_time_constant: 0, dead_time: 10,
    controller_gain: 1, integral_time: 60, derivative_time: 0, setpoint_step: 1, load_step: 0 });
  const field = (key: string, kind: string, optional = false) => (
    <QuantityField key={key} label={t(`analysis.pid.${key}`)} name={kind} value={f[key]} onCommit={(v) => (v !== null || optional) && setF({ ...f, [key]: v ?? undefined })} />
  );
  const request = () => {
    const { controller_gain, integral_time, derivative_time, closed_loop_time, ...rest } = f;
    return { ...rest, mode, rule, ...(rule === "manual" ? { controller_gain, integral_time, derivative_time } : {}), ...(rule === "simc" ? { closed_loop_time } : {}) };
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={() => void run(null, request())}
      inputs={<>
        <h3 className="text-xs font-medium text-subtle">{t("analysis.pid.process")}</h3>
        {field("gain", "number")}{field("time_constant", "time")}{field("second_time_constant", "time")}{field("dead_time", "time")}
        <h3 className={heading}>{t("analysis.pid.controller")}</h3>
        <Choice label={t("analysis.pid.mode")} value={mode} onChange={setMode} options={["P", "PI", "PID"].map((v) => ({ value: v, label: v }))} />
        <Choice label={t("analysis.pid.rule")} value={rule} onChange={setRule} options={RULES.map((v) => ({ value: v, label: t(`analysis.pid.rules.${v}`) }))} />
        {rule === "manual" && <>{field("controller_gain", "number")}{mode !== "P" && field("integral_time", "time")}{mode === "PID" && field("derivative_time", "time")}</>}
        {rule === "simc" && <>{field("closed_loop_time", "time", true)}<p className="-mt-1 text-xs text-subtle">{t("analysis.pid.closed_loop_help")}</p></>}
        <h3 className={heading}>{t("analysis.pid.test")}</h3>
        {field("setpoint_step", "number")}{field("load_step", "number")}{field("output_limit", "number", true)}{field("duration", "time", true)}
        <p className="text-xs text-subtle">{t("analysis.pid.optional_help")} {t("analysis.pid.help")}</p>
      </>}>
      {(r) => <Loop result={r} />}
    </ToolLayout>
  );
}

function Loop({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const units = useUnits();
  const { time, measured, setpoint, controller } = result.columns!;
  const figures = ([["controller_gain", "number", 3], ["integral_time", "time", 1], ["derivative_time", "time", 1], ["ultimate_gain", "number", 3],
    ["ultimate_period", "time", 1], ["gain_margin", "number", 2], ["phase_margin", "number", 0], ["overshoot", "fraction", 3],
    ["settling_time", "time", 1], ["offset", "number", 3], ["iae", "time", 2]] as const).filter(([key]) => result.values![key]);
  const xLabel = t("analysis.pid.time", { unit: units.unit("time") });
  const show = (v: number) => units.toDisplay("time", v);
  const line = (id: string, name: string, k: number, column: typeof time, dashed = false) =>
    ({ id, name: t(`analysis.pid.${name}`), color: `var(--opd-series-${k})`, points: pointsOf(time, column, show), dashed });
  return (
    <>
      <KeyFigures items={figures.map(([key, kind, digits]) => ({ label: t(`analysis.pid.${key}`), kind, value: result.values![key]!.value, digits }))} />
      <Card title={t("analysis.pid.response")}>
        <XYChart title={t("analysis.pid.response")} xLabel={xLabel} yLabel={t("analysis.pid.value")}
          lines={[line("measured", "measured", 1, measured), line("setpoint", "setpoint", 2, setpoint, true)]} />
      </Card>
      <Card title={t("analysis.pid.output")}>
        <XYChart title={t("analysis.pid.output")} xLabel={xLabel} yLabel={t("analysis.pid.value")} lines={[line("controller", "output", 3, controller)]} />
      </Card>
    </>
  );
}
