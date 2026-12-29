import { useEffect, useRef, useState, type PointerEvent } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { emptyInput } from "@/components/nextInput";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { usePhone } from "@/lib/useCompact";
import { UnitResultList, unitSteps } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import type { SettingsTab, SettingsTarget } from "@/state/SelectionProvider";
import { UnitSymbol, symbolKey } from "./icons";
import { FeedWindow } from "./FeedWindow";
import { isCommonInput, missingInputs } from "./missingInputs";
import { pictureOf } from "./pictures";
import { StreamInputs, StreamResults, UnitInputs, UnitIssues, UnitSpecific, hasSpecific } from "./SidePanel";
import { SymbolChoice, currentSubtype } from "./SymbolPicker";

const WIDTH = 460;

/** A touch screen opens its keyboard with the cursor. */
const touch = () => typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;

/**
 * Settings of one unit or stream in a window over the flowsheet (T169), opened with a double click
 * or from the right-click menu. It does not block the flowsheet and can be moved by its title.
 * While a unit misses a required input it opens there, with the cursor in the first empty one (T1309).
 * On a phone it fills the screen (T172). Changes apply at once, as in the side panel, and can be undone.
 */
export function SettingsWindow({ target, issues, onClose, onTab }: {
  target: SettingsTarget;
  issues: EngineIssue[] | null;
  onClose: () => void;
  onTab: (tab: SettingsTab) => void;
}) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const phone = usePhone();
  const root = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState(() => ({ left: Math.max(8, (window.innerWidth - WIDTH) / 2), top: Math.max(8, window.innerHeight * 0.14) }));
  const results = run.state === "done" && !stale ? run.results : null;
  const unit = target.kind === "unit" ? doc.units.find((u) => u.id === target.id) : undefined;
  const stream = target.kind === "stream" ? doc.streams.find((s) => s.id === target.id) : undefined;
  const item = unit ?? stream;

  // Read once, when the window opens for this unit: entering the last value must not turn the page.
  const missingNow = () => (unit && !target.tab ? missingInputs(unit, doc, issues) : []);
  const [opened, setOpened] = useState(() => ({ target, missing: missingNow() }));
  if (opened.target !== target) setOpened({ target, missing: target.tab ? opened.missing : missingNow() });
  const { missing } = opened;

  useEffect(() => { root.current?.focus(); }, [target.kind, target.id]);
  useEffect(() => {
    const input = root.current && missing.length ? emptyInput([root.current], missing) : undefined;
    input?.scrollIntoView?.({ block: "center" });
    if (!phone && !touch()) input?.focus({ preventScroll: true });
  }, [missing]); // eslint-disable-line react-hooks/exhaustive-deps -- once per opening, not when the window is resized
  // The unit was deleted, or undone, while its window was open.
  useEffect(() => { if (!item) onClose(); }, [item, onClose]);
  if (!item) return null;

  const isFeed = !!stream && doc.units.find((u) => u.id === stream.from.unit)?.type === "feed";
  const feedWindow = unit?.type === "feed" && !doc.assignment;
  const feedLine = feedWindow ? doc.streams.find((s) => s.from.unit === unit.id) : undefined;
  const unitValues = unit && results?.units[unit.id];
  const state = stream && results?.streams[stream.id];
  const tabs: SettingsTab[] = feedWindow ? ["inputs", "drawing"] : unit
    ? ["inputs", ...(hasSpecific(unit.type) ? ["specific" as const] : []), "results", "drawing"]
    : [...(isFeed ? ["inputs" as const] : []), "results"];
  // What is special to the equipment comes first (T169), unless one of the common inputs is missing.
  const wanted = target.tab ?? (unit && hasSpecific(unit.type) && !missing.some((name) => isCommonInput(unit, name)) ? "specific" : tabs[0]);
  const tab = tabs.includes(wanted) ? wanted : tabs[0];
  const picture = unit && pictureOf(unit.type, currentSubtype(unit, doc.layout?.[unit.id]?.symbol));
  const none = <p className="text-sm text-muted">{stale ? t("results.stale") : t("dock.empty")}</p>;

  const drag = (e: PointerEvent<HTMLElement>) => {
    if ((e.target as Element).closest("button")) return;
    e.preventDefault();
    const from = { x: e.clientX - at.left, y: e.clientY - at.top };
    const move = (m: globalThis.PointerEvent) => setAt({
      left: Math.min(window.innerWidth - 80, Math.max(80 - WIDTH, m.clientX - from.x)),
      top: Math.min(window.innerHeight - 40, Math.max(0, m.clientY - from.y)),
    });
    const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
  };

  return createPortal(
    <div ref={root} role="dialog" aria-label={t("settings.title", { id: item.id })} tabIndex={-1}
      style={phone ? { inset: 0 } : { ...at, width: `min(${WIDTH}px, calc(100vw - 16px))` }}
      onKeyDown={(e) => e.key === "Escape" && onClose()}
      className={cn("nokey settings-window fixed z-40 flex flex-col overflow-hidden bg-surface-muted text-text outline-none",
        !phone && "rounded-md border border-border-strong shadow-[var(--opd-shadow)]", !phone && (feedWindow ? "max-h-[calc(100vh-9rem)]" : "max-h-[72vh]"))}>
      <header onPointerDown={phone ? undefined : drag} className="flex shrink-0 cursor-move touch-none select-none items-center gap-3 bg-chrome px-3 py-2 text-chrome-text">
        {unit && <button type="button" aria-label={t("symbols.title")} title={t("symbols.title")} onClick={() => onTab(feedWindow && tab === "drawing" ? "inputs" : "drawing")}
          className="flex size-14 shrink-0 cursor-pointer items-center justify-center rounded-sm bg-surface p-0.5 text-text">
          {picture ? <img src={picture} alt="" className="size-full object-contain" /> : <UnitSymbol type={symbolKey(unit, unitValues ?? undefined, doc.layout?.[unit.id]?.symbol)} color={doc.layout?.[unit.id]?.color} className="size-full" />}
        </button>}
        <div className="min-w-0 flex-1">
          <h2 className="num text-base font-semibold leading-5">{item.id}</h2>
          <p className="truncate text-xs text-chrome-muted">
            {unit ? [t(`units.${unit.type}`), unit.label].filter(Boolean).join(" · ")
              : t("flowsheet.from_to", { from: stream!.from.unit, to: stream!.to.unit })}
          </p>
        </div>
        <button type="button" aria-label={t("settings.close")} title={t("settings.close")} onClick={onClose}
          className="rounded-sm p-1 text-chrome-muted hover:bg-chrome-raised hover:text-chrome-text"><X aria-hidden className="size-4" /></button>
      </header>
      {(!feedWindow || tab === "drawing") && <div role="tablist" aria-label={t("settings.tabs")} className="flex shrink-0 border-b border-border-strong bg-surface px-2">
        {tabs.map((key) => (
          <button key={key} type="button" role="tab" aria-selected={key === tab} onClick={() => onTab(key)}
            className={cn("-mb-px border-b-2 px-3 py-1.5 text-sm", key === tab ? "border-accent font-medium" : "border-transparent text-muted hover:text-text")}>
            {key === "inputs" || key === "results" ? t(`panel.${key}`) : key === "drawing" ? t("symbols.title") : t("settings.specific")}
          </button>
        ))}
      </div>}
      <div role={feedWindow && tab === "inputs" ? undefined : "tabpanel"} className="min-h-0 flex-1 overflow-y-auto p-4">
        {tab === "results"
          ? unit ? (unitValues && Object.keys(unitValues).length > 0 ? <div className="rounded-md border border-border bg-surface p-3"><UnitResultList values={unitValues} steps={unitSteps(doc, results, unit.id)} /></div> : none)
            : state ? <StreamResults id={stream!.id} results={results!} doc={doc} /> : none
          : (
            <fieldset key={`${item.id}-${tab}`} disabled={readOnly} className="m-0 flex min-w-0 flex-col gap-4 border-0 p-0">
              {stream ? <StreamInputs stream={stream} />
                : tab === "drawing" ? <div className="rounded-md border border-border bg-surface"><SymbolChoice unit={unit!} /></div>
                : tab === "specific" ? <UnitSpecific unit={unit!} />
                : feedWindow ? <FeedWindow unit={unit} plantResult={feedLine && results?.streams[feedLine.id]} />
                : <><UnitInputs unit={unit!} /><UnitIssues unit={unit!} issues={issues} /></>}
            </fieldset>
          )}
      </div>
      <footer className="flex shrink-0 items-center justify-between gap-2 border-t border-border bg-surface px-3 py-2">
        <span className="text-xs text-muted">{readOnly || phone ? "" : t("settings.applied")}</span>
        <button type="button" onClick={onClose} className="h-7 rounded-sm border border-border-strong bg-surface px-3 text-sm hover:bg-surface-muted">{t("settings.close")}</button>
      </footer>
    </div>,
    document.body,
  );
}
