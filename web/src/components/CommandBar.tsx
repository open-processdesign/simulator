import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, Undo2, Redo2, Magnet, Map, Droplets, Download, FileText, FileType, Gauge, Grid3x3, StepForward, Tag, Thermometer, Waves, type LucideIcon } from "lucide-react";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { useIssues } from "@/flowsheet/useIssues";
import { cn } from "@/lib/utils";
import { exportReport } from "@/report/export";
import { downloadCsv } from "@/results/csv";
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { OVERLAYS, setWorkspace, useWorkspace, type Overlay } from "@/state/workspace";
import type { Step } from "@/steps";
import { useUnits } from "@/units/UnitSetProvider";
import { goToNextInput, nextInput } from "./nextInput";

const OVERLAY_ICON: Record<Overlay, LucideIcon> = {
  temperature: Thermometer, pressure: Gauge, molar_flow: Waves, vapor_fraction: Droplets,
};

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex h-full shrink-0 flex-col justify-between border-r border-border px-3 pb-0.5 pt-1.5">
      <div className="flex items-center gap-1">{children}</div>
      <span aria-hidden className="text-center text-[10px] leading-3 text-muted">{label}</span>
    </div>
  );
}

function Tool({ icon: Icon, label, pressed, ...rest }: {
  icon: LucideIcon; label: string; pressed?: boolean; disabled?: boolean; onClick: () => void; title?: string;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      aria-pressed={pressed}
      {...rest}
      className={cn(
        "flex h-7 items-center gap-1.5 whitespace-nowrap rounded-sm px-2 text-xs disabled:cursor-not-allowed disabled:opacity-45",
        pressed ? "bg-accent-soft text-text" : "text-text enabled:hover:bg-surface-muted",
      )}
    >
      <Icon aria-hidden className={cn("size-4 shrink-0", pressed ? "text-accent" : "text-muted")} />
      <span>{label}</span>
    </button>
  );
}

/** Command bar under the title bar (T161): solve, what the flowsheet shows, reports. */
export function CommandBar({ step }: { step: Step }) {
  const { t, i18n } = useTranslation();
  const { doc, undo, redo, canUndo, canRedo, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const { setSelection } = useSelection();
  const units = useUnits();
  const workspace = useWorkspace();
  const ribbon = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  const [atEnd, setAtEnd] = useState(false);
  useEffect(() => {
    const el = ribbon.current!;
    const measure = () => {
      const remaining = el.scrollWidth - el.clientWidth - el.scrollLeft;
      setOverflow(el.scrollWidth > el.clientWidth + 2);
      setAtEnd(remaining < 3);
    };
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    el.querySelectorAll(":scope > div").forEach(child => observer.observe(child));
    el.addEventListener("scroll", measure);
    measure();
    return () => { observer.disconnect(); el.removeEventListener("scroll", measure); };
  }, [step, i18n.resolvedLanguage, readOnly]);
  const next = nextInput(doc, useIssues(doc));
  const lang = i18n.resolvedLanguage;
  const results = run.state === "done" && !stale ? run.results : null;

  return (
    <div ref={ribbon} role="toolbar" aria-label={t("command.label")}
      className="flex h-commandbar shrink-0 items-stretch overflow-x-auto border-b border-border bg-surface [scrollbar-width:none]">
      <Group label={t("command.solve")}>
        <RunButton size="sm" tour="run" />
        <Tool icon={StepForward} label={t("command.next")} title={t("command.next_help")} disabled={!next}
          onClick={() => next && goToNextInput(next, setSelection)} />
      </Group>
      {step === "flowsheet" && !readOnly && !doc.assignment && (
        <Group label={t("studio.edit")}>
          <Tool icon={Undo2} label={t("studio.undo")} title="Ctrl+Z" disabled={!canUndo} onClick={undo} />
          <Tool icon={Redo2} label={t("studio.redo")} title="Ctrl+Y" disabled={!canRedo} onClick={redo} />
        </Group>
      )}
      {step === "flowsheet" && (
        <Group label={t("studio.view")}>
          <Tool icon={Magnet} label={t("studio.snap")} pressed={workspace.snap} onClick={() => setWorkspace({ snap: !workspace.snap })} />
          <Tool icon={Map} label={t("studio.map")} pressed={workspace.map} onClick={() => setWorkspace({ map: !workspace.map })} />
        </Group>
      )}
      {step === "flowsheet" && (
        <Group label={t("command.show")}>
          {OVERLAYS.map((o) => {
            const on = workspace.overlays.includes(o);
            return (
              <Tool key={o} icon={OVERLAY_ICON[o]} label={t(`flowsheet.specs.${o}`)} pressed={on}
                onClick={() => setWorkspace({ overlays: OVERLAYS.filter((x) => (x === o ? !on : workspace.overlays.includes(x))) })} />
            );
          })}
          <Tool icon={Tag} label={t("command.names")} pressed={workspace.names} onClick={() => setWorkspace({ names: !workspace.names })} />
          <Tool icon={Grid3x3} label={t("command.grid")} pressed={workspace.grid} onClick={() => setWorkspace({ grid: !workspace.grid })} />
          <SymbolMenu />
        </Group>
      )}
      <Group label={t("command.report")}>
        <Tool icon={Download} label="CSV" title={t("csv.export")} disabled={!results}
          onClick={() => results && downloadCsv(doc, results, t, units, lang)} />
        <Tool icon={FileText} label="PDF" title={t("report.pdf")} disabled={!results}
          onClick={() => results && run.state === "done" && void exportReport("pdf", doc, results, run.issues, t, units, lang)} />
        <Tool icon={FileType} label="Word" title={t("report.docx")} disabled={!results}
          onClick={() => results && run.state === "done" && void exportReport("docx", doc, results, run.issues, t, units, lang)} />
      </Group>
      {overflow && <button type="button" className="ribbon-more" aria-label={t("studio.scroll")}
        title={t("studio.scroll")} onClick={() => {
          const el = ribbon.current!;
          el.scrollLeft = atEnd ? 0 : el.scrollLeft + el.clientWidth * 0.8;
        }}>
        {atEnd ? <ChevronLeft size={17} /> : <ChevronRight size={17} />}
      </button>}
    </div>
  );
}
