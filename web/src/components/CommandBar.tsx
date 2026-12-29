import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, ClipboardList, ClipboardPaste, Copy, CopyPlus, Expand, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft, PanelRight, Settings2, Shapes, TriangleAlert, Trash2, Download, FileText, FileType, Grid3x3, StepForward, Tag, Waves, type LucideIcon } from "lucide-react";
import { SymbolMenu } from "@/flowsheet/SymbolMenu";
import { cn } from "@/lib/utils";
import { RunButton } from "@/results/RunButton";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { OVERLAYS, useWorkspace } from "@/state/workspace";
import type { Step } from "@/steps";
import { useCanvas } from "@/state/canvas";
import { useCompact } from "@/lib/useCompact";
import { FileMenu } from "./FileMenu";
import { WorkflowNav } from "./WorkflowNav";
import { OVERLAY_ICON } from "./overlayIcons";
import { useOutputCommands } from "./useOutputCommands";
import { commandButton, commands } from "@/lib/commands";

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex h-full shrink-0 flex-col justify-between border-r border-border px-3 pb-0.5 pt-1.5">
      <div className="flex items-center gap-1">{children}</div>
      <span aria-hidden className="text-center text-[10px] leading-3 text-muted">{label}</span>
    </div>
  );
}

function Tool({ icon: Icon, label, pressed, iconOnly, ...rest }: {
  icon: LucideIcon; label: string; iconOnly?: boolean; pressed?: boolean; disabled?: boolean; onClick: () => void; title?: string; "aria-description"?: string;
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
      <Icon aria-hidden className={cn("size-4 shrink-0", pressed ? "text-accent-strong" : "text-muted")} />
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
  const { selection } = useSelection();
  const output = useOutputCommands();
  const next = output(commands.next);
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

  const target = selection?.kind === "stream" ? [selection] : canvas?.selected ?? [];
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
          <Tool icon={StepForward} {...next} title={next.disabled ? next.title : t("command.next_help")} />
        </Group>
        {canvas && tab === "home" && (
          <>
            <Group label={t("studio.edit")}>
              <Tool icon={Copy} {...canvas.bind(commands.copy, canvas.selected)} />
              <Tool icon={ClipboardPaste} {...canvas.bind(commands.paste, undefined)} />
              <Tool icon={CopyPlus} {...canvas.bind(commands.duplicate, canvas.selected)} />
              <Tool icon={Trash2} {...canvas.bind(commands.remove, target)} />
            </Group>
            <Group label={t("steps.results")}>
              <Tool icon={Waves} {...commandButton(commands.streams, undefined, undefined)} />
              <Tool icon={ListChecks} {...commandButton(commands.units, undefined, undefined)} />
              <Tool icon={TriangleAlert} {...commandButton(commands.messages, undefined, undefined)} />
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
                    onClick={commandButton(commands.overlay, undefined, o).onClick} />
                );
              })}
              <Tool icon={Tag} {...commandButton(commands.names, undefined, undefined)} pressed={workspace.names} />
              <SymbolMenu />
            </Group>
            <Group label={t("ribbon.drawing")}>
              <Tool icon={Grid3x3} {...commandButton(commands.grid, undefined, undefined)} pressed={workspace.grid} />
              <Tool icon={Magnet} iconOnly {...commandButton(commands.snap, undefined, undefined)} pressed={workspace.snap} />
              <Tool icon={Map} iconOnly {...commandButton(commands.map, undefined, undefined)} pressed={workspace.map} />
              <Tool icon={Network} iconOnly {...canvas.bind(commands.arrange, undefined)} />
              <Tool icon={Expand} iconOnly {...canvas.bind(commands.fit, undefined)} />
            </Group>
            <Group label={t("ribbon.panels")}>
              {!compact && <Tool icon={PanelLeft} iconOnly {...commandButton(commands.explorer, undefined, undefined)} pressed={workspace.navOpen} />}
              <Tool icon={PanelBottom} iconOnly {...commandButton(commands.dock, undefined, undefined)} pressed={workspace.dockOpen} />
              <Tool icon={PanelRight} iconOnly pressed={canvas.sideOpen} {...canvas.bind(commands.side, undefined)} label={t("ribbon.right")} />
              <Tool icon={Maximize2} iconOnly {...canvas.bind(commands.focus, undefined)} />
            </Group>
          </>
        )}
        {canvas && tab === "context" && (
          <>
            <Group label={t("ribbon.open")}>
              <Tool icon={Settings2} {...canvas.bind(commands.settings, target)} />
              <Tool icon={ListChecks} {...canvas.bind(commands.results, target)} />
              {selection?.kind === "unit" && <Tool icon={Shapes} {...canvas.bind(commands.drawing, target)} />}
            </Group>
            <Group label={t("studio.edit")}>
              {selection?.kind === "unit" && <>
                <Tool icon={Copy} {...canvas.bind(commands.copy, canvas.selected)} />
                <Tool icon={CopyPlus} {...canvas.bind(commands.duplicate, canvas.selected)} />
              </>}
              <Tool icon={Trash2} {...canvas.bind(commands.remove, target)} />
            </Group>
          </>
        )}
        {tab === "home" && (
          <Group label={t("command.report")}>
            <Tool icon={Download} {...output(commands.csv)} label="CSV" />
            <Tool icon={FileText} {...output(commands.pdf)} label="PDF" />
            <Tool icon={FileType} {...output(commands.word)} label="Word" />
            <Tool icon={ClipboardList} {...output(commands.datasheets)} />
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
