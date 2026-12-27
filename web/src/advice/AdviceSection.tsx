import { Calculator, CircleCheck, CircleMinus, EyeOff, Workflow } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { IssueList } from "@/results/IssueList";
import { useDocuments } from "@/state/Documents";
import type { RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";
import { useAdvice } from "./load";
import type { Advice, Rule, Tried } from "./types";
import { adviceWords, HELPS, sorted } from "./words";

/** What the rules say about a solution and what each change brings once it is calculated (T1430). */
export function AdviceSection({ doc, results }: { doc: Flowsheet; results: RunResults }) {
  const { t } = useTranslation();
  const { hiddenRules } = useWorkspace();
  const { book, ready, calculate } = useAdvice(doc, results);
  if (book.error) return <p role="alert" className="text-sm text-error">{t("advice.failed", { error: book.error })}</p>;
  if (!book.found) return <p role="status" className="text-sm text-muted">{t("advice.loading")}</p>;
  const { calculated, open, hidden } = sorted(book.found, book.tried, hiddenRules);
  const rules = new Map(book.found.rules.map((r) => [r.id, r]));
  const list = (title: string, items: Advice[]) => (
    <ul aria-label={title} className="flex flex-col gap-3">
      {items.map((a) => <AdviceCard key={a.id} doc={doc} advice={a} rule={rules.get(a.rule)!} tried={book.tried[a.id]} error={book.failed[a.id]}
        running={book.running === a.id} disabled={!ready || !!book.running} calculate={() => calculate(a)} />)}
    </ul>
  );
  return (
    <>
      {calculated.length + open.length === 0 && <p className="text-sm">{t("advice.none")}</p>}
      {calculated.length > 0 && <section className="flex flex-col gap-2"><h2 className="text-base font-semibold">{t("advice.calculated")}</h2>{list(t("advice.calculated"), calculated)}</section>}
      {open.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-base font-semibold">{t("advice.open")}</h2>
          <p className="max-w-3xl text-sm text-muted">{t("advice.open_help")}</p>
          {list(t("advice.open"), open)}
        </section>
      )}
      {hidden.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted">{t("advice.hidden")} ({hidden.length})</summary>
          <ul className="mt-2 flex flex-col gap-1.5">
            {hidden.map((r) => <HiddenRule key={r.id} rule={r} show={() => setWorkspace({ hiddenRules: hiddenRules.filter((id) => id !== r.id) })} />)}
          </ul>
        </details>
      )}
    </>
  );
}

function useWords() {
  const { t, i18n } = useTranslation();
  return adviceWords(t, useUnits(), i18n.resolvedLanguage);
}

function HiddenRule({ rule, show }: { rule: Rule; show: () => void }) {
  const { t } = useTranslation();
  const { own } = useWords();
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3 border-b border-border pb-1.5">
      <span className="max-w-3xl">{own(rule.reason)}</span>
      <Button type="button" size="sm" variant="ghost" onClick={show}>{t("advice.show")}</Button>
    </li>
  );
}

function AdviceCard({ doc, advice, rule, tried, error, running, disabled, calculate }: {
  doc: Flowsheet; advice: Advice; rule: Rule; tried?: Tried; error?: string; running: boolean; disabled: boolean; calculate: () => void;
}) {
  const { t } = useTranslation();
  const { hiddenRules } = useWorkspace();
  const { words, own } = useWords();
  const { title, found, change, estimate } = words(advice, rule);
  return (
    <li>
      <article aria-label={title} className="flex flex-col gap-2 rounded-md border border-border bg-surface p-4 text-sm">
        <h3 className="font-semibold">{title}</h3>
        <p className="max-w-3xl">{found} <span className="text-muted">{own(rule.reason)}</span></p>
        <p className="max-w-3xl"><span className="text-muted">{t("advice.proposal")}: </span>{change}</p>
        {!tried && estimate && <p className="text-muted">{t("advice.estimate")}: <span className="num">{estimate}</span></p>}
        {tried && <Result doc={doc} tried={tried} title={title} />}
        {error && <p role="alert" className="text-error">{error}</p>}
        <details>
          <summary className="cursor-pointer text-muted">{t("advice.about_rule")}</summary>
          <dl className="mt-1 flex max-w-3xl flex-col gap-1.5">
            {([["drawback", own(rule.drawback)], ["range", own(rule.range)], ["own", rule.own && own(rule.own)]] as const).map(([key, text]) => text && (
              <div key={key}><dt className="text-xs text-muted">{t(`advice.${key}`)}</dt><dd>{text}</dd></div>
            ))}
            {rule.sources.length > 0 && <div><dt className="text-xs text-muted">{t("advice.sources")}</dt>
              {rule.sources.map((s) => <dd key={s.text}><a href={s.url} target="_blank" rel="noreferrer" className="text-accent-strong underline">{s.text}</a></dd>)}</div>}
          </dl>
        </details>
        <div className="flex flex-wrap gap-2 pt-1">
          {!tried && <Button type="button" size="sm" disabled={disabled} onClick={calculate}><Calculator aria-hidden />{t(running ? "advice.calculating" : "advice.calculate")}</Button>}
          <Button type="button" size="sm" variant="ghost" onClick={() => setWorkspace({ hiddenRules: [...hiddenRules, rule.id] })}><EyeOff aria-hidden />{t("advice.hide")}</Button>
        </div>
      </article>
    </li>
  );
}

function Result({ doc, tried, title }: { doc: Flowsheet; tried: Tried; title: string }) {
  const { t } = useTranslation();
  const desk = useDocuments();
  const { outcome, rows, head, notes } = useWords();
  const helps = !!tried.outcome && HELPS.includes(tried.outcome);
  const Icon = helps ? CircleCheck : CircleMinus;
  const table = rows(tried);
  return (
    <div role="group" aria-label={t("advice.report.result")} className="flex flex-col gap-2 border-l-2 border-border pl-3">
      <p className={`flex items-center gap-1.5 font-medium ${helps ? "text-ok" : ""}`}><Icon size={15} aria-hidden />{outcome(tried)}</p>
      {table.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full max-w-2xl">
            <thead className="border-b border-border text-xs text-muted"><tr>{head.map((h, k) => <th key={k} scope="col" className={`py-1 font-medium ${k ? "pl-3 text-right" : "text-left"}`}>{h}</th>)}</tr></thead>
            <tbody>{table.map((row) => (
              <tr key={row[0]} className="border-b border-border last:border-b-0">
                {row.map((cell, k) => (k ? <td key={k} className="num whitespace-nowrap py-1 pl-3 text-right">{cell}</td> : <th key={k} scope="row" className="py-1 text-left font-normal">{cell}</th>))}
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {notes(tried).map((line) => <p key={line} className="max-w-3xl">{line}</p>)}
      {(!tried.ok || tried.outcome === "not_solved") && tried.issues.length > 0 && <IssueList issues={tried.issues} />}
      {desk && tried.document && (
        <Button type="button" size="sm" variant="secondary" className="self-start"
          onClick={() => desk.open([{ ...tried.document!, results: undefined, name: t("advice.copy_name", { name: doc.name, advice: title }) }])}><Workflow aria-hidden />{t("advice.open_copy")}</Button>
      )}
    </div>
  );
}
