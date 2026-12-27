import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { ASK, useAnswers, type MethodAccuracy as Answer, type MethodSolution } from "@/thermo/methodSolve";
import { methodTexts } from "@/thermo/methodTexts";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid } from "./CostTools";
import { Card } from "./shared";
import { MEASURED } from "./validationCases";

/** Errors of every method at published measurements that cover an equilibrium of the flowsheet (T1422). */
export function MethodAccuracy({ doc, solutions }: { doc: Flowsheet; solutions: MethodSolution[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const { client } = useEngine();
  const [answer] = useAnswers<Answer>(client, [ASK.accuracy(doc, solutions, MEASURED)]);
  const text = (k: string) => t(`method_accuracy.${k}`);
  const { accuracy } = methodTexts(t, units, i18n.resolvedLanguage, doc);
  return (
    <Card title={text("title")}>
      {!answer && <p role="status" className="text-sm text-muted">{t("run.running")}</p>}
      {typeof answer === "string" && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: answer })}</p>}
      {typeof answer === "object" && (!answer.ok ? <IssueList issues={answer.issues} /> : !answer.cases.length ? <p className="max-w-prose text-sm">{text("none")}</p> : (
        <>
          {answer.cases.map((c) => (
            <article key={c.case} aria-label={accuracy.title(c)} className="flex flex-col gap-1.5">
              <h3 className="text-sm font-semibold">{accuracy.title(c)}</h3>
              <p className="text-xs text-subtle">{c.source.url ? <a href={c.source.url} target="_blank" rel="noreferrer" className="underline">{c.source.text}</a> : c.source.text}</p>
              <p className="text-sm">{accuracy.where(c)}</p>
              {c.differences.length > 0 && <ul className="list-disc pl-5 text-sm text-warn-text">{accuracy.outside(c).map((line) => <li key={line}>{line}</li>)}</ul>}
              <Grid headers={accuracy.head(c)} rows={c.methods.map((m) => ({ key: m.method, cells: accuracy.row(c, m) }))} />
              {accuracy.orders(c).map((line) => <p key={line} className="text-sm">{line}</p>)}
            </article>
          ))}
          <p className="text-xs text-subtle">{text("help")}</p>
        </>
      ))}
    </Card>
  );
}
