import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation, ValueTable } from "./shared";

const FIELDS: Record<string, [string, number]> = {
  mass_flow: ["mass_flow", 6.3], temperature: ["temperature", 299.85], solute_fraction: ["fraction", 0.1], product_fraction: ["fraction", 0.5],
  steam_pressure: ["pressure", 205500], last_pressure: ["pressure", 13400]};

/** Single- and multiple-effect evaporator; starts with a sugar solution in three effects. */
export function EvaporatorTool() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("evaporator");
  const [arrangement, setArrangement] = useState("forward");
  const [f, setF] = useState(() => Object.fromEntries(Object.entries(FIELDS).map(([k, [, v]]) => [k, v])));
  const [U, setU] = useState([3123, 1987, 1136]);
  const [rise, setRise] = useState([1.78, 6.22]);
  const [cp, setCp] = useState([4190, -2350]);
  const pair = (values: number[], set: (v: number[]) => void, key: string, labels: string[]) => labels.map((label, k) => (
    <label key={label} className="flex items-center justify-between gap-2 text-sm text-muted">{t(`analysis.evaporator.${key}`)} · {label}
      <input type="number" step="any" value={values[k]} onChange={(e) => Number.isFinite(e.target.valueAsNumber) && set(values.map((v, j) => (j === k ? e.target.valueAsNumber : v)))}
        className="num h-7 w-40 rounded-sm border border-border-strong bg-surface px-2 text-right text-sm text-text" />
    </label>
  ));
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => void run(doc, {
        arrangement, feed: { mass_flow: f.mass_flow, temperature: f.temperature, solute_fraction: f.solute_fraction },
        product_fraction: f.product_fraction, steam_pressure: f.steam_pressure, last_pressure: f.last_pressure,
        heat_transfer_coefficients: U, heat_capacity: cp, boiling_point_rise: rise })}
      inputs={<>
        <Choice label={t("analysis.evaporator.arrangement")} value={arrangement} onChange={setArrangement}
          options={["forward", "backward"].map((v) => ({ value: v, label: t(`analysis.evaporator.${v}`) }))} />
        <Choice label={t("analysis.evaporator.effects")} value={String(U.length)}
          onChange={(n) => setU(Array.from({ length: Number(n) }, (_, k) => U[k] ?? U[U.length - 1]))}
          options={[1, 2, 3, 4, 5, 6].map((n) => ({ value: String(n), label: String(n) }))} />
        {Object.entries(FIELDS).map(([key, [kind]]) => (
          <QuantityField key={key} label={t(`analysis.evaporator.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
        ))}
        {U.map((u, k) => (
          <QuantityField key={k} label={t("analysis.evaporator.coefficient", { n: k + 1 })} name="htc" value={u}
            onCommit={(v) => v && setU(U.map((old, j) => (j === k ? v : old)))} />
        ))}
        <details className="text-sm">
          <summary className="cursor-pointer text-muted">{t("analysis.evaporator.solution")}</summary>
          <div className="mt-2 flex flex-col gap-2">
            {pair(cp, setCp, "heat_capacity", ["a", "b"])}
            {pair(rise, setRise, "rise", ["a", "b"])}
            <p className="text-xs text-subtle">{t("analysis.evaporator.solution_help")}</p>
          </div>
        </details>
      </>}>
      {(result) => <Effects result={result} />}
    </ToolLayout>
  );
}

function Effects({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const v = result.values!;
  const columns: [string, string, number?][] = [["temperature", "temperature", 1], ["pressure", "pressure"], ["evaporation", "mass_flow"],
    ["liquid", "mass_flow"], ["fraction", "fraction", 3], ["driving_force", "temperature_difference", 1], ["duty", "power"]];
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.evaporator.area"), kind: "area", value: v.area.value, digits: 1 },
        { label: t("analysis.evaporator.steam"), kind: "mass_flow", value: v.steam.value },
        { label: t("analysis.evaporator.economy"), kind: "number", value: v.steam_economy.value },
        { label: t("analysis.evaporator.evaporated"), kind: "mass_flow", value: v.evaporation.value }]} />
      <Card title={t("analysis.evaporator.table")}>
        <ValueTable columns={[{ label: t("analysis.evaporator.effect"), kind: "number", digits: 0 },
          ...columns.map(([key, kind, digits]) => ({ label: t(`analysis.evaporator.columns.${key}`), kind, digits }))]}
          rows={result.effects!.map((e) => [e.effect as number, ...columns.map(([key]) => (e[key] as { value: number }).value)])} />
      </Card>
    </>
  );
}
