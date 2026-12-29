import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { PREVIEW_UNIT } from "@/lib/commands";
import { useRun } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Button } from "./ui/button";

export function SelectedRun() {
  const { t } = useTranslation();
  const { generation } = useFlowsheet();
  const { run, previewUnit, startUnit } = useRun();
  const [unit, select] = useState<string>();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const show = (event: Event) => select((event as CustomEvent<string>).detail);
    window.addEventListener(PREVIEW_UNIT, show);
    return () => window.removeEventListener(PREVIEW_UNIT, show);
  }, []);
  useEffect(() => { select(undefined); }, [generation]);
  useEffect(() => { if (unit) dialog.current?.showModal(); }, [unit]);
  if (!unit) return null;
  const plan = previewUnit(unit);
  const execute = async () => {
    dialog.current?.close();
    const outcome = await startUnit(unit);
    if (outcome !== "discarded") window.location.hash = outcome === "solved" ? "#/results/units" : "#/results/summary";
  };
  return <dialog ref={dialog} onClose={() => select(undefined)} className="quick-find p-4" aria-label={t("ribbon_extra.selected_run")}>
    <h2 className="font-semibold">{t("ribbon_extra.selected_run")} · {unit}</h2>
    {typeof plan === "string" ? <p className="my-3 text-warn-text" role="alert">{t(plan)}</p> : <>
      <p className="num my-3 break-words" dir="ltr">{plan.inlet} → <strong>{unit}</strong> → {plan.outlet}</p>
      <p className="text-sm text-muted">{t("scope.preview", plan)}</p>
    </>}
    <div className="mt-4 flex flex-wrap justify-end gap-2">
      <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("studio.close")}</Button>
      <Button disabled={typeof plan === "string" || run.state === "running"} onClick={execute}>{t("ribbon_extra.selected_run")}</Button>
    </div>
  </dialog>;
}
