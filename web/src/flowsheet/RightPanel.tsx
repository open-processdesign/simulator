import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { Palette } from "./Palette";

export type RightTab = "palette" | "properties";

/** Right pane (T170): the unit palette, or the properties of what is selected. A fixed flowsheet has only properties. */
export function RightPanel({ tab, onTab, onAdd, readOnly, children }: {
  tab: RightTab;
  onTab: (tab: RightTab) => void;
  onAdd: (type: string) => void;
  readOnly: boolean;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const tabs: RightTab[] = readOnly ? ["properties"] : ["palette", "properties"];
  const shown = readOnly ? "properties" : tab;
  return (
    <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
      <div role="tablist" aria-label={t("studio.right")} className="flex h-[34px] shrink-0 border-b border-border bg-surface-muted">
        {tabs.map((key) => (
          <button key={key} type="button" role="tab" aria-selected={shown === key} onClick={() => onTab(key)}
            className={cn("flex-1 border-b-2 text-xs", shown === key ? "border-accent bg-surface font-medium" : "border-transparent text-muted hover:text-text")}>
            {t(key === "palette" ? "flowsheet.palette" : "studio.right")}
          </button>
        ))}
      </div>
      {shown === "palette"
        ? <aside aria-label={t("flowsheet.palette")} className="flex min-h-0 flex-1 flex-col"><Palette onAdd={onAdd} /></aside>
        : children}
    </div>
  );
}
