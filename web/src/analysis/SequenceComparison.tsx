import { AlertTriangle, Check, CircleHelp, CircleX, Download, FileText, Loader2, Minus, Printer, Workflow } from "lucide-react";
import { useState, type ReactNode } from "react";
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

const COMPARE_LIMIT = 3;
const VERDICTS = ["accepted", "undecided", "pending", "rejected"] as const;
type Entry = { candidate: Candidate; found: SequenceCandidate };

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
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const candidates = new Map(comparison.candidates.map((c) => [c.id, c]));
  const texts: SequenceTexts = { report, t, units, lang: i18n.resolvedLanguage, sequence: (id) => candidates.get(id)?.structure ?? id };
  // The app checks this when an answer arrives; here once more, because invented numbers must never look like a result.
  if (comparison.origin !== "calculated" || report.origin !== "calculated") return null;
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
      <CandidateList texts={texts} entries={report.candidates.flatMap((found) => {
        const candidate = candidates.get(found.id);
        return candidate ? [{ candidate, found }] : [];
      })} />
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

const firstSplit = ({ candidate }: Entry) => candidate.structure.split(",", 1)[0];
const isSolved = ({ candidate }: Entry) => candidate.rigorous.status === "solved";
const comparisonGrid = "grid grid-cols-[repeat(auto-fit,minmax(min(100%,16rem),1fr))] items-start gap-3";

function candidateReasons(found: SequenceCandidate) {
  return [...found.reasons, ...found.evidence.flatMap((e) => e.reasons)];
}

function CandidateList({ entries, texts }: { entries: Entry[]; texts: SequenceTexts }) {
  const { t, lang } = texts;
  const [status, setStatus] = useState("");
  const [split, setSplit] = useState("");
  const [reason, setReason] = useState("");
  const [evidence, setEvidence] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [comparing, setComparing] = useState(false);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const picker = (key: string, o: Record<string, unknown> = {}) => t(`sequence_picker.${key}`, o);
  const number = (n: number) => n.toLocaleString(lang);
  const counted = (label: string, n: number) => picker("filter_option", { label, number: number(n) });
  const splits = [...new Set(entries.map(firstSplit))].sort((a, b) => a.indexOf("/") - b.indexOf("/"));
  const query = reason.trim().toLocaleLowerCase(lang);
  const shown = entries.filter((entry) =>
    (!status || entry.found.status === status) &&
    (!split || firstSplit(entry) === split) &&
    // The contract has no per-candidate evidence of a passing published comparison.
    (evidence === "" || (evidence === "solved" && isSolved(entry))) &&
    (!query || candidateReasons(entry.found).some((r) => lineText(texts, r, "reasons").toLocaleLowerCase(lang).includes(query))),
  );
  const chosen = entries.filter(({ candidate }) => selected.includes(candidate.id));
  const toggle = (id: string) => setSelected((old) => old.includes(id)
    ? old.filter((item) => item !== id)
    : old.length < COMPARE_LIMIT ? [...old, id] : old);
  const compact = entries.length > 5;
  const control = "min-h-10 w-full min-w-0 rounded-sm border border-border-strong bg-surface px-2 text-text";
  return (
    <section aria-label={name("alternatives")} className="flex min-w-0 flex-col gap-3">
      <h2 className="text-sm font-semibold">{name("count", { count: entries.length })}</h2>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,11rem),1fr))] gap-2 text-sm">
        <label className="min-w-0">{picker("filter_status")}
          <select className={control} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">{counted(picker("filter_all"), entries.length)}</option>
            {VERDICTS.map((value) => <option key={value} value={value}>{counted(statusText(t, value), entries.filter(({ found }) => found.status === value).length)}</option>)}
          </select>
        </label>
        <label className="min-w-0">{picker("filter_split")}
          <select className={control} value={split} onChange={(e) => setSplit(e.target.value)}>
            <option value="">{counted(picker("filter_all"), entries.length)}</option>
            {splits.map((value) => <option key={value} value={value}>{counted(value, entries.filter((entry) => firstSplit(entry) === value).length)}</option>)}
          </select>
        </label>
        <label className="min-w-0">{picker("filter_evidence")}
          <select className={control} value={evidence} onChange={(e) => setEvidence(e.target.value)}>
            <option value="">{counted(picker("filter_all"), entries.length)}</option>
            <option value="solved">{counted(picker("filter_solved"), entries.filter(isSolved).length)}</option>
            <option value="validated">{counted(picker("filter_validated"), 0)}</option>
          </select>
        </label>
        <label className="min-w-0">{picker("filter_reason")}
          <input type="search" className={control} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      </div>
      <p aria-live="polite" className="text-sm text-muted">{picker("filter_matches", { shown: number(shown.length), total: number(entries.length) })}</p>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span aria-live="polite">{picker("selected", { selected: number(chosen.length), limit: number(COMPARE_LIMIT) })}</span>
        <Button type="button" variant="secondary" className="min-h-10 whitespace-normal" disabled={chosen.length < 2}
          aria-expanded={comparing && chosen.length >= 2} onClick={() => setComparing(!comparing)}>{picker("compare_selected")}</Button>
        {chosen.length > 0 && <Button type="button" variant="ghost" className="min-h-10 whitespace-normal" onClick={() => { setSelected([]); setComparing(false); }}>{picker("clear_selection")}</Button>}
      </div>
      {comparing && chosen.length >= 2 && (
        <section aria-label={picker("compare_selected")} className={comparisonGrid}>
          {chosen.map((entry) => <Alternative key={entry.candidate.id} {...entry} texts={texts} />)}
        </section>
      )}
      <ul className={compact ? "grid gap-2" : comparisonGrid}>
        {shown.map((entry) => {
          const { id, structure } = entry.candidate;
          const checked = selected.includes(id);
          return (
            <li key={id} className="min-w-0">
              <Alternative {...entry} texts={texts} compact={compact} selection={
                <label className="flex min-h-10 items-center gap-2 text-sm">
                  <input type="checkbox" className="size-4 shrink-0 accent-accent" checked={checked}
                    disabled={!checked && chosen.length >= COMPARE_LIMIT} onChange={() => toggle(id)} />
                  <span>{picker("select_candidate")}<span className="sr-only"> {structure}</span></span>
                </label>
              } />
            </li>
          );
        })}
      </ul>
    </section>
  );
}

const BADGE = {
  accepted: { Icon: Check, color: "text-ok" },
  rejected: { Icon: CircleX, color: "text-error" },
  undecided: { Icon: CircleHelp, color: "text-warn-text" },
  pending: { Icon: Minus, color: "text-muted" },
};

/** One sequence: drawing, splits, what each part found and why, and the flowsheet itself. */
function Alternative({ candidate: c, found, texts, compact = false, selection }: Entry & { texts: SequenceTexts; compact?: boolean; selection?: ReactNode }) {
  const { t } = texts;
  const desk = useDocuments();
  const [expanded, setExpanded] = useState(false);
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const named = (shortcut?: boolean): Flowsheet => ({ ...flowsheetOf(c, shortcut), name: name("document", { structure: c.structure }) });
  const { Icon, color } = BADGE[found.status];
  const action = "min-h-10 max-w-full whitespace-normal text-left";
  return (
    <article aria-label={c.structure} className="flex min-w-0 flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <header className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
        <h3 className="num text-base font-semibold wrap-anywhere">{c.structure}</h3>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
          <span className={`flex items-center gap-1 font-medium ${color}`}><Icon size={15} aria-hidden />{statusText(t, found.status)}</span>
          <span className="text-warn-text">{t("sequence_picker.unvalidated")}</span>
        </div>
      </header>
      {!compact && <AlternativeDetails candidate={c} found={found} texts={texts} />}
      <div className="flex flex-wrap items-center gap-2">
        {desk && <Button type="button" size="sm" className={action} onClick={() => desk.open([named()])}><Workflow aria-hidden />{name("open")}</Button>}
        <Button type="button" size="sm" className={action} variant="secondary" onClick={() => downloadDocument(named())}><Download aria-hidden />{t("file.save")}</Button>
        {selection}
      </div>
      {compact && (
        <details onToggle={(e) => { if (e.target === e.currentTarget) setExpanded(e.currentTarget.open); }}>
          <summary className="min-h-10 cursor-pointer py-2 text-sm text-muted">{t("sequence_picker.candidate_details")}</summary>
          {expanded && <AlternativeDetails candidate={c} found={found} texts={texts} />}
          {expanded && desk && c.rigorous.document && <Button type="button" size="sm" className={action} variant="ghost" onClick={() => desk.open([named(true)])}>{name("open_shortcut")}</Button>}
        </details>
      )}
      {!compact && desk && c.rigorous.document && <Button type="button" size="sm" className={`${action} self-start`} variant="ghost" onClick={() => desk.open([named(true)])}>{name("open_shortcut")}</Button>}
    </article>
  );
}

function AlternativeDetails({ candidate: c, found, texts }: Entry & { texts: SequenceTexts }) {
  const { t, report: { components, product_groups } } = texts;
  const link = found.heat_integration;
  const linked = (quantity: string) => { const f = link?.figures.find((x) => x.quantity === quantity); return f && figureText(texts, f); };
  const name = (key: string, o: Record<string, unknown> = {}) => t(`analysis.sequences.${key}`, o);
  const label = (id: string) => components.find((x) => x.id === id)?.name ?? id;
  const part = (key: SequenceCandidate["evidence"][number]["part"]) => found.evidence.find((e) => e.part === key);
  const total = (quantity: string) => part("cost")?.figures.find((f) => f.quantity === quantity);
  const cost = total("annual_cost"), uncertainty = total("uncertainty");
  // What a part says and the verdict repeats is said once.
  const verdict = found.reasons.map((r) => lineText(texts, r, "reasons"));
  const more = [...new Set(found.evidence.flatMap((e) => e.reasons.map((r) => lineText(texts, r, "reasons"))))].filter((text) => !verdict.includes(text));
  const reached = (component: string, quantity: string) => { const f = part("rigorous")?.figures.find((x) => x.component === component && x.quantity === quantity); return f ? figureText(texts, f) : "–"; };
  const solved = !!part("rigorous")?.figures.some((f) => f.component);
  const figures = found.evidence.flatMap((e) => e.figures);
  return (
    <div className="flex min-w-0 flex-col gap-3 wrap-anywhere">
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
          <tbody>{(product_groups ?? components.map((x) => [x.id])).map(([id, ...rest]) => (
            <tr key={id} className="border-b border-border last:border-b-0">
              <td className="py-1">{[id, ...rest].map(label).join(" + ")}</td><td className="num py-1 text-right">{reached(id, "purity")}</td><td className="num py-1 text-right">{reached(id, "recovery")}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      {link && (
        <dl aria-label={t("sequence_picker.heat")} className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 border-t border-border pt-3 text-sm">
          <dt className="text-muted">{t("sequence_picker.heat")}</dt><dd className="text-right">{t(`sequence_picker.link.${link.status}`, { donor: link.donor, receiver: link.receiver })}</dd>
          {(["recovered_duty", "approach_a", "trim_cooler_duty", "trim_heater_duty"] as const).map((q) => linked(q) && (
            <div key={q} className="contents"><dt className="text-muted">{t(`sequence_picker.linked.${q}`)}</dt><dd className="num text-right">{linked(q)}</dd></div>
          ))}
          <dd className="col-span-full text-xs text-warn-text">{t("sequence_picker.unvalidated")}</dd>
        </dl>
      )}
      {figures.length > 0 && <details className="text-sm"><summary className="cursor-pointer text-muted">{name("numbers")}</summary><Figures figures={figures} texts={texts} /></details>}
    </div>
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
