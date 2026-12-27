import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { useRun, type Trace, type TraceStep } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { useExplanation, type Finding } from "./useExplanation";
import { StepNotes } from "./StepNotes";
import { TRACE_STEPS } from "./traceCatalog";
import { traceName } from "./traceName";
import { traceLabel, traceTable, traceValue } from "./traceValue";

const NO_ISSUES: EngineIssue[] = [];
const picker = "h-7 max-w-full rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

/**
 * "Show the calculation" (T130): the steps the engine took for one unit, with the
 * equation, the numbers it used and the result. All numbers come from `results.traces`.
 */
export function TraceSection({ traces, streams = {}, doc }: { traces: Record<string, Trace>; /** Steps of the streams (T1409), chosen from a list: there can be many. */ streams?: Record<string, Trace>; doc: Flowsheet }) {
  const { t } = useTranslation();
  const ids = Object.keys(traces);
  const [selected, setSelected] = useState(ids[0]);
  const listed = Object.keys(streams);
  const active = traces[selected] || streams[selected] ? selected : ids[0] ?? listed[0];
  const current = traces[active] ?? streams[active];
  const { run } = useRun();
  const explanation = useExplanation(NO_ISSUES, run.state === "done" ? run.results : null);
  const typeOf = (id: string) => doc.units.find((u) => u.id === id)?.type ?? "";

  return (
    <section className="flex flex-col gap-3" aria-label={t("results.sections.steps.title")}>
      <div role="tablist" aria-label={t("trace.units")} className="flex flex-wrap gap-1">
        {ids.map((id) => (
          <button
            key={id}
            role="tab"
            aria-selected={id === active}
            onClick={() => setSelected(id)}
            className={`num rounded-md border px-2 py-1 text-sm ${id === active ? "border-accent bg-accent-soft text-text" : "border-border text-muted hover:text-text"}`}
          >
            {traceName(t, id)} <span className="font-sans text-xs text-subtle">{t(`units.${typeOf(id)}`, { defaultValue: "" })}</span>
          </button>
        ))}
      </div>
      {listed.length > 0 && (
        <label className="flex flex-wrap items-center gap-2 text-sm text-muted">
          {t("trace.choose_stream")}
          <select value={streams[active] ? active : ""} onChange={(e) => setSelected(e.target.value)} className={picker}>
            {!streams[active] && <option value="">–</option>}
            {listed.map((id) => <option key={id} value={id}>{id.slice("stream/".length)}</option>)}
          </select>
        </label>
      )}
      {current && <TraceView tab id={traceName(t, active)} place={active} trace={current} findings={explanation?.units[active]?.findings} />}
    </section>
  );
}

/** The steps of numbers that belong to no unit alone, such as costs (T1407): one number is chosen, its steps are shown. */
export function CalculationSteps({ traces, label }: { traces?: Record<string, Trace>; label: (id: string) => string }) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState("");
  const [open, setOpen] = useState(false);
  const ids = Object.keys(traces ?? {});
  if (!traces || ids.length === 0) return null;
  const active = traces[selected] ? selected : traces.total ? "total" : ids[0];
  return (
    <details className="rounded-md border border-border bg-surface p-4" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-semibold">{t("trace.how")}</summary>
      {open && (
        <div className="mt-3 flex flex-col gap-3">
          <label className="flex flex-wrap items-center gap-2 text-sm text-muted">
            {t("trace.which")}
            <select value={active} onChange={(e) => setSelected(e.target.value)} className={picker}>
              {ids.map((id) => <option key={id} value={id}>{label(id)}</option>)}
            </select>
          </label>
          <TraceView key={active} id={label(active)} trace={traces[active]} />
        </div>
      )}
    </details>
  );
}

export function TraceView({ id, place, trace, findings, tab }: { id: string; /** Id of the trace, where `id` is a name for the reader. */ place?: string; trace: Trace; /** Shown under a tab. */ tab?: boolean; /** What the numbers of a step say (T318). */ findings?: Finding[] }) {
  const { t } = useTranslation();
  return (
    <div role={tab ? "tabpanel" : "group"} aria-label={t("trace.for_unit", { id })} className="rounded-md border border-border bg-surface p-4">
      <ol className="flex flex-col gap-4">
        {trace.steps.map((step, n) => (
          <TraceStepView key={`${step.key}-${n}`} step={step} n={n + 1} place={place ?? id} findings={findings?.filter((f) => f.step === n) ?? []} />
        ))}
      </ol>
      {trace.references && trace.references.length > 0 && (
        <div className="mt-4 border-t border-border pt-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{t("trace.references")}</h3>
          <ul className="mt-1 list-disc pl-5 text-xs text-muted">
            {trace.references.map((r) => <li key={r}>{t(`trace.refs.${r}`, { defaultValue: r })}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

export function TraceStepView({ step, n, place, findings }: { step: TraceStep; n: number; place?: string; findings: Finding[] }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();
  const info = TRACE_STEPS[step.key];
  const table = traceTable(step, t, units, lang);

  return (
    <li className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold"><span className="num text-accent-strong">{n}.</span> {t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}</h3>
      <p className="text-sm text-muted">{t(`trace.steps.${step.key}.text`, { defaultValue: "" })}</p>
      {info?.equation && <p className="num rounded bg-surface-muted px-2 py-1 text-sm" aria-label={t("trace.equation")}>{info.equation}</p>}
      {step.values && Object.keys(step.values).length > 0 && (
        <dl className="grid grid-cols-[auto_auto_auto] justify-start gap-x-3 text-sm">
          {Object.entries(step.values).map(([name, q]) => {
            const shown = traceValue(name, q.unit, q.value, units, lang);
            return (
              <div key={name} className="contents">
                <dt className="text-muted">{traceLabel(t, name)}</dt>
                <dd className="num text-right">{shown.text}</dd>
                <dd className="num text-xs leading-5 text-muted">{shown.unit}</dd>
              </div>
            );
          })}
        </dl>
      )}
      {findings.map((f) => <p key={f.key} className="border-l-2 border-accent pl-2 text-sm">{t(`assistant.findings.${f.key}`)}</p>)}
      {table && (
        <div className="overflow-x-auto">
          <table className="text-sm" aria-label={t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}>
            <thead>
              <tr className="text-left text-muted">
                {table.head.map((h, k) => <th key={k} className={`pr-4 font-normal ${k ? "text-right" : ""}`}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, r) => (
                <tr key={r}>
                  {row.map((c, k) => (k ? <td key={k} className="num pr-4 text-right">{c}</td>
                    : <th key={k} scope="row" className="num pr-4 text-left font-normal">{c}</th>))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <StepNotes step={step} place={place} />
    </li>
  );
}
