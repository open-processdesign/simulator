import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { ASK, useAnswers, type CostRequest, type MethodCost, type MethodSolution } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import { useUnits } from "@/units/UnitSetProvider";
import { Card } from "./shared";

/** Sizes, utilities and annual cost of each solution, all on one basis (T1420). */
export function MethodCosts({ doc, solutions, basis, setBasis }: { doc: Flowsheet; solutions: MethodSolution[]; basis: CostRequest; setBasis: (basis: CostRequest) => void }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const answers = useAnswers<MethodCost>(client, solutions.map((s) => ASK.cost(doc, s, basis)));

  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_costs.${k}`, o);
  const { method: name, costs } = methodTexts(t, units, i18n.resolvedLanguage, doc);
  const found = solutions.map((s, k) => ({ s, cost: answers[k] }));
  const good = found.flatMap(({ s, cost }) => (cost && typeof cost !== "string" && cost.ok ? [{ s, cost }] : []));
  const failed = found.filter(({ cost }) => typeof cost === "string" || (cost && !cost.ok));
  const missing = [...new Set(good.flatMap(({ cost }) => cost.missing))];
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
              {costs(good.map(({ cost }) => cost)).map((l) => l.cells ? (
                <tr key={l.key} className="border-b border-border last:border-b-0">
                  <th scope="row" className={`px-2 py-1 text-left ${l.strong ? "font-medium" : "font-normal"}`}>{l.label}</th>
                  {l.cells.map((c, k) => <td key={k} className={`num whitespace-nowrap px-2 py-1 text-right ${l.strong ? "font-medium" : ""}`}>{c}</td>)}
                </tr>
              ) : <tr key={l.key} className="border-b border-border"><th scope="colgroup" colSpan={good.length + 1} className="px-2 pb-1 pt-3 text-left text-xs font-medium text-muted">{l.label}</th></tr>)}
            </tbody>
          </table>
        </div>
      )}
      {missing.length > 0 && <p className="border-l-2 border-accent pl-3 text-sm">{text("incomplete", { units: missing.join(", ") })}</p>}
      <p className="text-xs text-subtle">{text("help")}</p>
    </Card>
  );
}
