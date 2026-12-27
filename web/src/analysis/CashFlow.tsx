import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { calculateEconomics } from "@/results/economics";
import { CalculationSteps } from "@/results/TraceView";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Grid, keyFigure, useShow } from "./CostTools";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

type Values = Record<string, number | undefined>;
const MONEY = ["fixed_capital", "land", "working_capital", "annual_revenue", "variable_opex", "fixed_opex"] as const;
const REQUIRED = ["fixed_capital", "annual_revenue", "operating_years", "discount_rate"] as const;
const MILLION = 1e6;
const METHODS = ["straight_line", "declining_balance", "sum_of_years", "macrs"] as const;
const LOSSES = ["carry_forward", "immediate", "none"] as const;
const MACRS = [3, 5, 7, 10, 15, 20];

/** Yearly cash flows of the project from construction to closing (T241, T242), with taxes,
 * depreciation and a loan (T243, T244) and the minimum selling price for a target return (T248). */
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
  const [taxed, setTaxed] = useState("no");
  const [tax, setTax] = useState<Values>({ tax_rate: 0.25, life: 10 });
  const [method, setMethod] = useState<string>("straight_line");
  const [losses, setLosses] = useState<string>("carry_forward");
  const [repayment, setRepayment] = useState("annuity");
  const [pricing, setPricing] = useState("no");
  const [price, setPrice] = useState<Values>({});
  const [unit, setUnit] = useState("kg");
  const [view, setView] = useState("before_tax");

  // The last construction year takes what the others leave.
  const early = Array.from({ length: m - 1 }, (_, k) => shares[k] ?? Number((1 / m).toFixed(2)));
  const construction = [...early, 1 - early.reduce((a, b) => a + b, 0)];
  const production = Array.from({ length: s }, (_, k) => ramp[k] ?? Number(((k + 1) / (s + 1)).toFixed(2)));
  const years = values.operating_years;
  const blocked = REQUIRED.some((k) => values[k] === undefined) ? t("analysis.cash_flow.need_inputs")
    : construction[m - 1] < -1e-9 ? t("analysis.cash_flow.bad_shares")
    : !Number.isInteger(years) || years! < Math.max(1, s) ? t("analysis.cash_flow.bad_years")
    : taxed === "yes" && (tax.tax_rate === undefined || tax.life === undefined) ? t("analysis.cash_flow.need_tax")
    : taxed === "yes" && tax.debt_share && (tax.interest_rate === undefined || tax.term === undefined) ? t("analysis.cash_flow.need_loan")
    : pricing === "yes" && (price.quantity === undefined || price.target_rate === undefined) ? t("analysis.cash_flow.need_price") : undefined;
  const taxField = (key: string, kind: string, label: string, scale = 1) => (
    <QuantityField key={key} label={label} name={kind} value={tax[key] === undefined ? undefined : tax[key] / scale}
      onCommit={(v) => setTax({ ...tax, [key]: v === null ? undefined : v * scale })} />
  );
  const priceField = (key: string, kind: string, label: string, scale = 1) => (
    <QuantityField key={key} label={label} name={kind} value={price[key] === undefined ? undefined : price[key] / scale}
      onCommit={(v) => setPrice({ ...price, [key]: v === null ? undefined : v * scale })} />
  );
  const taxes = () => {
    const depreciation: Values & { method?: string } = { life: tax.life };
    if (method !== "straight_line") Object.assign(depreciation, { method });
    if (method !== "macrs" && tax.residual_value) depreciation.residual_value = tax.residual_value;
    if (method === "declining_balance" && tax.factor !== undefined) depreciation.factor = tax.factor;
    return { tax_rate: tax.tax_rate, losses, depreciation,
      ...(tax.debt_share ? { financing: { debt_share: tax.debt_share, interest_rate: tax.interest_rate, term: tax.term, repayment } } : {}),
      ...(tax.equity_discount_rate !== undefined ? { equity_discount_rate: tax.equity_discount_rate } : {}) };
  };
  const selling = () => ({ quantity: price.quantity, quantity_unit: unit, target_rate: price.target_rate,
    ...(price.byproduct_revenue ? { byproduct_revenue: price.byproduct_revenue } : {}),
    view: taxed === "yes" ? view : "before_tax" });
  const options = (keys: readonly string[], group: string) => keys.map((k) => ({ value: k, label: t(`analysis.cash_flow.${group}.${k}`) }));
  const yesNo = [{ value: "no", label: t("analysis.cash_flow.off") }, { value: "yes", label: t("analysis.cash_flow.on") }];
  const field = (key: string, kind: string, label: string, scale = 1) => (
    <QuantityField key={key} label={label} name={kind} value={values[key] === undefined ? undefined : values[key] / scale}
      onCommit={(v) => setValues({ ...values, [key]: v === null ? undefined : v * scale })} />
  );
  const count = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, k) => ({ value: String(from + k), label: String(from + k) }));
  const calculate = () => void run(doc, { currency, construction: construction.map((v) => Math.max(v, 0)), production,
    ...Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined)),
    ...(taxed === "yes" ? { taxes: taxes() } : {}), ...(pricing === "yes" ? { selling_price: selling() } : {}) });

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
        <Choice label={t("analysis.cash_flow.taxes")} value={taxed} onChange={setTaxed} options={yesNo} />
        {taxed === "yes" && <>
          {taxField("tax_rate", "fraction", t("analysis.cash_flow.tax_rate"))}
          <Choice label={t("analysis.cash_flow.losses_label")} value={losses} onChange={setLosses} options={options(LOSSES, "losses")} />
          <Choice label={t("analysis.cash_flow.method_label")} value={method} options={options(METHODS, "methods")}
            onChange={(v) => { setMethod(v); if (v === "macrs" && !MACRS.includes(tax.life ?? 0)) setTax({ ...tax, life: 7 }); }} />
          {method === "macrs"
            ? <Choice label={t("analysis.cash_flow.life")} value={String(tax.life)} onChange={(v) => setTax({ ...tax, life: Number(v) })}
                options={MACRS.map((n) => ({ value: String(n), label: String(n) }))} />
            : taxField("life", "number", t("analysis.cash_flow.life"))}
          {method !== "macrs" && taxField("residual_value", "number", t("analysis.cash_flow.residual_value"), MILLION)}
          {method === "declining_balance" && taxField("factor", "number", t("analysis.cash_flow.factor"))}
          <p className="text-xs text-subtle">{t("analysis.cash_flow.tax_help")}</p>
          {taxField("debt_share", "fraction", t("analysis.cash_flow.debt_share"))}
          {!!tax.debt_share && <>
            {taxField("interest_rate", "fraction", t("analysis.cash_flow.interest_rate"))}
            {taxField("term", "number", t("analysis.cash_flow.term"))}
            <Choice label={t("analysis.cash_flow.repayment_label")} value={repayment} onChange={setRepayment} options={options(["annuity", "equal_principal"], "repayment")} />
          </>}
          {taxField("equity_discount_rate", "fraction", t("analysis.cash_flow.equity_discount_rate"))}
          <p className="text-xs text-subtle">{t("analysis.cash_flow.loan_help")}</p>
        </>}
        <Choice label={t("analysis.cash_flow.selling_price")} value={pricing} onChange={setPricing} options={yesNo} />
        {pricing === "yes" && <>
          {priceField("quantity", "number", t("analysis.cash_flow.quantity"))}
          <Choice label={t("analysis.cash_flow.quantity_unit")} value={unit} onChange={setUnit} options={["kg", "t", "m3", "MWh"].map((u) => ({ value: u, label: u }))} />
          {priceField("byproduct_revenue", "number", t("analysis.cash_flow.byproduct_revenue"), MILLION)}
          {priceField("target_rate", "fraction", t("analysis.cash_flow.target_rate"))}
          {taxed === "yes" && <Choice label={t("analysis.cash_flow.view_label")} value={view} onChange={setView} options={options(["before_tax", "project", "equity"], "views")} />}
          <p className="text-xs text-subtle">{t("analysis.cash_flow.price_help")}</p>
        </>}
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
        ...([["npv", t("economics.npv"), last.cumulative_discounted_cash_flow], ["net_cash_flow", t("analysis.cash_flow.total"), last.cumulative_cash_flow],
          ["exposure", t("analysis.cash_flow.exposure"), exposure]] as const).map(([key, label, value]) => (
          { ...keyFigure(key, label, value, t("trace.names.npv"), result.traces?.npv), label: `${label} [${million}]`, value: value / MILLION, kind: "number", digits: 2 })),
        ...measures.map(([key, { value, unit }]) => {
          const label = t(`analysis.cash_flow.${key}`), kind = { label, kind: "number", digits: 1 };
          return value === null ? { ...kind, value } : { ...keyFigure(key, label, value, label, result.traces?.[key]), ...kind, value: value * (unit === "1" ? 100 : 1) };
        })]} />
      {missing.length > 0 && <p className="text-sm text-muted">{missing.map(([key, m]) => `${t(`analysis.cash_flow.${key}`)}: ${t(`analysis.cash_flow.status.${m.status}`)}`).join(" ")}</p>}
      <Card title={title}>
        <XYChart title={title} xLabel={t("analysis.cash_flow.year")} yLabel={million}
          lines={[line("cumulative_cash_flow", 1), line("cumulative_discounted_cash_flow", 2),
            { id: "zero", name: t("analysis.cash_flow.zero"), color: "var(--opd-text-muted)", dashed: true, points: [[0, 0], [last.year, 0]] }]} />
      </Card>
      {result.minimum_price && <MinimumPrice result={result} />}
      {result.after_tax && <AfterTax result={result} />}
      <Card title={t("analysis.cash_flow.table", { unit: million })}>
        <Grid headers={[t("analysis.cash_flow.year"), t("analysis.cash_flow.phase"), t("analysis.cash_flow.revenue"), t("analysis.cash_flow.costs"), t("analysis.cash_flow.investment"), t("analysis.cash_flow.net_cash_flow"),
          t("analysis.cash_flow.discounted_cash_flow"), t("analysis.cash_flow.cumulative_discounted_cash_flow")]}
          rows={years.map((y) => ({ key: String(y.year), cells: [y.year, t(`analysis.cash_flow.${y.phase}`),
            ...[y.revenue, y.variable_opex + y.fixed_opex, y.fixed_capital + y.land + y.working_capital, y.net_cash_flow, y.discounted_cash_flow, y.cumulative_discounted_cash_flow]
              .map((v) => (v ? show("number", v / MILLION, 3) : "–"))] }))} />
        <p className="text-xs text-subtle">{t("analysis.cash_flow.table_help")}</p>
      </Card>
      <CalculationSteps traces={result.traces} label={(id) => t(`trace.names.${id}`)} />
    </>
  );
}

function MinimumPrice({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const { price, annual_revenue } = result.minimum_price!;
  return (
    <Card title={t("analysis.cash_flow.price_title")}>
      {price.value === null
        ? <p className="text-sm text-muted">{t(`analysis.cash_flow.status.${price.status}`)}</p>
        : <KeyFigures items={[
            { label: `${t("analysis.cash_flow.price")} [${price.unit}]`, value: price.value, kind: "number", digits: 4 },
            { label: `${t("analysis.cash_flow.price_revenue")} [${t("analysis.cash_flow.millions", { currency: result.currency })}]`,
              value: annual_revenue ? annual_revenue.value / MILLION : null, kind: "number", digits: 3 },
          ]} />}
    </Card>
  );
}

function AfterTax({ result }: { result: AnalysisResult }) {
  const { t } = useTranslation();
  const show = useShow();
  const { years, project, equity } = result.after_tax!;
  const million = t("analysis.cash_flow.millions", { currency: result.currency });
  const amount = (text: string, name: string, view: "project" | "equity", value: number) => {
    const label = t(`analysis.cash_flow.${text}`);
    return { ...keyFigure(name, label, value, t(`trace.names.${view}_npv`), result.traces?.[`${view}_npv`]), label: `${label} [${million}]`, value: value / MILLION, kind: "number", digits: 2 };
  };
  const rate = (text: string, value: number | null) => {
    const label = t(`analysis.cash_flow.${text}`), shown = { label, value: value === null ? null : value * 100, kind: "number", digits: 1 };
    return value === null ? shown : { ...keyFigure("irr", label, value, label), ...shown };
  };
  const loan = years.some((y) => y.drawdown || y.interest || y.principal);
  const cell = (v: number) => (v ? show("number", v / MILLION, 3) : "–");
  return (
    <Card title={t("analysis.cash_flow.after_tax_title")}>
      <KeyFigures items={[
        amount("project_npv", "npv", "project", project.npv.value),
        rate("project_irr", project.irr.value),
        amount("total_tax", "total_tax", "project", project.total_tax.value),
        ...(loan ? [amount("equity_npv", "npv", "equity", equity.npv.value), rate("equity_irr", equity.irr.value)] : []),
      ]} />
      {[project.irr, ...(loan ? [equity.irr] : [])].some((m) => m.value === null) && (
        <p className="text-sm text-muted">{t("analysis.cash_flow.irr")}: {t(`analysis.cash_flow.status.${(project.irr.value === null ? project.irr : equity.irr).status}`)}</p>)}
      <div role="region" aria-label={t("analysis.cash_flow.after_tax_table", { unit: million })}>
        <Grid headers={[t("analysis.cash_flow.year"), t("analysis.cash_flow.phase"), t("analysis.cash_flow.depreciation"), t("analysis.cash_flow.taxable_income"),
          t("analysis.cash_flow.tax"), t("analysis.cash_flow.project_cash_flow"),
          ...(loan ? [t("analysis.cash_flow.interest"), t("analysis.cash_flow.principal"), t("analysis.cash_flow.loan_balance"), t("analysis.cash_flow.equity_cash_flow")] : [])]}
          rows={years.map((y) => ({ key: String(y.year), cells: [y.year, t(`analysis.cash_flow.${y.phase}`),
            ...[y.depreciation, y.project_taxable_income, y.project_tax, y.project_cash_flow,
              ...(loan ? [y.interest, y.principal, y.loan_balance, y.equity_cash_flow] : [])].map(cell)] }))} />
      </div>
      <p className="text-xs text-subtle">{t("analysis.cash_flow.after_tax_help")}</p>
    </Card>
  );
}
