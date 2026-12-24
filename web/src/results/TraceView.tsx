import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { useRun, type Trace, type TraceStep } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { useExplanation, type Finding } from "./useExplanation";
import { TRACE_STEPS } from "./traceCatalog";
import { traceLabel, traceTable, traceValue } from "./traceValue";

const NO_ISSUES: EngineIssue[] = [];

/**
 * "Show the calculation" (T130): the steps the engine took for one unit, with the
 * equation, the numbers it used and the result. All numbers come from `results.traces`.
 */
export function TraceSection({ traces, doc }: { traces: Record<string, Trace>; doc: Flowsheet }) {
  const { t } = useTranslation();
  const ids = Object.keys(traces);
  const [selected, setSelected] = useState(ids[0]);
  const active = traces[selected] ? selected : ids[0];
  const current = traces[active];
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
            {id} <span className="font-sans text-xs text-subtle">{t(`units.${typeOf(id)}`, { defaultValue: "" })}</span>
          </button>
        ))}
      </div>
      {current && <TraceView id={active} trace={current} findings={explanation?.units[active]?.findings} />}
    </section>
  );
}

export function TraceView({ id, trace, findings }: { id: string; trace: Trace; /** What the numbers of a step say (T318). */ findings?: Finding[] }) {
  const { t } = useTranslation();
  return (
    <div role="tabpanel" aria-label={t("trace.for_unit", { id })} className="rounded-md border border-border bg-surface p-4">
      <ol className="flex flex-col gap-4">
        {trace.steps.map((step, n) => (
          <TraceStepView key={`${step.key}-${n}`} step={step} n={n + 1} findings={findings?.filter((f) => f.step === n) ?? []} />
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

function TraceStepView({ step, n, findings }: { step: TraceStep; n: number; findings: Finding[] }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();
  const info = TRACE_STEPS[step.key];
  const table = traceTable(step, t, units, lang);

  return (
    <li className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold"><span className="num text-accent-strong">{n}.</span> {t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}</h3>
      <p className="text-sm text-muted">{t(`trace.steps.${step.key}.text`, { defaultValue: "" })}</p>
      {info && <p className="num rounded bg-surface-muted px-2 py-1 text-sm" aria-label={t("trace.equation")}>{info.equation}</p>}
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
    </li>
  );
}
