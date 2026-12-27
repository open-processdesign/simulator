import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import type { CostRequest, DecisionRow, MethodDecisions as Answer, MethodSolution } from "@/thermo/methodSolve";
import { useUnits } from "@/units/UnitSetProvider";
import { Card } from "./shared";

/** What changes with the property method and what does not, each against its threshold (T1421). */
export function MethodDecisions({ doc, solutions, basis }: { doc: Flowsheet; solutions: MethodSolution[]; basis: CostRequest }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const key = `${JSON.stringify(basis)}|${solutions.map((s) => s.input).join("|")}`;
  const [found, setFound] = useState<{ key: string; answer?: Answer; error?: string }>();
  useEffect(() => {
    if (!client) return;
    let alive = true;
    const answers = solutions.map((s) => ({ method: s.method, thermo: s.thermo, results: s.results ? { ...s.results, traces: undefined } : null }));
    client.calculate("method_decisions", { ...doc, results: undefined }, { answers, basis })
      .then((r) => alive && setFound({ key, answer: r as unknown as Answer }), (error: unknown) => alive && setFound({ key, error: String(error) }));
    return () => { alive = false; };
    // `key` stands for the solutions and the basis.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, key]);

  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_decisions.${k}`, o);
  const name = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const number = (v: number, digits: number) => formatNumber(v, i18n.resolvedLanguage, digits);
  const answer = found?.key === key ? found.answer : undefined;
  const label = (r: DecisionRow) => {
    const where = r.stream ?? r.unit;
    const what = r.quantity === "purity" ? `x ${doc.components.find((c) => c.id === r.component)?.name ?? r.component}`
      : r.quantity === "size" ? `${t(`analysis.costs.names.${r.name}`)} [${r.measure!.replace(/2$/, "²").replace(/3$/, "³")}]`
      : r.quantity === "duty" ? `${t(`flowsheet.specs.${r.name}`)} [${units.unit("duty")}]`
      : r.quantity === "stages" ? text(`names.${r.name}`) : text(`names.${r.quantity}`);
    return where ? `${where} · ${what}` : what;
  };
  const value = (r: DecisionRow, m: ThermoPackage) => {
    const v = r.values[m];
    if (v === null || v === undefined) return "–";
    if (typeof v === "string") return text(`phases.${v}`);
    return r.quantity === "purity" ? number(v, 4) : r.quantity === "size" ? number(v, 1)
      : r.quantity === "duty" ? number(units.toDisplay("duty", v), units.digits("duty")) : number(v, 0);
  };
  const limit = (r: DecisionRow) => r.quantity === "phase" ? text("limits.phase") : r.quantity === "purity" ? number(answer!.thresholds.purity, 3)
    : text(r.quantity === "stages" ? "limits.stages" : "limits.share", { value: number(100 * answer!.thresholds[r.quantity], 0) });
  const spread = (r: DecisionRow) => r.spread === null ? "–" : r.quantity === "purity" ? number(r.spread, 4) : r.quantity === "stages" ? number(r.spread, 0) : `${number(100 * r.spread, 1)} %`;
  const table = (rows: DecisionRow[], title: string) => (
    <div className="overflow-x-auto">
      <table aria-label={title} className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{[text("result"), ...answer!.methods.map(name), text("spread"), text("threshold")].map((h, k) => <th key={h} scope="col" className={`px-2 py-1.5 font-medium ${k ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.quantity}|${r.unit ?? r.stream}|${r.name}`} className="border-b border-border last:border-b-0">
              <th scope="row" className="px-2 py-1 text-left font-normal">{label(r)}</th>
              {[...answer!.methods.map((m) => value(r, m)), spread(r), limit(r)].map((c, k) => <td key={k} className="num whitespace-nowrap px-2 py-1 text-right">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  const changing = answer?.rows.filter((r) => r.changes) ?? [], steady = answer?.rows.filter((r) => !r.changes) ?? [];
  return (
    <Card title={text("title")}>
      {found?.key === key && found.error && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: found.error })}</p>}
      {found?.key !== key && <p role="status" className="text-sm text-muted">{t("run.running")}</p>}
      {answer && !answer.ok && <IssueList issues={answer.issues} />}
      {answer?.ok && (
        <>
          {answer.unsolved.length > 0 && <p className="border-l-2 border-accent pl-3 text-sm">{text("unsolved", { names: answer.unsolved.map(name).join(", ") })}</p>}
          <p className="text-sm font-medium">{changing.length ? text("changing", { count: changing.length, total: answer.rows.length }) : text("nothing", { total: answer.rows.length })}</p>
          {changing.length > 0 && table(changing, text("changing_title"))}
          {steady.length > 0 && (
            <details>
              <summary className="cursor-pointer text-sm">{text("steady", { count: steady.length })}</summary>
              <div className="mt-1.5">{table(steady, text("steady", { count: steady.length }))}</div>
            </details>
          )}
          <p className="text-xs text-subtle">{text("help")}</p>
        </>
      )}
    </Card>
  );
}
