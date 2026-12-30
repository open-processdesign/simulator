import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { useRun } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { boundaryFor } from "@/state/selected";
import { issueText } from "@/flowsheet/SidePanel";
import { Button } from "./ui/button";

export function SelectedRun({ unit, close }: { unit: string; close: () => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, inspectUnit, startUnit } = useRun();
  const dialog = useRef<HTMLDialogElement>(null);
  const [answer, setAnswer] = useState<{ doc: typeof doc; inspect: typeof inspectUnit; issues?: EngineIssue[]; error?: string }>();
  const plan = boundaryFor(doc, unit);
  const current = answer?.doc === doc && answer.inspect === inspectUnit ? answer : undefined;
  const errors = current?.issues?.filter(i => i.severity === "error") ?? [];

  useEffect(() => { dialog.current?.showModal(); }, []);
  useEffect(() => {
    let active = true;
    void inspectUnit(unit).then(issues => {
      if (active && issues) setAnswer({ doc, inspect: inspectUnit, issues });
    }).catch(error => {
      if (active) setAnswer({ doc, inspect: inspectUnit, error: String(error) });
    });
    return () => { active = false; };
  }, [doc, unit, inspectUnit]);

  const execute = async () => {
    dialog.current?.close();
    const outcome = await startUnit(unit);
    if (outcome !== "discarded") window.location.hash = outcome === "solved" ? "#/results/units" : "#/results/summary";
  };
  return <dialog ref={dialog} onClose={close} className="quick-find p-4" aria-label={t("ribbon_extra.selected_run")}>
    <h2 className="font-semibold">{t("ribbon_extra.selected_run")} · {unit}</h2>
    {plan ? <>
      <p className="num my-3 break-words" dir="ltr">{plan.inlets.join(", ")} → <strong>{unit}</strong> → {plan.outlets.join(", ")}</p>
      {!current ? <p role="status">{t("run_identity.checking")}</p>
        : current.error || errors.length ? <div className="my-3 text-warn-text" role="alert">
          {current.error ?? errors.map((issue, index) => <p key={index}>{issueText(t, issue)}</p>)}
        </div> : <p className="text-sm text-muted">{t("scope.preview")}</p>}
    </> : <p role="alert">{t("scope.selection")}</p>}
    <div className="mt-4 flex flex-wrap justify-end gap-2">
      <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("studio.close")}</Button>
      <Button disabled={!plan || !current?.issues || errors.length > 0 || run.state === "running"} onClick={execute}>{t("ribbon_extra.selected_run")}</Button>
    </div>
  </dialog>;
}
