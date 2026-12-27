import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { ASK, useAnswers, type CostRequest, type DecisionRow, type MethodDecisions as Answer, type MethodSolution } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import { useUnits } from "@/units/UnitSetProvider";
import { Card } from "./shared";

/** What changes with the property method and what does not, each against its threshold (T1421). */
export function MethodDecisions({ doc, solutions, basis }: { doc: Flowsheet; solutions: MethodSolution[]; basis: CostRequest }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const [found] = useAnswers<Answer>(client, [ASK.decisions(doc, solutions, basis)]);

  const text = (k: string, o: Record<string, unknown> = {}) => t(`method_decisions.${k}`, o);
  const { method: name, decisions } = methodTexts(t, units, i18n.resolvedLanguage, doc);
  const answer = typeof found === "string" ? undefined : found;
  const table = (rows: DecisionRow[], title: string) => (
    <div className="overflow-x-auto">
      <table aria-label={title} className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{decisions.head(answer!).map((h, k) => <th key={h} scope="col" className={`px-2 py-1.5 font-medium ${k ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.quantity}|${r.unit ?? r.stream}|${r.name}`} className="border-b border-border last:border-b-0">
              <th scope="row" className="px-2 py-1 text-left font-normal">{decisions.label(r)}</th>
              {[...answer!.methods.map((m) => decisions.value(r, m)), decisions.spread(r), decisions.limit(r, answer!)].map((c, k) => <td key={k} className="num whitespace-nowrap px-2 py-1 text-right">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  const changing = answer?.rows.filter((r) => r.changes) ?? [], steady = answer?.rows.filter((r) => !r.changes) ?? [];
  return (
    <Card title={text("title")}>
      {typeof found === "string" && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: found })}</p>}
      {!found && <p role="status" className="text-sm text-muted">{t("run.running")}</p>}
      {answer && !answer.ok && <IssueList issues={answer.issues} />}
      {answer?.ok && (
        <>
          {answer.unsolved.length > 0 && <p className="border-l-2 border-accent pl-3 text-sm">{text("unsolved", { names: answer.unsolved.map(name).join(", ") })}</p>}
          <p className="text-sm font-medium">{decisions.summary(answer)}</p>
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
