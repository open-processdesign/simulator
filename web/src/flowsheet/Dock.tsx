import { useMemo, type KeyboardEvent, type PointerEvent } from "react";
import { openReport } from "@/reportIssue/openReport";
import { useTranslation } from "react-i18next";
import { ChevronDown, ChevronUp, PanelTop, PanelBottom } from "lucide-react";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { ExplainedIssues, IssueList } from "@/results/IssueList";
import { RunHistory } from "@/results/RunHistory";
import { StreamTable } from "@/results/StreamTable";
import { UnitResultCards } from "@/results/UnitResults";
import { useRun } from "@/state/RunProvider";
import { clampDock, DOCK_MAX, DOCK_MIN, DOCK_TABS, setWorkspace, useWorkspace } from "@/state/workspace";
import { SolverDiagnostics } from "@/views";

/** Bottom panel (T163): streams, units and messages of the case, without leaving the flowsheet. */
export function Dock({ issues }: { issues: EngineIssue[] | null }) {
  const { t } = useTranslation();
  const { run, runStatus, stale, snapshot, inputCheck } = useRun();
  const { dockTab, dockOpen, dockHeight, dockTop } = useWorkspace();
  const done = run.state === "done" ? run : null;
  const { display: results, displayDoc: resultDoc } = snapshot;
  // Before a run (or after an edit) the messages are the input checks; after it, the run's own.
  const messages = useMemo(() => inputCheck ? (inputCheck.state === "checked" ? inputCheck.issues : [])
    : done && (runStatus === "solved" || runStatus === "partial" || runStatus === "failed") ? done.issues
    : (issues ?? []).filter((i) => i.severity === "error"), [done, inputCheck, issues, runStatus]);

  const drag = (e: PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const start = e.clientY;
    const move = (m: globalThis.PointerEvent) => setWorkspace({ dockHeight: clampDock(dockHeight + (dockTop ? -1 : 1) * (start - m.clientY)) });
    const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
  };
  const onKey = (e: KeyboardEvent) => {
    const step = e.key === "ArrowUp" ? 24 : e.key === "ArrowDown" ? -24 : 0;
    if (!step) return;
    e.preventDefault();
    setWorkspace({ dockHeight: clampDock(dockHeight + (dockTop ? -step : step)) });
  };

  const empty = <p className="p-4 text-sm text-muted">{stale ? t("results.stale") : t("dock.empty")}</p>;
  const codes = dockTab === "diagnostics";
  const messageList = inputCheck?.state === "checking" ? <p role="status">{t("run_identity.checking")}</p>
    : inputCheck?.state === "failed" ? <p role="alert">{t("results.engine_error", { error: inputCheck.error })}</p>
    : inputCheck?.state === "refused" ? <p role="alert">{t("solver.scope_changed")}</p>
    : inputCheck?.state === "checked" ? (messages.length ? <IssueList issues={messages} inputs codes={codes} />
      : <p role="status">{t("status_bar.complete")}</p>)
    : run.state === "failed" ? <p role="alert" className="mb-2 text-sm text-error">{t("results.engine_error", { error: run.error })} <button type="button" className="underline" onClick={() => openReport()}>{t("report_issue.short")}</button></p>
    : messages.length > 0 ? (done?.preflight ? <IssueList issues={messages} inputs codes={codes} />
      : <ExplainedIssues issues={messages} results={snapshot.full?.results ?? null} codes={codes} />)
    : <p className="text-sm text-muted">{run.state === "running" || done || run.state === "cancelled"
      ? t("dock.no_messages") : issues ? t("run.ready") : t("flowsheet.status.unknown")}</p>;
  return (
    <section aria-label={t("dock.label")} className="relative flex shrink-0 flex-col border-t border-border-strong bg-surface"
      style={{ height: dockOpen ? dockHeight : undefined, order: dockTop ? -1 : 0 }}>
      {dockOpen && (
        <div role="separator" aria-orientation="horizontal" aria-label={t("dock.resize")} tabIndex={0}
          aria-valuenow={dockHeight} aria-valuemin={DOCK_MIN} aria-valuemax={DOCK_MAX}
          onPointerDown={drag} onKeyDown={onKey}
          className={cn("absolute inset-x-0 z-10 h-2 touch-none cursor-row-resize hover:bg-accent/30", dockTop ? "-bottom-1" : "-top-1")} />
      )}
      <div className="flex h-8 shrink-0 items-stretch border-b border-border bg-surface-muted pl-2">
        <div role="tablist" aria-label={t("dock.label")} className="flex min-w-0 overflow-x-auto whitespace-nowrap">
          {DOCK_TABS.map((tab) => {
            const active = dockOpen && tab === dockTab;
            return (
              <button key={tab} type="button" role="tab" aria-selected={active}
                onClick={() => setWorkspace({ dockTab: tab, dockOpen: true })}
                className={cn("flex items-center gap-1.5 border-b-2 px-3 text-xs",
                  active ? "border-accent bg-surface font-medium text-text" : "border-transparent text-muted hover:text-text")}>
                {tab === "diagnostics" ? t("studio.diagnostics") : t(`dock.${tab}`)}
                {tab === "messages" && messages.length > 0 && (
                  <span className="num rounded-sm border border-border bg-surface px-1 text-[11px]">{messages.length}</span>
                )}
              </button>
            );
          })}
        </div>
        <button type="button" className="ml-auto shrink-0 px-2 text-muted hover:text-text"
          aria-label={t(dockTop ? "studio.bottom" : "studio.top")} title={t(dockTop ? "studio.bottom" : "studio.top")}
          onClick={() => setWorkspace({ dockTop: !dockTop })}>
          {dockTop ? <PanelBottom size={15} /> : <PanelTop size={15} />}
        </button>
        <button type="button" aria-expanded={dockOpen} aria-label={dockOpen ? t("dock.close") : t("dock.open")}
          title={dockOpen ? t("dock.close") : t("dock.open")}
          onClick={() => setWorkspace({ dockOpen: !dockOpen })} className="shrink-0 px-2 text-muted hover:text-text">
          {dockOpen !== dockTop ? <ChevronDown aria-hidden className="size-4" /> : <ChevronUp aria-hidden className="size-4" />}
        </button>
      </div>
      {dockOpen && (
        <div role="tabpanel" className="min-h-0 flex-1 overflow-auto">
          {dockTab === "diagnostics" ? (
            <>
              <SolverDiagnostics />
              <div className="px-3 pb-3">{messageList}</div>
            </>
          ) : dockTab === "streams" ? (results ? <><RunHistory /><StreamTable results={results} doc={resultDoc} compact /></> : empty)
            : dockTab === "units" ? (results ? <><RunHistory /><div className="p-3"><UnitResultCards results={results} doc={resultDoc} /></div></> : empty)
            : (
              <div className="p-3">
                <RunHistory />
                {messageList}
              </div>
            )}
        </div>
      )}
    </section>
  );
}
