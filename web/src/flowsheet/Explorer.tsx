import type { ReactNode } from "react";
import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { MethodLink } from "@/components/MethodLink";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { setCanvas, useCanvas } from "@/state/canvas";
import { subsOf } from "@/subflowsheets/model";
import { showOnCanvas, useSelection, type Selection } from "@/state/SelectionProvider";
import { STATUS_DOT } from "./UnitNode";
import { unitStatus } from "./useIssues";

/** A branch is ticked once its part of the case is complete. */
function Branch({ title, count, done, children }: { title: string; count?: number; done?: boolean; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <details open className="group">
      <summary className="flex cursor-pointer items-center gap-1.5 rounded-sm px-2 py-1 text-sm font-medium hover:bg-surface-muted">
        {title}{count !== undefined && <span className="num text-xs font-normal text-muted">{count}</span>}
        {done !== undefined && (
          <span role="img" aria-label={t(done ? "explorer.complete" : "explorer.incomplete")} title={t(done ? "explorer.complete" : "explorer.incomplete")}
            className={cn("ml-auto flex size-4 items-center justify-center rounded-full border", done ? "border-ok text-ok" : "border-border-strong")}>
            {done && <Check aria-hidden className="size-3" />}
          </span>
        )}
      </summary>
      <ul className="ml-3 border-l border-border pl-1">{children}</ul>
    </details>
  );
}

/** Everything in the case as a tree (T162): components, property method, units and streams. */
export function Explorer({ issues }: { issues: EngineIssue[] | null }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { snapshot, freshness } = useRun();
  const { selection, setSelection, setSettings } = useSelection();
  const solved = !!snapshot.objects;
  const { sheet } = useCanvas();
  const row = "flex w-full items-center gap-2 rounded-sm px-2 py-0.5 text-left text-xs leading-5 hover:bg-surface-muted";

  const item = (target: NonNullable<Selection>, detail: string, lead?: ReactNode) => {
    const active = selection?.kind === target.kind && selection.id === target.id;
    return (
      <li key={target.id}>
        <button type="button" aria-current={active || undefined} onClick={() => showOnCanvas(setSelection, target)}
          onDoubleClick={() => setSettings(target)} className={cn(row, active && "bg-accent-soft")}>
          {lead}
          <span className="num shrink-0 font-medium">{target.id}</span>
          <span className="truncate text-muted">{detail}</span>
        </button>
      </li>
    );
  };

  return (
    <div className="flex flex-col gap-1 overflow-y-auto p-2">
      <Branch title={t("steps.components")} count={doc.components.length} done={doc.components.length > 0}>
        {doc.components.map((c) => <li key={c.id}><a href="#/components" className={cn(row, "no-underline")}>{c.name}</a></li>)}
      </Branch>
      <Branch title={t("steps.thermo")} done={doc.components.length > 0}>
        <li><MethodLink doc={doc} className={cn(row, "block truncate num no-underline")} /></li>
      </Branch>
      <Branch title={t("run.units")} count={doc.units.length}
        done={doc.units.length > 0 && !!issues && !issues.some((i) => i.severity === "error")}>
        {doc.units.map((u) => {
          const input = unitStatus(u.id, doc, issues);
          const status = solved && !freshness.units.has(u.id) && input === "ok" ? "solved" : input;
          return item({ kind: "unit", id: u.id }, u.label || t(`units.${u.type}`),
            <span role="img" aria-label={t(`flowsheet.status.${status}`)} title={t(`flowsheet.status.${status}`)}
              className={cn("size-2 shrink-0 rounded-full", STATUS_DOT[status])} />);
        })}
      </Branch>
      {subsOf(doc).length > 0 && (
        <Branch title={t("sub.list")} count={subsOf(doc).length}>
          {[null, ...subsOf(doc)].map((s) => (
            <li key={s?.id ?? ""}>
              <button type="button" aria-current={(s?.id ?? null) === sheet || undefined} className={cn(row, (s?.id ?? null) === sheet && "bg-accent-soft")}
                onClick={() => { setSelection(null); setCanvas({ sheet: s?.id ?? null }); location.hash = "#/flowsheet"; }}>
                {s && <span className="num shrink-0 font-medium">{s.id}</span>}<span className="truncate text-muted">{s?.name ?? t("sub.main")}</span>
              </button>
            </li>
          ))}
        </Branch>
      )}
      <Branch title={t("run.streams")} count={doc.streams.length}>
        {doc.streams.map((s) => item({ kind: "stream", id: s.id }, `${s.from.unit} → ${s.to.unit}`))}
      </Branch>
      <Branch title={t("steps.results")} done={solved}>
        <li><a href="#/results/streams" className={cn(row, "no-underline")}>{t("results.stream_table")}</a></li>
        <li><a href="#/results/units" className={cn(row, "no-underline")}>{t("results.unit_results")}</a></li>
      </Branch>
    </div>
  );
}
