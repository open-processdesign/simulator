import { AlertTriangle, Check, CircleHelp, CircleX, Download, FileText, Loader2, Minus, Printer, Workflow } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { Flowsheet } from "@/opd/types";
import { exportSequenceReport } from "@/report/export";
import { figureText, figureValue, lineText, partText, quantityName, sourceText, statusText, type SequenceCandidate, type SequenceFigure, type SequenceReport, type SequenceTexts } from "@/report/sequences";
import { useDocuments } from "@/state/Documents";
import { downloadDocument } from "@/state/persistence";
import { flowsheetOf, type Candidate, type Comparison } from "@/synthesis/comparison";
import type { Session } from "@/synthesis/session";
import { STEPS } from "@/synthesis/steps";
import { useUnits } from "@/units/UnitSetProvider";
import { SequenceDrawing } from "./SequenceDrawing";
import { Card } from "./shared";

/** So many are shown at first; six components give 42. */
const FIRST = 12;

/** What is calculated and what runs. */
export function StepList({ session }: { session: Session }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-1.5">
      <ol className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm">
      {STEPS.map(({ key }) => {
        const state = session.step === key ? "running" : session.finished.includes(key) ? "finished" : session.state === "running" ? "waiting" : "skipped";
        const Icon = state === "running" ? Loader2 : state === "finished" ? Check : Minus;
        return (
          <li key={key} className={`flex items-center gap-1.5 ${state === "running" || state === "finished" ? "text-text" : "text-subtle"}`}>
            <Icon size={14} aria-hidden className={state === "running" ? "animate-spin" : state === "finished" ? "text-ok" : ""} />
            {t(`analysis.sequences.steps.${key}`)}{state !== "finished" && <span className="text-xs">({state === "running" && session.progress
              ? t("analysis.sequences.step_progress", { number: session.progress.done + 1, count: session.progress.budget }) : t(`analysis.sequences.step_states.${state}`)})</span>}
          </li>
        );
      })}
    </ol>
    {session.step === "rigorous" && session.progress && <p className="max-w-prose text-sm text-muted">{t("analysis.sequences.rigorous_help")}</p>}
    </div>
  );
}

/** Looks for cheaper designs of the solved sequences; every further flowsheet takes seconds, so the user says how many. */
export function Improve({ session, onStart, onStop }: { session: Session; onStart: (budget: number) => void; onStop: () => void }) {
  const { t } = useTranslation();
  const [budget, setBudget] = useState(8);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const { progress, state, stopping } = session, search = session.comparison?.search;
  return (
    <Card title={name("improve")}>
      <p className="max-w-prose text-sm text-muted">{name("improve_help")}</p>
      <div className="flex flex-wrap items-center gap-3">
        <QuantityField compact label={name("budget")} name="number" suffix="×" value={budget} onCommit={(v) => v !== null && setBudget(Math.min(500, Math.max(1, Math.round(v))))} />
        {progress ? <Button type="button" size="sm" variant="secondary" disabled={stopping} onClick={onStop}>{name(stopping ? "stopping" : "stop")}</Button>
          : <Button type="button" size="sm" disabled={state === "running"} onClick={() => onStart(budget)}>{name("improve_start")}</Button>}
        {progress ? <span className="flex items-center gap-1.5 text-sm text-muted"><Loader2 size={14} aria-hidden className="animate-spin" />{name("improve_progress", { done: progress.done, count: progress.budget })}</span>
          : !!search?.budget && <span className="text-sm text-muted">{name("improve_done", { count: search.used })}</span>}
      </div>
    </Card>
  );
}

/** The sequences side by side. Verdicts, reasons and numbers are those of the report (T1375), in the words of `report/sequences.ts`. */
export function SequenceComparison({ comparison, report }: { comparison: Comparison; report: SequenceReport }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const [all, setAll] = useState(false);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const candidates = new Map(comparison.candidates.map((c) => [c.id, c]));
  const texts: SequenceTexts = { report, t, units, lang: i18n.resolvedLanguage, sequence: (id) => candidates.get(id)?.structure ?? id };
  // The app checks this when an answer arrives; here once more, because invented numbers must never look like a result.
  if (comparison.origin !== "calculated" || report.origin !== "calculated") return null;
  const shown = all ? report.candidates : report.candidates.slice(0, FIRST);
  const given = (quantity: string, component: string) => { const f = report.problem.find((p) => p.quantity === quantity && p.component === component); return f ? figureText(texts, f) : "–"; };
  return (
    <>
      <Card title={name("result")}>
        <ul className="flex max-w-prose flex-col gap-1.5 text-sm">
          {report.notes.map((n, k) => (
            <li key={k} className="flex items-start gap-2">
              {(n.code === "halted" || n.code === "not_validated") && <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0 text-warn-text" />}
              <span>{lineText(texts, n, "notes")}</span>
            </li>
          ))}
          {report.halted.map((r, k) => <li key={`h${k}`}>{lineText(texts, r, "reasons")}</li>)}
        </ul>
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" variant="secondary" onClick={() => void exportSequenceReport("pdf", texts)}><Printer aria-hidden />{name("export_pdf")}</Button>
          <Button type="button" size="sm" variant="secondary" onClick={() => void exportSequenceReport("docx", texts)}><FileText aria-hidden />{name("export_docx")}</Button>
        </div>
      </Card>
      <Card title={name("mixture")}>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {report.components.map((c) => (
            <li key={c.id}><span className="num mr-1.5 font-semibold">{c.letter}</span>{c.name}
              <span className="block text-xs text-muted">{name("target", { purity: given("purity", c.id), recovery: given("recovery", c.id) })}</span></li>
          ))}
        </ul>
        <p className="text-xs text-subtle">{t("sequence_report.structure_help")}</p>
      </Card>
      <section aria-label={name("alternatives")} className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold">{name("count", { count: report.candidates.length })}</h2>
        <ul className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2 2xl:grid-cols-3">
          {shown.map((c) => { const candidate = candidates.get(c.id); return candidate && <li key={c.id} className="min-w-0"><Alternative candidate={candidate} found={c} texts={texts} /></li>; })}
        </ul>
        {report.candidates.length > shown.length && <Button type="button" variant="secondary" className="self-start" onClick={() => setAll(true)}>{name("show_all", { count: report.candidates.length })}</Button>}
      </section>
      {report.basis.length > 0 && (
        <Card title={t("sequence_report.basis")}>
          <p className="text-sm">{t("sequence_report.currency")}: {report.currency} · {t("sequence_report.cost_year")}: {report.cost_year}</p>
          <Figures figures={report.basis} texts={texts} />
          <p className="max-w-prose text-xs text-subtle">{t("sequence_report.uncertainty_help")}</p>
        </Card>
      )}
    </>
  );
}

const BADGE = { accepted: { Icon: Check, color: "text-ok" }, rejected: { Icon: CircleX, color: "text-error" }, undecided: { Icon: CircleHelp, color: "text-warn-text" } };

/** One sequence: drawing, splits, what each part found and why, and the flowsheet itself. */
function Alternative({ candidate: c, found, texts }: { candidate: Candidate; found: SequenceCandidate; texts: SequenceTexts }) {
  const { t } = useTranslation();
  const desk = useDocuments();
  const { components } = texts.report;
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const label = (id: string) => components.find((x) => x.id === id)?.name ?? id;
  const named = (shortcut?: boolean): Flowsheet => ({ ...flowsheetOf(c, shortcut), name: name("document", { structure: c.structure }) });
  const badge = found.status === "pending" ? null : BADGE[found.status];
  const part = (key: SequenceCandidate["evidence"][number]["part"]) => found.evidence.find((e) => e.part === key);
  const total = (quantity: string) => part("cost")?.figures.find((f) => f.quantity === quantity);
  const cost = total("annual_cost"), uncertainty = total("uncertainty");
  // What a part says and the verdict repeats is said once.
  const verdict = found.reasons.map((r) => lineText(texts, r, "reasons"));
  const more = found.evidence.flatMap((e) => e.reasons.map((r) => lineText(texts, r, "reasons"))).filter((text) => !verdict.includes(text));
  const reached = (component: string, quantity: string) => { const f = part("rigorous")?.figures.find((x) => x.component === component && x.quantity === quantity); return f ? figureText(texts, f) : "–"; };
  const solved = !!part("rigorous")?.figures.some((f) => f.component);
  const figures = found.evidence.flatMap((e) => e.figures);
  return (
    <article aria-label={c.structure} className="flex h-full flex-col gap-3 rounded-md border border-border bg-surface p-4">
      <header className="flex items-start justify-between gap-2">
        <h3 className="num text-base font-semibold">{c.structure}</h3>
        {badge && <span className={`flex shrink-0 items-center gap-1 text-sm font-medium ${badge.color}`}><badge.Icon size={15} aria-hidden />{statusText(t, found.status)}</span>}
      </header>
      <SequenceDrawing candidate={c} components={components.map((x) => x.id)} title={name("drawing", { structure: c.structure })} />
      <ol className="flex flex-col gap-0.5 text-sm">
        {c.columns.map((s) => (
          <li key={s.unit}><span className="num mr-2 text-xs text-muted">{s.unit}</span>{s.distillate.map(label).join(" + ")} <span className="text-subtle">/</span> {s.bottoms.map(label).join(" + ")}</li>
        ))}
      </ol>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 border-t border-border pt-3 text-sm">
        {(["screening", "rigorous"] as const).map((key) => {
          const state = part(key);
          return <div key={key} className="contents"><dt className="text-muted">{partText(t, key, "").part}</dt>
            <dd className={state ? "text-right" : "text-right text-subtle"}>{state ? partText(t, key, state.status).status : name("not_run")}</dd></div>;
        })}
        <dt className="text-muted">{t("sequence_report.quantities.annual_cost")}</dt>
        <dd className={cost ? "num text-right" : "text-right text-subtle"}>
          {cost ? <>{figureValue(texts, cost).text} <span className="whitespace-nowrap">± {uncertainty && figureText(texts, uncertainty)}</span></> : part("cost") ? partText(t, "cost", part("cost")!.status).status : name("not_run")}
        </dd>
      </dl>
      {verdict.length + more.length > 0 && (
        <ul aria-label={name("why")} className="flex flex-col gap-1 text-sm">
          {verdict.map((text) => <li key={text}>{text}</li>)}{more.map((text) => <li key={text} className="text-muted">{text}</li>)}
        </ul>
      )}
      {solved && (
        <table className="text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className="py-1 text-left font-medium">{name("product")}</th><th className="py-1 text-right font-medium">{name("purity")}</th><th className="py-1 text-right font-medium">{name("recovery")}</th>
          </tr></thead>
          <tbody>{components.map(({ id }) => (
            <tr key={id} className="border-b border-border last:border-b-0">
              <td className="py-1">{label(id)}</td><td className="num py-1 text-right">{reached(id, "purity")}</td><td className="num py-1 text-right">{reached(id, "recovery")}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {figures.length > 0 && <details className="text-sm"><summary className="cursor-pointer text-muted">{name("numbers")}</summary><Figures figures={figures} texts={texts} /></details>}
      <div className="mt-auto flex flex-wrap gap-2 pt-1">
        {desk && <Button type="button" size="sm" onClick={() => desk.open([named()])}><Workflow aria-hidden />{name("open")}</Button>}
        <Button type="button" size="sm" variant="secondary" onClick={() => downloadDocument(named())}><Download aria-hidden />{t("file.save")}</Button>
        {desk && c.rigorous.document && <Button type="button" size="sm" variant="ghost" onClick={() => desk.open([named(true)])}>{name("open_shortcut")}</Button>}
      </div>
    </article>
  );
}

/** Numbers with the calculation, input or publication that each comes from. */
function Figures({ figures, texts }: { figures: SequenceFigure[]; texts: SequenceTexts }) {
  return (
    <ul className="mt-1 flex flex-col divide-y divide-border text-sm">
      {figures.map((f, k) => (
        <li key={k} className="flex flex-wrap items-baseline justify-between gap-x-3 py-1">
          <span>{quantityName(texts, f)}</span><span className="num">{figureText(texts, f)}</span>
          <span className="w-full break-words text-xs text-subtle">{texts.report.sources[f.source - 1] && sourceText(texts, texts.report.sources[f.source - 1])}</span>
        </li>
      ))}
    </ul>
  );
}
