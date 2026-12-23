import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
<<<<<<< ours
import { ChevronLeft, ChevronRight, ClipboardList, ClipboardPaste, Copy, CopyPlus, Expand, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft, PanelRight, Settings2, Shapes, TriangleAlert, Trash2, Droplets, Download, FileText, FileType, Gauge, Grid3x3, StepForward, Tag, Thermometer, Waves, type LucideIcon } from "lucide-react";
||||||| base
import { ChevronLeft, ChevronRight, ClipboardPaste, Copy, CopyPlus, Expand, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft, PanelRight, Settings2, Shapes, TriangleAlert, Trash2, Droplets, Download, FileText, FileType, Gauge, Grid3x3, StepForward, Tag, Thermometer, Waves, type LucideIcon } from "lucide-react";
=======
import { ChevronLeft, ChevronRight, ClipboardPaste, Copy, CopyPlus, Expand, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft, PanelRight, Settings2, Shapes, TriangleAlert, Trash2, Download, FileText, FileType, Grid3x3, StepForward, Tag, Waves, type LucideIcon } from "lucide-react";
>>>>>>> theirs
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { useIssues } from "@/flowsheet/useIssues";
import { cn } from "@/lib/utils";
<<<<<<< ours
import { exportDatasheets, exportReport } from "@/report/export";
import { downloadCsv } from "@/results/csv";
||||||| base
import { exportReport } from "@/report/export";
import { downloadCsv } from "@/results/csv";
=======
>>>>>>> theirs
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { OVERLAYS, type DockTab, setWorkspace, useWorkspace } from "@/state/workspace";
import type { Step } from "@/steps";
import { useCanvas } from "@/state/canvas";
import { useCompact } from "@/lib/useCompact";
import { FileMenu } from "./FileMenu";
import { WorkflowNav } from "./WorkflowNav";
import { OVERLAY_ICON } from "./overlayIcons";
import { useExports } from "./useExports";
import { goToNextInput, nextInput } from "./nextInput";

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex h-full shrink-0 flex-col justify-between border-r border-border px-3 pb-0.5 pt-1.5">
      <div className="flex items-center gap-1">{children}</div>
      <span aria-hidden className="text-center text-[10px] leading-3 text-muted">{label}</span>
    </div>
  );
}

function Tool({ icon: Icon, label, pressed, iconOnly, ...rest }: {
  icon: LucideIcon; label: string; iconOnly?: boolean; pressed?: boolean; disabled?: boolean; onClick: () => void; title?: string;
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
      {!iconOnly && <span>{label}</span>}
    </button>
  );
}

type RibbonTab = "home" | "view" | "context";

/**
 * Ribbon (T170): File, Home and View, and a tab for the selected unit or stream while there is one.
 * Run and the next missing input stay in place on every tab.
 */
export function CommandBar({ step, onStepChange }: { step: Step; onStepChange: (step: Step) => void }) {
  const { t, i18n } = useTranslation();
  const { doc, readOnly: shared } = useFlowsheet();
  const readOnly = shared || !!doc.assignment;
  const { selection, setSelection } = useSelection();
  const exports = useExports();
  const workspace = useWorkspace();
  const compact = useCompact();
  const { actions, focus } = useCanvas();
  const [wanted, setWanted] = useState<RibbonTab>("home");
  const ribbon = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  const [atEnd, setAtEnd] = useState(false);

  const canvas = step === "flowsheet" ? actions : null;
  const tabs: RibbonTab[] = canvas ? ["home", "view", ...(selection ? ["context" as const] : [])] : ["home"];
  const tab = tabs.includes(wanted) ? wanted : "home";
  const lang = i18n.resolvedLanguage;

  useEffect(() => {
    const el = ribbon.current;
    if (!el) return;
    const measure = () => {
      setOverflow(el.scrollWidth > el.clientWidth + 2);
      setAtEnd(el.scrollWidth - el.clientWidth - el.scrollLeft < 3);
    };
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    el.querySelectorAll(":scope > div").forEach((child) => observer.observe(child));
    el.addEventListener("scroll", measure);
    measure();
    return () => { observer.disconnect(); el.removeEventListener("scroll", measure); };
  }, [step, tab, lang, readOnly, focus]);

  const next = nextInput(doc, useIssues(doc));
  const dock = (dockTab: DockTab) => setWorkspace({ dockTab, dockOpen: true });
  if (focus) return null;

  return (
    <>
      <div className="ribbon-tabs flex h-[30px] shrink-0 bg-chrome">
        <FileMenu />
        <div className="flex min-w-0 flex-1 items-stretch overflow-x-auto [scrollbar-width:none]">
          {compact && <WorkflowNav current={step} onChange={onStepChange} layout="row" />}
          <div role="tablist" aria-label={t("command.label")} className="flex">
            {tabs.map((key) => (
              <button key={key} type="button" role="tab" aria-selected={key === tab} onClick={() => setWanted(key)}
                className={cn("whitespace-nowrap border-t-2 px-4 text-sm",
                  key === tab ? "border-accent bg-surface font-medium text-text"
                    : key === "context" ? "border-chrome-accent text-chrome-accent hover:bg-chrome-raised"
                    : "border-transparent text-chrome-text hover:bg-chrome-raised")}>
                {key === "context" ? t(`ribbon.${selection!.kind}`, { id: selection!.id }) : t(`ribbon.${key}`)}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div ref={ribbon} role="toolbar" aria-label={t("command.label")}
        className="flex h-commandbar shrink-0 items-stretch overflow-x-auto border-b border-border bg-surface [scrollbar-width:none]">
        <Group label={t("command.solve")}>
          <RunButton size="sm" tour="run" />
          <Tool icon={StepForward} label={t("command.next")} title={t("command.next_help")} disabled={!next}
            onClick={() => next && goToNextInput(next, setSelection)} />
        </Group>
        {canvas && tab === "home" && (
          <>
            <Group label={t("studio.edit")}>
              <Tool icon={Copy} label={t("menu.copy")} title="Ctrl+C" disabled={readOnly || !canvas.selected.length} onClick={canvas.copy} />
              <Tool icon={ClipboardPaste} label={t("menu.paste")} title="Ctrl+V" disabled={readOnly || !canvas.canPaste} onClick={canvas.paste} />
              <Tool icon={CopyPlus} label={t("menu.duplicate")} title="Ctrl+D" disabled={readOnly || !canvas.selected.length} onClick={canvas.duplicate} />
              <Tool icon={Trash2} label={t("menu.delete")} title="Delete" disabled={readOnly || (!canvas.selected.length && !selection)} onClick={canvas.remove} />
            </Group>
            <Group label={t("steps.results")}>
              <Tool icon={Waves} label={t("dock.streams")} onClick={() => dock("streams")} />
              <Tool icon={ListChecks} label={t("dock.units")} onClick={() => dock("units")} />
              <Tool icon={TriangleAlert} label={t("dock.messages")} onClick={() => dock("messages")} />
            </Group>
          </>
        )}
        {canvas && tab === "view" && (
          <>
            <Group label={t("command.show")}>
              {OVERLAYS.map((o) => {
                const on = workspace.overlays.includes(o);
                return (
                  <Tool key={o} icon={OVERLAY_ICON[o]} label={t(`flowsheet.specs.${o}`)} pressed={on}
                    onClick={() => setWorkspace({ overlays: OVERLAYS.filter((x) => (x === o ? !on : workspace.overlays.includes(x))) })} />
                );
              })}
              <Tool icon={Tag} label={t("command.names")} pressed={workspace.names} onClick={() => setWorkspace({ names: !workspace.names })} />
              <SymbolMenu />
            </Group>
            <Group label={t("ribbon.drawing")}>
              <Tool icon={Grid3x3} label={t("command.grid")} pressed={workspace.grid} onClick={() => setWorkspace({ grid: !workspace.grid })} />
              <Tool icon={Magnet} iconOnly label={t("studio.snap")} pressed={workspace.snap} onClick={() => setWorkspace({ snap: !workspace.snap })} />
              <Tool icon={Map} iconOnly label={t("studio.map")} pressed={workspace.map} onClick={() => setWorkspace({ map: !workspace.map })} />
              <Tool icon={Network} iconOnly label={t("studio.arrange")} disabled={readOnly || !doc.units.length} onClick={canvas.arrange} />
              <Tool icon={Expand} iconOnly label={t("studio.fit")} onClick={canvas.fit} />
            </Group>
            <Group label={t("ribbon.panels")}>
              {!compact && <Tool icon={PanelLeft} iconOnly label={t("explorer.title")} pressed={workspace.navOpen} onClick={() => setWorkspace({ navOpen: !workspace.navOpen })} />}
              <Tool icon={PanelBottom} iconOnly label={t("dock.label")} pressed={workspace.dockOpen} onClick={() => setWorkspace({ dockOpen: !workspace.dockOpen })} />
              <Tool icon={PanelRight} iconOnly label={t("ribbon.right")} pressed={canvas.sideOpen} onClick={canvas.toggleSide} />
              <Tool icon={Maximize2} iconOnly label={t("studio.focus")} onClick={canvas.toggleFocus} />
            </Group>
          </>
        )}
        {canvas && tab === "context" && (
          <>
            <Group label={t("ribbon.open")}>
              <Tool icon={Settings2} label={t("menu.settings")} onClick={canvas.settings} />
              <Tool icon={ListChecks} label={t("menu.results")} disabled={!exports} onClick={canvas.results} />
              {selection?.kind === "unit" && <Tool icon={Shapes} label={t("menu.drawing")} onClick={canvas.drawing} />}
            </Group>
            <Group label={t("studio.edit")}>
              {selection?.kind === "unit" && <>
                <Tool icon={Copy} label={t("menu.copy")} title="Ctrl+C" disabled={readOnly} onClick={canvas.copy} />
                <Tool icon={CopyPlus} label={t("menu.duplicate")} title="Ctrl+D" disabled={readOnly} onClick={canvas.duplicate} />
              </>}
              <Tool icon={Trash2} label={t("menu.delete")} title="Delete" disabled={readOnly} onClick={canvas.remove} />
            </Group>
          </>
        )}
        {tab === "home" && (
          <Group label={t("command.report")}>
<<<<<<< ours
            <Tool icon={Download} label="CSV" title={t("csv.export")} disabled={!results}
              onClick={() => results && downloadCsv(doc, results, t, units, lang)} />
            <Tool icon={FileText} label="PDF" title={t("report.pdf")} disabled={!results}
              onClick={() => results && run.state === "done" && void exportReport("pdf", doc, results, run.issues, t, units, lang)} />
            <Tool icon={FileType} label="Word" title={t("report.docx")} disabled={!results}
              onClick={() => results && run.state === "done" && void exportReport("docx", doc, results, run.issues, t, units, lang)} />
            <Tool icon={ClipboardList} label={t("datasheet.button")} title={t("datasheet.all")} disabled={!results}
              onClick={() => results && run.state === "done" && void exportDatasheets(doc, results, run.issues, t, units, lang)} />
||||||| base
            <Tool icon={Download} label="CSV" title={t("csv.export")} disabled={!results}
              onClick={() => results && downloadCsv(doc, results, t, units, lang)} />
            <Tool icon={FileText} label="PDF" title={t("report.pdf")} disabled={!results}
              onClick={() => results && run.state === "done" && void exportReport("pdf", doc, results, run.issues, t, units, lang)} />
            <Tool icon={FileType} label="Word" title={t("report.docx")} disabled={!results}
              onClick={() => results && run.state === "done" && void exportReport("docx", doc, results, run.issues, t, units, lang)} />
=======
            <Tool icon={Download} label="CSV" title={t("csv.export")} disabled={!exports} onClick={() => exports?.csv()} />
            <Tool icon={FileText} label="PDF" title={t("report.pdf")} disabled={!exports} onClick={() => exports?.report("pdf")} />
            <Tool icon={FileType} label="Word" title={t("report.docx")} disabled={!exports} onClick={() => exports?.report("docx")} />
>>>>>>> theirs
          </Group>
        )}
        {overflow && <button type="button" className="ribbon-more" aria-label={t("studio.scroll")}
          title={t("studio.scroll")} onClick={() => {
            const el = ribbon.current!;
            el.scrollLeft = atEnd ? 0 : el.scrollLeft + el.clientWidth * 0.8;
          }}>
          {atEnd ? <ChevronLeft size={17} /> : <ChevronRight size={17} />}
        </button>}
      </div>
    </>
  );
}
