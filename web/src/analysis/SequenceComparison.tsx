import { AlertTriangle, Check, CircleHelp, CircleX, Download, Loader2, Minus, Workflow } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import { downloadDocument } from "@/state/persistence";
import { flowsheetOf, ranked, type Candidate, type Comparison, type Figure } from "@/synthesis/comparison";
import type { Session } from "@/synthesis/session";
import type { Step } from "@/synthesis/steps";
import { useComparisonText } from "@/synthesis/text";
import { SequenceDrawing } from "./SequenceDrawing";
import { Card } from "./shared";

const LETTERS = "ABCDEF";
/** So many are shown at first; six components give 42. */
const FIRST = 12;

/** What is calculated, what is not, and what the engine cannot do yet. */
export function StepList({ session, steps }: { session: Session; steps: readonly Step[] }) {
  const { t } = useTranslation();
  const absent = steps.some((s) => !s.call);
  return (
    <div className="flex flex-col gap-2">
      <ol className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm">
        {steps.map(({ key, call }) => {
          const state = !call ? "absent" : session.step === key ? "running" : session.finished.includes(key) ? "finished" : session.state === "running" ? "waiting" : "skipped";
          const Icon = state === "running" ? Loader2 : state === "finished" ? Check : Minus;
          return (
            <li key={key} className={`flex items-center gap-1.5 ${state === "running" || state === "finished" ? "text-text" : "text-subtle"}`}>
              <Icon size={14} aria-hidden className={state === "running" ? "animate-spin" : state === "finished" ? "text-ok" : ""} />
              {t(`analysis.sequences.steps.${key}`)}{state !== "finished" && <span className="text-xs">({t(`analysis.sequences.step_states.${state}`)})</span>}
            </li>
          );
        })}
      </ol>
      {absent && <p className="max-w-prose text-sm text-muted">{t("analysis.sequences.unfinished")}</p>}
    </div>
  );
}

export function SequenceComparison({ comparison, names }: { comparison: Comparison; names: Record<string, string> }) {
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const text = useComparisonText(names, Object.fromEntries(comparison.candidates.map((c) => [c.id, c.structure])));
  // The app checks this when an answer arrives; here once more, because invented numbers must never look like a result.
  if (comparison.origin !== "calculated") return null;
  const { problem, basis, search, halted } = comparison;
  const list = ranked(comparison.candidates), shown = all ? list : list.slice(0, FIRST);
  const label = (c: string) => names[c] ?? c;
  return (
    <>
      {halted.length > 0 && (
        <div role="alert" className="flex flex-col gap-1 rounded-md border border-border bg-surface p-4 text-sm">
          <p className="flex items-center gap-2 font-semibold"><AlertTriangle aria-hidden className="size-4 shrink-0 text-warn-text" />{name("halted")}</p>
          <ul className="flex list-disc flex-col gap-1 pl-10">{halted.map((r, k) => <li key={k}>{text.reason(r)}</li>)}</ul>
        </div>
      )}
      {comparison.candidates.some((c) => c.validation === "not_validated") && (
        <p className="flex max-w-prose items-start gap-2 text-sm text-warn-text"><AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />{name("not_validated")}</p>
      )}
      <Card title={name("mixture")}>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {problem.components.map((c, k) => {
            const target = problem.targets[k], input = (value: number): Figure => ({ quantity: "", value, unit: "1", source: { kind: "input", ref: "" } });
            return (
              <li key={c}><span className="num mr-1.5 font-semibold">{LETTERS[k]}</span>{label(c)}
                <span className="block text-xs text-muted">{name("target", { purity: text.number(input(target.purity)), recovery: text.number(input(target.recovery)) })}</span></li>
            );
          })}
        </ul>
        <p className="text-xs text-subtle">{name("letters")}</p>
      </Card>
      <section aria-label={name("alternatives")} className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold">{name("count", { count: comparison.candidates.length })}</h2>
        <ul className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2 2xl:grid-cols-3">
          {shown.map((c) => <li key={c.id} className="min-w-0"><Alternative candidate={c} components={problem.components} label={label} text={text} /></li>)}
        </ul>
        {list.length > shown.length && <Button type="button" variant="secondary" className="self-start" onClick={() => setAll(true)}>{name("show_all", { count: list.length })}</Button>}
      </section>
      {basis && (
        <Card title={name("basis")}>
          <p className="text-sm">{name("basis_year", { currency: basis.currency, year: basis.cost_year })}</p>
          <Figures figures={[basis.cost_index, basis.operating_hours, basis.capital_charge, ...basis.utility_prices]} text={text} />
          {search && <p className="text-sm text-muted">{name("search", { used: search.used, budget: search.budget })} {name(`search_${search.stopped}`)}</p>}
        </Card>
      )}
    </>
  );
}

type Text = ReturnType<typeof useComparisonText>;
const BADGE = {
  accepted: { Icon: Check, color: "text-ok" }, rejected: { Icon: CircleX, color: "text-error" }, undecided: { Icon: CircleHelp, color: "text-warn-text" },
};

/** One sequence: drawing, splits, what each step found and why, and the flowsheet itself. */
function Alternative({ candidate: c, components, label, text }: { candidate: Candidate; components: string[]; label: (id: string) => string; text: Text }) {
  const { t } = useTranslation();
  const desk = useDocuments();
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const named = (shortcut?: boolean): Flowsheet => ({ ...flowsheetOf(c, shortcut), name: name("document", { structure: c.structure }) });
  const badge = c.verdict.status === "pending" ? null : BADGE[c.verdict.status];
  // The verdict says the decisive reason; without one, those of the last step that has any.
  const reasons = [c.verdict, c.cost, c.rigorous, c.screening].map((p) => p.reasons).find((r) => r.length) ?? [];
  const figures = [...c.screening.figures, ...c.rigorous.figures, ...c.cost.figures, ...reasons.flatMap((r) => r.figures)]
    .filter((f, k, every) => every.findIndex((o) => o.quantity === f.quantity && o.value === f.value && o.source.unit === f.source.unit && o.source.stream === f.source.stream) === k);
  const rows: [string, string][] = [
    ["screening", c.screening.status], ["rigorous", c.rigorous.status],
  ];
  const { annual_cost: cost, uncertainty } = c.cost;
  return (
    <article aria-label={c.structure} className="flex h-full flex-col gap-3 rounded-md border border-border bg-surface p-4">
      <header className="flex items-start justify-between gap-2">
        <h3 className="num text-base font-semibold">{c.structure}</h3>
        {badge && <span className={`flex items-center gap-1 text-sm font-medium ${badge.color}`}><badge.Icon size={15} aria-hidden />{name(`verdicts.${c.verdict.status}`)}</span>}
      </header>
      <SequenceDrawing candidate={c} components={components} title={name("drawing", { structure: c.structure })} />
      <ol className="flex flex-col gap-0.5 text-sm">
        {c.columns.map((s) => (
          <li key={s.unit}><span className="num mr-2 text-xs text-muted">{s.unit}</span>{s.distillate.map(label).join(" + ")} <span className="text-subtle">/</span> {s.bottoms.map(label).join(" + ")}</li>
        ))}
      </ol>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 border-t border-border pt-3 text-sm">
        {rows.map(([key, status]) => (
          <div key={key} className="contents"><dt className="text-muted">{name(`steps.${key}`)}</dt><dd className={status === "not_run" ? "text-right text-subtle" : "text-right"}>{name(`${key}_states.${status}`)}</dd></div>
        ))}
        <dt className="text-muted">{name("annual_cost")}</dt>
        <dd className={cost ? "num text-right" : "text-right text-subtle"}>
          {cost ? <>{text.number(cost)} <span className="whitespace-nowrap">± {uncertainty && text.figure(uncertainty)}</span></> : name(`cost_states.${c.cost.status}`)}
        </dd>
      </dl>
      {reasons.length > 0 && <ul aria-label={name("why")} className="flex flex-col gap-1 text-sm">{reasons.map((r, k) => <li key={k}>{text.reason(r)}</li>)}</ul>}
      {c.rigorous.products.length > 0 && (
        <table className="text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className="py-1 text-left font-medium">{name("product")}</th><th className="py-1 text-right font-medium">{name("purity")}</th><th className="py-1 text-right font-medium">{name("recovery")}</th>
          </tr></thead>
          <tbody>{c.rigorous.products.map((p) => (
            <tr key={p.component} className="border-b border-border last:border-b-0">
              <td className="py-1">{label(p.component)}</td><td className="num py-1 text-right">{text.number(p.purity)}</td><td className="num py-1 text-right">{text.number(p.recovery)}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {figures.length > 0 && (
        <details className="text-sm"><summary className="cursor-pointer text-muted">{name("numbers")}</summary><Figures figures={figures} text={text} /></details>
      )}
      <div className="mt-auto flex flex-wrap gap-2 pt-1">
        {desk && <Button type="button" size="sm" onClick={() => desk.open([named()])}><Workflow aria-hidden />{name("open")}</Button>}
        <Button type="button" size="sm" variant="secondary" onClick={() => downloadDocument(named())}><Download aria-hidden />{t("file.save")}</Button>
        {desk && c.rigorous.document && <Button type="button" size="sm" variant="ghost" onClick={() => desk.open([named(true)])}>{name("open_shortcut")}</Button>}
      </div>
    </article>
  );
}

/** Numbers with the calculation, input or publication that each comes from. */
function Figures({ figures, text }: { figures: Figure[]; text: Text }) {
  const { t } = useTranslation();
  return (
    <ul className="mt-1 flex flex-col divide-y divide-border text-sm">
      {figures.map((f, k) => (
        <li key={k} className="flex flex-wrap items-baseline justify-between gap-x-3 py-1">
          <span>{text.quantity(f.quantity)}{(f.source.unit ?? f.source.stream) && <span className="num ml-1.5 text-xs text-muted">{f.source.unit ?? f.source.stream}</span>}</span>
          <span className="num">{text.figure(f)}</span>
          <span className="w-full break-words text-xs text-subtle">{t(`analysis.sequences.sources.${f.source.kind}`)}: {f.source.ref}</span>
        </li>
      ))}
    </ul>
  );
}
