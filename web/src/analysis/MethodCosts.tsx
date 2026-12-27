import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import type { CostRequest, MethodCost, MethodSolution } from "@/thermo/methodSolve";
import { useUnits } from "@/units/UnitSetProvider";
import { Card } from "./shared";

/** Sizes, utilities and annual cost of each solution, all on one basis (T1420). */
export function MethodCosts({ doc, solutions }: { doc: Flowsheet; solutions: MethodSolution[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const [basis, setBasis] = useState<CostRequest>(() => ({ operating_hours: 8000, capital_charge: 0.2, cepci: doc.economics?.estimate_cepci ?? 397 }));
  const [answers, setAnswers] = useState<Record<string, MethodCost | string>>({});
  const keyOf = (s: MethodSolution) => `${JSON.stringify(basis)}|${s.input}`;
  const wanted = solutions.map(keyOf).join("\n");
  useEffect(() => {
    if (!client) return;
    let alive = true;
    void (async () => {
      for (const s of solutions) {
        const key = `${JSON.stringify(basis)}|${s.input}`;
        if (answers[key]) continue;
        const answer = await client.calculate("method_cost", { ...doc, thermo: s.thermo, results: { ...s.results, traces: undefined } }, basis).then((r) => r as unknown as MethodCost, String);
        if (!alive) return;
        setAnswers((old) => ({ ...old, [key]: answer }));
      }
    })();
    return () => { alive = false; };
    // `wanted` stands for the solutions and the basis; the answers themselves must not start it again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, wanted]);

  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_costs.${k}`, o);
  const name = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const number = (v: number, digits: number) => formatNumber(v, i18n.resolvedLanguage, digits);
  const found = solutions.map((s) => ({ s, cost: answers[keyOf(s)] }));
  const good = found.flatMap(({ s, cost }) => (cost && typeof cost !== "string" && cost.ok ? [{ s, cost }] : []));
  const failed = found.filter(({ cost }) => typeof cost === "string" || (cost && !cost.ok));
  const missing = [...new Set(good.flatMap(({ cost }) => cost.missing))];
  /** Every item of equipment and every duty that some method has; the same item of a unit is one row. */
  const items = [...new Map(good.flatMap(({ cost }) => cost.equipment.map((e) => [`${e.unit}|${e.equipment}`, e] as const))).entries()];
  const loads = [...new Map(good.flatMap(({ cost }) => cost.loads.map((l) => [l.id, l] as const))).entries()];
  const sizeUnit = (u: string) => u.replace(/2$/, "²").replace(/3$/, "³");
  const money = (v: number | undefined) => (v === undefined ? "–" : number(v, 0));
  const row = (key: string, label: string, cells: string[], strong = false) => (
    <tr key={key} className="border-b border-border last:border-b-0">
      <th scope="row" className={`px-2 py-1 text-left ${strong ? "font-medium" : "font-normal"}`}>{label}</th>
      {cells.map((c, k) => <td key={k} className={`num whitespace-nowrap px-2 py-1 text-right ${strong ? "font-medium" : ""}`}>{c}</td>)}
    </tr>
  );
  const head = (label: string) => <tr className="border-b border-border"><th scope="colgroup" colSpan={good.length + 1} className="px-2 pb-1 pt-3 text-left text-xs font-medium text-muted">{label}</th></tr>;
  const field = (key: keyof CostRequest, kind: string, label: string, scale = 1, highest = Infinity) => (
    <QuantityField label={label} name={kind} value={basis[key] * scale} onCommit={(v) => v !== null && v > 0 && v / scale <= highest && setBasis({ ...basis, [key]: v / scale })} />
  );
  return (
    <Card title={text("title")}>
      <div className="flex max-w-md flex-col gap-2">
        {field("operating_hours", "number", text("operating_hours"), 1, 8784)}
        {field("capital_charge", "percent", text("capital_charge"), 100)}
        {field("cepci", "number", t("analysis.costs.cepci"))}
      </div>
      {good.length + failed.length < solutions.length && <p role="status" className="text-sm text-muted">{t("run.running")}</p>}
      {failed.map(({ s, cost }) => (
        <div key={s.method} className="text-sm"><p>{name(s.method)}</p>{typeof cost === "string" ? <p role="alert" className="text-error">{cost}</p> : <IssueList issues={(cost as MethodCost).issues} />}</div>
      ))}
      {good.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted">
              <tr><td />{good.map(({ s }) => <th key={s.method} scope="col" className="px-2 py-1.5 text-right font-medium">{name(s.method)}</th>)}</tr>
            </thead>
            <tbody>
              {row("annual", text("annual"), good.map(({ cost }) => money(cost.totals.annual?.value)), true)}
              {row("capital", text("capital"), good.map(({ cost }) => money(cost.totals.capital?.value)))}
              {row("utilities", text("utilities"), good.map(({ cost }) => money(cost.totals.utilities?.value)))}
              {items.length > 0 && head(text("sizes"))}
              {items.map(([key, e]) => row(key, `${e.unit} · ${t(`analysis.costs.names.${e.equipment}`)} [${sizeUnit(e.size.unit)}]`, good.map(({ cost }) => {
                const own = cost.equipment.find((x) => `${x.unit}|${x.equipment}` === key);
                return own ? `${own.items > 1 ? `${own.items} × ` : ""}${number(own.size.value, 1)}` : "–";
              })))}
              {loads.length > 0 && head(`${text("loads")} [${units.unit("duty")}]`)}
              {loads.map(([key, l]) => row(key, `${l.unit} · ${t(`flowsheet.specs.${l.result}`)}`, good.map(({ cost }) => {
                const own = cost.loads.find((x) => x.id === key);
                return own ? `${number(units.toDisplay("duty", own.duty.value), units.digits("duty"))}${own.utility ? ` · ${t(`analysis.utilities.names.${own.utility}`)}` : ""}` : "–";
              })))}
            </tbody>
          </table>
        </div>
      )}
      {missing.length > 0 && <p className="border-l-2 border-accent pl-3 text-sm">{text("incomplete", { units: missing.join(", ") })}</p>}
      <p className="text-xs text-subtle">{text("help")}</p>
    </Card>
  );
}
