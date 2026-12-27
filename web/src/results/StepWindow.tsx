import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { findStep } from "./findStep";
import type { StepProps } from "./StepButton";
import { TraceStepView, TraceView } from "./TraceView";

/** The calculation step of one result, with all steps of its place behind a fold (T1410). */
export function StepWindow({ label, results: list, choose, first, onClose }: StepProps & { onClose: () => void }) {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const [chosen, setChosen] = useState(first);
  const [all, setAll] = useState(false);
  useEffect(() => { dialog.current?.showModal(); }, []);
  const results = list();
  const asked = results.find((r) => r.id === chosen) ?? results[0];
  const found = findStep(asked);
  // Without a step of its own, a result still comes from somewhere: the steps of the first source that has any.
  const place = found?.source ?? asked.sources.find((s) => s.trace);
  return (
    <dialog ref={dialog} aria-labelledby={title} onClose={onClose} onKeyDown={(e) => e.stopPropagation() /* Escape closes this window alone */}
      className="m-auto max-h-[88dvh] w-[min(42rem,94vw)] flex-col overflow-hidden whitespace-normal rounded-md border border-border bg-surface text-left font-sans text-sm font-normal text-text shadow-[var(--opd-shadow)] open:flex">
      <header className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
        <h2 id={title} className="font-semibold">{t("trace.ask", { label })}</h2>
        <button type="button" aria-label={t("studio.close")} className="flex size-6 shrink-0 items-center justify-center" onClick={() => dialog.current?.close()}><X aria-hidden size={18} /></button>
      </header>
      <div className="flex min-h-0 flex-col gap-3 overflow-auto p-4">
        {results.length > 1 && (
          <label className="flex flex-wrap items-center gap-2 text-muted">
            {choose ?? t("trace.which")}
            <select value={asked.id} onChange={(e) => setChosen(e.target.value)} className="h-7 max-w-full rounded-sm border border-border-strong bg-surface px-1.5 text-text">
              {results.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
            </select>
          </label>
        )}
        {asked.entered && <p>{t("trace.entered")}</p>}
        {found ? (
          <>
            {!asked.entered && <p className="text-muted">{t("trace.place", { n: found.index + 1, count: found.trace.steps.length, id: found.source.label })}</p>}
            <ol><TraceStepView step={found.trace.steps[found.index]} n={found.index + 1} place={found.source.label} findings={[]} /></ol>
          </>
        ) : !asked.entered && <p>{t(asked.needsRun ? "trace.needs_run" : "trace.no_step")}</p>}
        {place?.trace && (found ? place.trace.steps.length > 1 : true) && (
          <details key={place.label} onToggle={(e) => setAll(e.currentTarget.open)}>
            <summary className="cursor-pointer text-accent-strong">{t("trace.all_steps", { id: place.label })}</summary>
            {all && <div className="mt-2"><TraceView id={place.label} trace={place.trace} /></div>}
          </details>
        )}
      </div>
    </dialog>
  );
}
