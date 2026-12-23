import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection, type Selection } from "@/state/SelectionProvider";
import { STATUS_DOT } from "./UnitNode";
import { unitStatus } from "./useIssues";

function Branch({ title, count, children }: { title: string; count?: number; children: ReactNode }) {
  return (
    <details open className="group">
      <summary className="flex cursor-pointer items-center gap-1.5 rounded-sm px-2 py-1 text-sm font-medium hover:bg-surface-muted">
        {title}{count !== undefined && <span className="num text-xs font-normal text-muted">{count}</span>}
      </summary>
      <ul className="ml-3 border-l border-border pl-1">{children}</ul>
    </details>
  );
}

/** Everything in the case as a tree (T162): components, property method, units and streams. */
export function Explorer({ issues }: { issues: EngineIssue[] | null }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const { selection, setSelection } = useSelection();
  const solved = run.state === "done" && !stale && run.converged;
  const row = "flex w-full items-center gap-2 rounded-sm px-2 py-0.5 text-left text-xs leading-5 hover:bg-surface-muted";

  const item = (target: NonNullable<Selection>, detail: string, lead?: ReactNode) => {
    const active = selection?.kind === target.kind && selection.id === target.id;
    return (
      <li key={target.id}>
        <button type="button" aria-current={active || undefined} onClick={() => setSelection(target)} className={cn(row, active && "bg-accent-soft")}>
          {lead}
          <span className="num shrink-0 font-medium">{target.id}</span>
          <span className="truncate text-muted">{detail}</span>
        </button>
      </li>
    );
  };

  return (
    <div className="flex flex-col gap-1 overflow-y-auto p-2">
      <Branch title={t("steps.components")} count={doc.components.length}>
        {doc.components.map((c) => <li key={c.id}><a href="#/components" className={cn(row, "no-underline")}>{c.name}</a></li>)}
      </Branch>
      <Branch title={t("steps.thermo")}>
        <li><a href="#/thermo" className={cn(row, "num no-underline")}>{doc.thermo.package}</a></li>
      </Branch>
      <Branch title={t("run.units")} count={doc.units.length}>
        {doc.units.map((u) => {
          const input = unitStatus(u.id, doc, issues);
          const status = solved && input === "ok" ? "solved" : input;
          return item({ kind: "unit", id: u.id }, u.label || t(`units.${u.type}`),
            <span role="img" aria-label={t(`flowsheet.status.${status}`)} title={t(`flowsheet.status.${status}`)}
              className={cn("size-2 shrink-0 rounded-full", STATUS_DOT[status])} />);
        })}
      </Branch>
      <Branch title={t("run.streams")} count={doc.streams.length}>
        {doc.streams.map((s) => item({ kind: "stream", id: s.id }, `${s.from.unit} → ${s.to.unit}`))}
      </Branch>
    </div>
  );
}
