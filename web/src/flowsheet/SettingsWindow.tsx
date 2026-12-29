import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import type { Stream } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import type { SettingsTab, SettingsTarget } from "@/state/SelectionProvider";
import { StreamInputs } from "./SidePanel";
import { EquipmentWindow } from "./window/EquipmentWindow";
import { ResultRows } from "./window/ResultRows";
import { Sections, WindowFrame } from "./window/WindowFrame";

interface Props {
  target: SettingsTarget;
  issues: EngineIssue[] | null;
  onClose: () => void;
  onTab: (tab: SettingsTab) => void;
}

/**
 * Settings of one unit or stream in a window over the flowsheet (T169), opened with a double click
 * or from the right-click menu. Changes apply at once, as in the side panel, and can be undone.
 */
export function SettingsWindow({ target, issues, onClose, onTab }: Props) {
  const { doc } = useFlowsheet();
  const unit = target.kind === "unit" ? doc.units.find((u) => u.id === target.id) : undefined;
  const stream = target.kind === "stream" ? doc.streams.find((s) => s.id === target.id) : undefined;
  const gone = !unit && !stream;
  // The unit was deleted, or undone, while its window was open.
  useEffect(() => { if (gone) onClose(); }, [gone, onClose]);
  if (unit) return <EquipmentWindow key={unit.type} unit={unit} issues={issues} tab={target.tab} onTab={onTab} onClose={onClose} />;
  return stream ? <StreamWindow stream={stream} tab={target.tab} onTab={onTab} onClose={onClose} /> : null;
}

function StreamWindow({ stream, tab, onTab, onClose }: { stream: Stream; tab?: SettingsTab } & Pick<Props, "onTab" | "onClose">) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => { root.current?.focus(); }, [stream.id]);
  // Only the stream of a feed has inputs; every other one is calculated.
  const keys = [...(doc.units.find((u) => u.id === stream.from.unit)?.type === "feed" ? ["inputs" as const] : []), "results" as const];
  const shown = keys.find((key) => key === tab) ?? keys[0];
  return (
    <WindowFrame ref={root} label={t("settings.title", { id: stream.id })} title={stream.id} subtitle={t("flowsheet.from_to", { from: stream.from.unit, to: stream.to.unit })} onClose={onClose}
      tabs={<Sections shown={shown} onShow={onTab} of={keys.map((key) => ({ key, name: t(`panel.${key}`) }))} />}
      bar={<span className="text-xs text-muted">{readOnly ? "" : t("settings.applied")}</span>}>
      <div role="tabpanel">
        {shown === "inputs" ? <fieldset disabled={readOnly} className="min-w-0"><StreamInputs stream={stream} /></fieldset>
          : <ResultRows results={run.state === "done" && !stale ? run.results ?? null : null} streamId={stream.id} />}
      </div>
    </WindowFrame>
  );
}
