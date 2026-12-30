import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ScopeSelection } from "@/engine/protocol";
import { useRun, type ScopePreview } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { issueText } from "@/flowsheet/SidePanel";
import { commandButton, commands } from "@/lib/commands";
import { Button } from "./ui/button";

export function SelectedRun({ initial, close }: { initial: ScopeSelection & { command: string }; close: () => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, inspectScope, startScope } = useRun();
  const dialog = useRef<HTMLDialogElement>(null);
  const [selection, setSelection] = useState<ScopeSelection>(initial);
  const [answer, setAnswer] = useState<{
    doc: typeof doc; selection: ScopeSelection; inspect: typeof inspectScope; preview?: ScopePreview; error?: string;
  }>();
  const current = answer?.doc === doc && answer.selection === selection && answer.inspect === inspectScope ? answer : undefined;
  const preview = current?.preview;
  const plan = preview?.plan;
  const errors = preview?.issues.filter(i => i.severity === "error") ?? [];
  const expanded = preview?.expansion;
  const label = t(selection === initial ? initial.command : commands.runGroup.name);

  useEffect(() => { dialog.current?.showModal(); }, []);
  useEffect(() => {
    let active = true;
    const { unit_ids, direction } = selection;
    void inspectScope({ unit_ids, direction }).then(preview => {
      if (active && preview) setAnswer({ doc, selection, inspect: inspectScope, preview });
    }).catch(error => {
      if (active) setAnswer({ doc, selection, inspect: inspectScope, error: String(error) });
    });
    return () => { active = false; };
  }, [doc, selection, inspectScope]);

  const execute = async () => {
    if (!preview) return;
    dialog.current?.close();
    const outcome = await startScope(preview);
    if (outcome !== "discarded") window.location.hash = outcome === "solved" ? "#/results/units" : "#/results/summary";
  };
  const expand = commandButton(commands.expandScope, {
    ready: true, busy: run.state === "running",
    action: () => { if (expanded?.length) setSelection({ unit_ids: expanded }); },
  }, undefined);
  return <dialog ref={dialog} onClose={close} className="quick-find max-h-[85dvh] overflow-auto p-4" aria-label={label}>
    <h2 className="font-semibold">{label}</h2>
    {plan && <>
      <p className="num my-3 break-words" dir="ltr">
        {plan.inlets.map(inlet => inlet.stream).join(", ")} {"\u2192"} <strong>{plan.units.join(" \u2192 ")}</strong> {"\u2192"} {plan.outlets.join(", ")}
      </p>
      <ul className="my-3 break-words text-sm">
        {plan.inlets.map(({ stream, source, kind }) => <li key={stream}>
          <bdi>{stream} {"\u2190"} {source}</bdi> <span className="text-muted">({t("scope_run." + kind)})</span>
        </li>)}
      </ul>
    </>}
    {!current ? <p role="status">{t("run_identity.checking")}</p>
      : current.error || errors.length ? <div className="my-3 break-words text-warn-text" role="alert">
        {current.error ?? errors.map((issue, index) => <p key={index}>{issueText(t, issue)}</p>)}
      </div> : <p className="text-sm text-muted">{t("scope.preview")}</p>}
    <div className="mt-4 flex flex-wrap justify-end gap-2">
      <Button variant="secondary" onClick={() => dialog.current?.close()}>{t("studio.close")}</Button>
      {expanded && expanded.length > 0 && <Button variant="secondary" disabled={expand.disabled} onClick={expand.onClick}>{expand.label}</Button>}
      <Button disabled={!plan || !preview || errors.length > 0 || run.state === "running"} onClick={execute}>{label}</Button>
    </div>
  </dialog>;
}
