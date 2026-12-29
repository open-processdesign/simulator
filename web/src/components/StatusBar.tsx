import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useIssues } from "@/flowsheet/useIssues";
import { cn } from "@/lib/utils";
import { useOffline } from "@/sw/offline";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { EngineStatus } from "./EngineStatus";
import { MethodLink } from "./MethodLink";
import { useRunState } from "./useRunState";
import { goToNextInput, nextInput } from "./nextInput";

function Cell({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("flex h-full shrink-0 items-center gap-1.5 whitespace-nowrap border-r border-border px-3", className)}>{children}</span>;
}

/** Status bar (T161): engine, inputs, last run, size and method of the case, and the disclaimer. */
export function StatusBar() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const state = useRunState();
  const { online } = useOffline();
  const { setSelection } = useSelection();
  const issues = useIssues(doc);
  const missing = issues?.filter((i) => i.severity === "error").length ?? 0;
  const next = nextInput(doc, issues);

  return (
    <footer className="flex h-statusbar shrink-0 items-center overflow-hidden border-t border-border bg-surface-muted text-xs text-muted">
      <Cell><EngineStatus /></Cell>
      {!online && <Cell>{t("offline.now")}</Cell>}
      <Cell>
        <span aria-hidden className={cn("size-2 rounded-full", state.dot)} />
        <span data-testid="run-state">{state.text}</span>
      </Cell>
      {doc.units.length > 0 && issues && (
        <Cell>
          {missing > 0 ? next ? (
            <button type="button" className="text-accent-strong hover:underline" onClick={() => goToNextInput(next, setSelection)}>
              {t("status_bar.missing", { count: missing })}
            </button>
          ) : t("status_bar.missing", { count: missing }) : t("status_bar.complete")}
        </Cell>
      )}
      <Cell className="hidden md:flex">
        <span className="tabular-nums">{t("status_bar.size", { units: doc.units.length, streams: doc.streams.length })}</span>
      </Cell>
      <Cell className="hidden md:flex"><MethodLink doc={doc} className="num hover:underline" /></Cell>
      <span className="ml-auto truncate px-3" title={t("app.disclaimer")}>{t("app.disclaimer")}</span>
    </footer>
  );
}
