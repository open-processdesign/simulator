import { useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { CaseList } from "@/evidence/CaseList";
import { useEvidence } from "@/evidence/load";
import { useEvidenceWords } from "@/evidence/words";
import type { Flowsheet } from "@/opd/types";
import { useRun, type RunResults, type TraceStep } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { METHODS, SOURCES, type Method, type MethodLimit } from "@/thermo/methods";
import { useUnits } from "@/units/UnitSetProvider";
import { LIMIT_REFERENCES, stepNotes } from "./stepLimits";
import { traceLabel, traceValue } from "./traceValue";

const MANUAL = "https://github.com/open-processdesign/simulator/blob/main/docs/THEORY";

/** Range of use and other ways of one step, behind a fold (T1411). */
export function StepNotes({ step, place }: { step: TraceStep; /** Id of the trace: a unit can have a property method of its own. */ place?: string }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)} className="text-sm">
      <summary className="w-fit cursor-pointer text-accent-strong">{t("trace.notes.title")}</summary>
      {open && <Notes step={step} place={place} />}
    </details>
  );
}

function Notes({ step, place }: { step: TraceStep; place?: string }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.resolvedLanguage;
  const units = useUnits();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const results = run.state === "done" && run.converged ? run.results : null;
  // Cases are compared with units, not with costs or streams: only a step of the solution of a unit has them.
  const ofUnit = !!place && !!results?.traces?.[place]?.steps.includes(step);
  const notes = stepNotes(step.key);
  const used = doc.units.find((u) => u.id === place)?.thermo?.package ?? doc.thermo.package;
  const method = notes?.method ? METHODS.find((m) => m.id === used) : undefined;
  const ranges = Object.entries(step.limits ?? {}).map(([name, [low, high]]) => {
    const { value, unit } = step.values![name], show = (v: number) => traceValue(name, unit, v, units, lang);
    return { name, inside: value >= low && value <= high,
      text: t("trace.notes.range", { name: traceLabel(t, name), low: show(low).text, high: show(high).text, unit: show(low).unit, value: show(value).text }) };
  });
  const limits = notes?.limits ?? [], others = notes?.others ?? [];
  const reference = (key: string) => (LIMIT_REFERENCES[key] ? t(`trace.refs.${LIMIT_REFERENCES[key]}`) : (
    <a className="underline" target="_blank" rel="noreferrer" href={`${MANUAL}_UNITS${lang === "tr" ? ".tr" : ""}.md`}>{t("trace.notes.manual")}</a>));
  return (
    <div className="mt-2 flex flex-col gap-3 border-l-2 border-border pl-3">
      <section>
        <h4 className="font-medium">{t("trace.notes.limits")}</h4>
        <ul className="mt-1 flex flex-col gap-1.5">
          {ranges.map((r) => <li key={r.name}>{r.text} {!r.inside && <strong className="font-medium text-warn-text">{t("trace.notes.outside")}</strong>}</li>)}
          {notes?.exact && <li>{t("trace.notes.exact")}</li>}
          {limits.map((key) => <li key={key}>{t(`trace.limits.${key}`)} <span className="text-xs text-muted">{reference(key)}</span></li>)}
          {method && <MethodLimits method={method} />}
          {!notes?.exact && !limits.length && !ranges.length && !method && <li>{t("trace.notes.unknown")}</li>}
        </ul>
      </section>
      <section>
        <h4 className="font-medium">{t("trace.notes.others")}</h4>
        <ul className="mt-1 flex flex-col gap-1.5">
          {others.map((key) => <li key={key}>{t(`trace.others.${key}`)}</li>)}
          {method && <li>{t("trace.notes.method", { id: used, others: METHODS.filter((m) => m.id !== used).map((m) => m.id).join(", ") })}</li>}
          {!others.length && !method && <li>{t("trace.notes.no_others")}</li>}
        </ul>
      </section>
      <section>
        <h4 className="font-medium">{t("trace.notes.cases")}</h4>
        {ofUnit && !stale ? <StepCases doc={doc} results={results!} unit={place!} /> : <p className="mt-1">{t(ofUnit ? "trace.notes.cases_stale" : "trace.notes.cases_units")}</p>}
      </section>
    </div>
  );
}

/** Published cases of the unit whose step this is, and of its phase equilibrium (T1401). */
function StepCases({ doc, results, unit }: { doc: Flowsheet; results: RunResults; unit: string }) {
  const { t } = useTranslation();
  const words = useEvidenceWords();
  const state = useEvidence(doc, results);
  if (state?.error) return <p className="mt-1">{t("evidence.panel.failed", { error: state.error })}</p>;
  if (!state?.evidence) return <p role="status" className="mt-1 text-muted">{t("evidence.panel.loading")}</p>;
  return (
    <ul className="mt-1 flex flex-col gap-2">
      {state.evidence.items.filter((x) => x.unit === unit).map((x) => (
        <li key={x.subject} className="flex flex-col gap-1">
          <p>{words.itemName(x)}: {t(`evidence.match.verdicts.${x.verdict}`)}</p>
          {x.verdict === "none" ? <p className="text-muted">{words.without(x).join(" ")}</p> : <CaseList cases={x.cases} />}
        </li>
      ))}
    </ul>
  );
}

/** What the property method cannot describe or describes poorly, from the one file that the engine reads too (T1412). */
function MethodLimits({ method: { id, range, limits } }: { method: Method }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const show = (kind: string, value: number) => formatNumber(units.toDisplay(kind, value), i18n.resolvedLanguage, 0);
  const parts = [
    range.temperature && t("trace.notes.method_range", { id, low: show("temperature", range.temperature[0]), high: show("temperature", range.temperature[1]), unit: units.unit("temperature") }),
    range.pressure_max && t("trace.notes.method_pressure", { high: show("pressure", range.pressure_max), unit: units.unit("pressure") }),
  ].filter(Boolean);
  const text = (l: MethodLimit) => t(`trace.method_limits.${l.code}`, { percent: l.percent, pressure: l.pressure_max && `${show("pressure", l.pressure_max)} ${units.unit("pressure")}` });
  // A limit can stand twice, once for named components and once for a family; the first one is the stronger.
  const once = limits.filter((l, k) => limits.findIndex((m) => m.code === l.code) === k);
  return (
    <>
      <li>{parts.length ? <>{parts.join(", ")} <Source id={range.source!} /></> : t("trace.notes.method_none", { id })}</li>
      {(["cannot", "approximate"] as const).map((effect) => once.some((l) => l.effect === effect) && (
        <li key={effect}>{id}, {t(`trace.notes.${effect}`)}:
          <ul className="mt-1 list-disc pl-5">{once.filter((l) => l.effect === effect).map((l) => <li key={l.code}>{text(l)} <Source id={l.source} /></li>)}</ul>
        </li>
      ))}
    </>
  );
}

function Source({ id }: { id: string }) {
  const { text, url } = SOURCES[id];
  return <span className="text-xs text-muted">{url ? <a className="underline" href={url} target="_blank" rel="noreferrer">{text}</a> : text}</span>;
}
