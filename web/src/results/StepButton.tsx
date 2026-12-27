import { lazy, Suspense, useState } from "react";
import { useTranslation } from "react-i18next";
import { Info } from "lucide-react";
import type { Asked } from "./findStep";

// The equations of all steps are not part of the start of the app.
const StepWindow = lazy(() => import("./StepWindow").then((m) => ({ default: m.StepWindow })));

export interface StepProps {
  label: string;
  /** Asked for when the window opens. With more than one the reader chooses, as with the streams of a row. */
  results: () => Asked[];
  /** Name of the choice, and what it starts with. */
  choose?: string;
  first?: string;
}

/** The information button beside a result: opens the calculation step that gave the number (T1410). */
export function StepButton(props: StepProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const text = t("trace.ask", { label: props.label });
  return (
    <>
      <button type="button" aria-label={text} title={text} aria-haspopup="dialog" onClick={() => setOpen(true)}
        className="inline-flex size-6 shrink-0 items-center justify-center rounded-sm align-middle text-muted hover:bg-accent-soft hover:text-accent-strong">
        <Info aria-hidden className="size-3.5" />
      </button>
      {open && <Suspense><StepWindow {...props} onClose={() => setOpen(false)} /></Suspense>}
    </>
  );
}
