import type { KeyboardEvent, PointerEvent } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { IssueList } from "@/results/IssueList";
import { StreamTable } from "@/results/StreamTable";
import { UnitResultCards } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { clampDock, DOCK_MAX, DOCK_MIN, DOCK_TABS, setWorkspace, useWorkspace } from "@/state/workspace";

/** Bottom panel (T163): streams, units and messages of the case, without leaving the flowsheet. */
export function Dock({ issues }: { issues: EngineIssue[] | null }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const { dockTab, dockOpen, dockHeight } = useWorkspace();
  const done = run.state === "done" && !stale ? run : null;
  const results = done?.results ?? null;
  // Before a run (or after an edit) the messages are the input checks; after it, the run's own.
  const messages = done ? done.issues : (issues ?? []).filter((i) => i.severity === "error");

  const drag = (e: PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const start = e.clientY;
    const move = (m: globalThis.PointerEvent) => setWorkspace({ dockHeight: clampDock(dockHeight + start - m.clientY) });
    const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
  };
  const onKey = (e: KeyboardEvent) => {
    const step = e.key === "ArrowUp" ? 24 : e.key === "ArrowDown" ? -24 : 0;
    if (!step) return;
    e.preventDefault();
    setWorkspace({ dockHeight: clampDock(dockHeight + step) });
  };

  const empty = <p className="p-4 text-sm text-muted">{stale ? t("results.stale") : t("dock.empty")}</p>;
  return (
    <section aria-label={t("dock.label")} className="relative flex shrink-0 flex-col border-t border-border-strong bg-surface"
      style={{ height: dockOpen ? dockHeight : undefined }}>
      {dockOpen && (
        <div role="separator" aria-orientation="horizontal" aria-label={t("dock.resize")} tabIndex={0}
          aria-valuenow={dockHeight} aria-valuemin={DOCK_MIN} aria-valuemax={DOCK_MAX}
          onPointerDown={drag} onKeyDown={onKey}
          className="absolute inset-x-0 -top-1 z-10 h-2 cursor-row-resize hover:bg-accent/30" />
      )}
      <div className="flex h-8 shrink-0 items-stretch border-b border-border bg-surface-muted pl-2">
        <div role="tablist" aria-label={t("dock.label")} className="flex">
          {DOCK_TABS.map((tab) => {
            const active = dockOpen && tab === dockTab;
            return (
              <button key={tab} type="button" role="tab" aria-selected={active}
                onClick={() => setWorkspace({ dockTab: tab, dockOpen: true })}
                className={cn("flex items-center gap-1.5 border-b-2 px-3 text-xs",
                  active ? "border-accent bg-surface font-medium text-text" : "border-transparent text-muted hover:text-text")}>
                {t(`dock.${tab}`)}
                {tab === "messages" && messages.length > 0 && (
                  <span className="num rounded-sm border border-border bg-surface px-1 text-[11px]">{messages.length}</span>
                )}
              </button>
            );
          })}
        </div>
        <button type="button" aria-expanded={dockOpen} aria-label={dockOpen ? t("dock.close") : t("dock.open")}
          title={dockOpen ? t("dock.close") : t("dock.open")}
          onClick={() => setWorkspace({ dockOpen: !dockOpen })} className="ml-auto px-3 text-muted hover:text-text">
          {dockOpen ? <ChevronDown aria-hidden className="size-4" /> : <ChevronUp aria-hidden className="size-4" />}
        </button>
      </div>
      {dockOpen && (
        <div role="tabpanel" className="min-h-0 flex-1 overflow-auto">
          {dockTab === "streams" ? (results ? <StreamTable results={results} doc={doc} compact /> : empty)
            : dockTab === "units" ? (results ? <div className="p-3"><UnitResultCards results={results} doc={doc} /></div> : empty)
            : (
              <div className="p-3">
                {run.state === "failed" && <p role="alert" className="mb-2 text-sm text-error">{t("results.engine_error", { error: run.error })}</p>}
                {messages.length > 0 ? <IssueList issues={messages} />
                  : run.state !== "failed" && <p className="text-sm text-muted">{done ? t("dock.no_messages") : issues ? t("run.ready") : t("flowsheet.status.unknown")}</p>}
              </div>
            )}
        </div>
      )}
    </section>
  );
}
