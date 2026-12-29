import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { START_TOUR } from "@/lib/commands";
export { START_TOUR } from "@/lib/commands";

/**
 * First-run tour (T134, D054): a short, skippable walk through the usual way through a case
 * on the flash-drum example. Shown once per browser on an empty process; File → Take the tour
 * starts it again. A docked card (not a modal), so the app stays usable during the tour.
 */
export const TOUR_KEY = "opd.tour";

interface TourStep { key: string; target: string; view: string }

export const TOUR_STEPS: TourStep[] = [
  { key: "canvas", target: "canvas", view: "flowsheet" },
  { key: "components", target: "components", view: "components" },
  { key: "thermo", target: "thermo", view: "thermo" },
  { key: "run", target: "run", view: "flowsheet" },
  { key: "results", target: "results", view: "results" },
];

// The example opens in a tab of its own when there is work, which mounts a new Tour; this hands the first step over.
let handedOver = false;

function remember(value: "done" | "skipped") {
  try { window.localStorage.setItem(TOUR_KEY, value); } catch { /* storage blocked */ }
}

function seen(): boolean {
  try { return window.localStorage.getItem(TOUR_KEY) !== null; } catch { return true; }
}

export function Tour() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const documents = useDocuments();
  const { setSelection } = useSelection();
  // -1: welcome card; 0…n-1: steps; null: hidden.
  const [step, setStep] = useState<number | null>(() => handedOver ? 0 :
    !seen() && doc.units.length === 0 && !readOnly && !doc.assignment && !window.location.hash.includes("share=") ? -1 : null);

  useEffect(() => { handedOver = false; }, []);
  useEffect(() => {
    const start = () => setStep(-1);
    window.addEventListener(START_TOUR, start);
    return () => window.removeEventListener(START_TOUR, start);
  }, []);

  const current = step !== null && step >= 0 ? TOUR_STEPS[step] : null;
  useEffect(() => {
    if (!current) return;
    if (window.location.hash !== `#/${current.view}`) window.location.hash = `#/${current.view}`;
    let el: Element | null = null;
    const mark = () => {
      el?.removeAttribute("data-tour-active");
      el = document.querySelector(`[data-tour="${current.target}"]`);
      el?.setAttribute("data-tour-active", "");
    };
    const timer = setTimeout(mark, 0); // after the view has rendered
    return () => { clearTimeout(timer); el?.removeAttribute("data-tour-active"); };
  }, [current]);

  const close = useCallback((how: "done" | "skipped") => { remember(how); setStep(null); }, []);

  const begin = () => {
    const example = flash as Flowsheet;
    const hasWork = doc.components.length > 0 || doc.units.length > 0;
    if (hasWork && documents) {
      handedOver = true;
      documents.open([structuredClone(example)]);
      return;
    }
    if (!hasWork || window.confirm(t("file.confirm_replace", { name: doc.name }))) {
      dispatch({ type: "replace", doc: structuredClone(example) });
      setSelection(null);
    }
    setStep(0);
  };

  if (step === null) return null;
  const last = step === TOUR_STEPS.length - 1;
  return (
    <section data-welcome={step === -1 && doc.units.length > 0} role="dialog" aria-modal="false" aria-labelledby="tour-title"
      className="fixed bottom-12 right-4 z-40 flex w-80 flex-col gap-2 rounded-md border border-border bg-surface p-4 text-sm shadow-[var(--opd-shadow)]">
      {step === -1 ? (
        <>
          <h2 id="tour-title" className="font-semibold">{t("tour.welcome_title")}</h2>
          <p className="text-muted">{t("tour.welcome_text")}</p>
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="secondary" onClick={() => close("skipped")}>{t("tour.skip")}</Button>
            <Button size="sm" onClick={begin}>{t("tour.start")}</Button>
          </div>
        </>
      ) : (
        <>
          <p className="num text-xs text-subtle">{t("tour.progress", { n: step + 1, total: TOUR_STEPS.length })}</p>
          <h2 id="tour-title" className="font-semibold">{t(`tour.steps.${current!.key}.title`)}</h2>
          <p className="text-muted">{t(`tour.steps.${current!.key}.text`)}</p>
          <div className="flex items-center gap-2">
            <button type="button" className="mr-auto text-xs text-muted underline" onClick={() => close("skipped")}>{t("tour.skip")}</button>
            {step > 0 && <Button size="sm" variant="secondary" onClick={() => setStep(step - 1)}>{t("tour.back")}</Button>}
            <Button size="sm" onClick={() => (last ? close("done") : setStep(step + 1))}>{last ? t("tour.finish") : t("tour.next")}</Button>
          </div>
        </>
      )}
    </section>
  );
}
