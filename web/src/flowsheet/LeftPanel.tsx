import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { Explorer } from "./Explorer";
import { Palette } from "./Palette";

/** Left panel (T162): the unit palette, or a tree of the case. A fixed flowsheet has only the tree. */
export function LeftPanel({ issues, onAdd, readOnly }: { issues: EngineIssue[] | null; onAdd: (type: string) => void; readOnly: boolean }) {
  const { t } = useTranslation();
  const { leftTab } = useWorkspace();
  const tab = readOnly ? "explorer" : leftTab;
  return (
    <aside aria-label={tab === "palette" ? t("flowsheet.palette") : t("explorer.title")}
      className="flex w-[var(--opd-palette-w)] shrink-0 flex-col border-r border-border bg-surface">
      <div role="tablist" className="flex h-8 shrink-0 border-b border-border bg-surface-muted">
        {(readOnly ? ["explorer"] as const : ["palette", "explorer"] as const).map((key) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setWorkspace({ leftTab: key })}
            className={cn("flex-1 border-b-2 text-xs", tab === key ? "border-accent bg-surface font-medium" : "border-transparent text-muted hover:text-text")}>
            {key === "palette" ? t("flowsheet.palette") : t("explorer.title")}
          </button>
        ))}
      </div>
      {tab === "palette" ? <Palette onAdd={onAdd} /> : <Explorer issues={issues} />}
    </aside>
  );
}
