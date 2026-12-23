import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { calculateEconomics } from "@/results/economics";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Grid, useShow } from "./CostTools";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

type Values = Record<string, number | undefined>;
const MONEY = ["fixed_capital", "land", "working_capital", "annual_revenue", "variable_opex", "fixed_opex"] as const;
const REQUIRED = ["fixed_capital", "annual_revenue", "operating_years", "discount_rate"] as const;
const MILLION = 1e6;

/** Yearly cash flows of the project from construction to closing (T241, T242). */
export function CashFlow() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("cash_flow");
  const saved = doc.economics ?? {};
  const currency = /^[A-Z]{3}$/.test(saved.currency ?? "") ? saved.currency! : "USD";
  const [values, setValues] = useState<Values>(() => ({
    fixed_capital: calculateEconomics(saved)?.total_capex, annual_revenue: saved.annual_revenue, fixed_opex: saved.annual_opex,
    operating_years: saved.operating_years ?? 20, discount_rate: saved.discount_rate ?? 0.1 }));
  const [building, setBuilding] = useState("1");
  const [starting, setStarting] = useState("0");
  const [shares, setShares] = useState<Values>({});
  const [ramp, setRamp] = useState<Values>({});
  const m = Number(building), s = Number(starting);

  // The last construction year takes what the others leave.
  const early = Array.from({ length: m - 1 }, (_, k) => shares[k] ?? Number((1 / m).toFixed(2)));
  const construction = [...early, 1 - early.reduce((a, b) => a + b, 0)];
  const production = Array.from({ length: s }, (_, k) => ramp[k] ?? Number(((k + 1) / (s + 1)).toFixed(2)));
  const years = values.operating_years;
  const blocked = REQUIRED.some((k) => values[k] === undefined) ? t("analysis.cash_flow.need_inputs")
    : construction[m - 1] < -1e-9 ? t("analysis.cash_flow.bad_shares")
    : !Number.isInteger(years) || years! < Math.max(1, s) ? t("analysis.cash_flow.bad_years") : undefined;
  const field = (key: string, kind: string, label: string, scale = 1) => (
    <QuantityField key={key} label={label} name={kind} value={values[key] === undefined ? undefined : values[key] / scale}
      onCommit={(v) => setValues({ ...values, [key]: v === null ? undefined : v * scale })} />
  );
  const count = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, k) => ({ value: String(from + k), label: String(from + k) }));
  const calculate = () => void run(doc, { currency, construction: construction.map((v) => Math.max(v, 0)), production,
    ...Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined)) });

  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={calculate}
      inputs={<>
        {MONEY.map((key) => field(key, "number", t(`analysis.cash_flow.${key}`), MILLION))}
        <p className="text-xs text-subtle">{t("analysis.cash_flow.money_help", { currency })}</p>
        {field("operating_years", "number", t("economics.operating_years"))}
        {field("discount_rate", "fraction", t("economics.discount_rate"))}
        <Choice label={t("analysis.cash_flow.construction_years")} value={building} onChange={setBuilding} options={count(1, 6)} />
        {early.map((v, k) => (
          <QuantityField key={k} label={t("analysis.cash_flow.share", { year: k })} name="fraction" value={v} onCommit={(x) => setShares({ ...shares, [k]: x ?? undefined })} />
        ))}
        {m > 1 && <p className="-mt-1 text-xs text-subtle">{t("analysis.cash_flow.share_help", { year: m - 1 })}</p>}
        <Choice label={t("analysis.cash_flow.ramp_years")} value={starting} onChange={setStarting} options={count(0, 5)} />
        {production.map((v, k) => (
          <QuantityField key={k} label={t("analysis.cash_flow.ramp", { year: m + k })} name="fraction" value={v} onCommit={(x) => setRamp({ ...ramp, [k]: x ?? undefined })} />
        ))}
        <p className="text-xs text-subtle">{t("analysis.cash_flow.help")}</p>
      </>}>
      {(result) => <Years result={result} />}
    </ToolLayout>
  );
}

function Years({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const show = useShow();
  const measures = Object.entries(result.measures!), missing = measures.filter(([, m]) => m.value === null);
  const million = t("analysis.cash_flow.millions", { currency: result.currency });
  const years = result.years!, last = years[years.length - 1];
  const title = t("analysis.cash_flow.chart");
  // The highest total debt is the deepest point of the undiscounted curve.
  const exposure = Math.min(0, ...years.map((y) => y.cumulative_cash_flow));
  const line = (key: "cumulative_cash_flow" | "cumulative_discounted_cash_flow", color: number, dashed = false) => ({
    id: key, name: t(`analysis.cash_flow.${key}`), color: `var(--opd-series-${color})`, dashed, points: years.map((y): [number, number] => [y.year, y[key] / MILLION]) });
  return (
    <>
      <KeyFigures items={[
        { label: t("economics.npv"), value: last.cumulative_discounted_cash_flow },
        { label: t("analysis.cash_flow.total"), value: last.cumulative_cash_flow },
        { label: t("analysis.cash_flow.exposure"), value: exposure },
      ].map(({ label, value }) => ({ label: `${label} [${million}]`, value: value / MILLION, kind: "number", digits: 2 }) as { label: string; value: number | null; kind: string; digits: number }).concat(measures.map(([key, m]) => ({
        label: t(`analysis.cash_flow.${key}`), value: m.value === null ? null : m.value * (m.unit === "1" ? 100 : 1), kind: "number", digits: 1 })))} />
      {missing.length > 0 && <p className="text-sm text-muted">{missing.map(([key, m]) => `${t(`analysis.cash_flow.${key}`)}: ${t(`analysis.cash_flow.status.${m.status}`)}`).join(" ")}</p>}
      <Card title={title}>
        <XYChart title={title} xLabel={t("analysis.cash_flow.year")} yLabel={million}
          lines={[line("cumulative_cash_flow", 1), line("cumulative_discounted_cash_flow", 2),
            { id: "zero", name: t("analysis.cash_flow.zero"), color: "var(--opd-text-muted)", dashed: true, points: [[0, 0], [last.year, 0]] }]} />
      </Card>
      <Card title={t("analysis.cash_flow.table", { unit: million })}>
        <Grid headers={[t("analysis.cash_flow.year"), t("analysis.cash_flow.phase"), t("analysis.cash_flow.revenue"), t("analysis.cash_flow.costs"), t("analysis.cash_flow.investment"), t("analysis.cash_flow.net_cash_flow"),
          t("analysis.cash_flow.discounted_cash_flow"), t("analysis.cash_flow.cumulative_discounted_cash_flow")]}
          rows={years.map((y) => ({ key: String(y.year), cells: [y.year, t(`analysis.cash_flow.${y.phase}`),
            ...[y.revenue, y.variable_opex + y.fixed_opex, y.fixed_capital + y.land + y.working_capital, y.net_cash_flow, y.discounted_cash_flow, y.cumulative_discounted_cash_flow]
              .map((v) => (v ? show("number", v / MILLION, 3) : "–"))] }))} />
        <p className="text-xs text-subtle">{t("analysis.cash_flow.table_help")}</p>
      </Card>
    </>
  );
}
