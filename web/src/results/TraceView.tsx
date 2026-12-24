import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";
import type { Trace, TraceStep } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { formatNumber } from "@/lib/format";
import { COUNTS, TRACE_STEPS, traceKind } from "./traceCatalog";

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
      {current && <TraceView id={active} trace={current} />}
    </section>
  );
}

export function TraceView({ id, trace }: { id: string; trace: Trace }) {
  const { t } = useTranslation();
  return (
    <div role="tabpanel" aria-label={t("trace.for_unit", { id })} className="rounded-md border border-border bg-surface p-4">
      <ol className="flex flex-col gap-4">
        {trace.steps.map((step, n) => (
          <TraceStepView key={`${step.key}-${n}`} step={step} n={n + 1} />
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

function TraceStepView({ step, n }: { step: TraceStep; n: number }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();
  const info = TRACE_STEPS[step.key];
  const show = (name: string, unit: string, value: number) => {
    if (COUNTS.has(name)) return { text: formatNumber(value, lang, Number.isInteger(value) ? 0 : 2), unit: "" };
    const kind = traceKind(name, unit);
    const v = units.toDisplay(kind, value);
    const text = kind === "fraction" && v !== 0 && (Math.abs(v) < 1e-3 || Math.abs(v) >= 1e6)
      ? v.toExponential(3).replace(".", lang === "tr" ? "," : ".")
      : formatNumber(v, lang, units.digits(kind));
    return { text, unit: units.unit(kind) };
  };
  // Columns ν_1, ν_2, … hold the coefficients of each reaction.
  const label = (name: string) => t(`trace.values.${name.replace(/^ν_\d+$/, "ν_i")}`, { defaultValue: name, i: name.slice(2) });

  return (
    <li className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold"><span className="num text-accent">{n}.</span> {t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}</h3>
      <p className="text-sm text-muted">{t(`trace.steps.${step.key}.text`, { defaultValue: "" })}</p>
      {info && <p className="num rounded bg-surface-muted px-2 py-1 text-sm" aria-label={t("trace.equation")}>{info.equation}</p>}
      {step.values && Object.keys(step.values).length > 0 && (
        <dl className="grid grid-cols-[auto_auto_auto] justify-start gap-x-3 text-sm">
          {Object.entries(step.values).map(([name, q]) => {
            const shown = show(name, q.unit, q.value);
            return (
              <div key={name} className="contents">
                <dt className="text-muted">{label(name)}</dt>
                <dd className="num text-right">{shown.text}</dd>
                <dd className="num text-xs leading-5 text-muted">{shown.unit}</dd>
              </div>
            );
          })}
        </dl>
      )}
      {step.table && (
        <div className="overflow-x-auto">
          <table className="text-sm" aria-label={t(`trace.steps.${step.key}.title`, { defaultValue: step.key })}>
            <thead>
              <tr className="text-left text-muted">
                <th className="pr-4 font-normal">{t(`trace.rows.${info?.rows ?? "component"}`)}</th>
                {step.table.columns.map((c) => (
                  <th key={c.name} className="pr-4 text-right font-normal">
                    {label(c.name)}{units.unit(traceKind(c.name, c.unit)) !== "–" ? ` [${units.unit(traceKind(c.name, c.unit))}]` : ""}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {step.table.rows.map((row) => (
                <tr key={row.label}>
                  <th scope="row" className="num pr-4 text-left font-normal">{info?.rows === "stream" ? t(`flowsheet.ports.${row.label}`, { defaultValue: row.label }) : row.label}</th>
                  {row.values.map((v, k) => (
                    <td key={k} className="num pr-4 text-right">{show(step.table!.columns[k].name, step.table!.columns[k].unit, v).text}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </li>
  );
}
