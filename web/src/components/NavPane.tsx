import { useTranslation } from "react-i18next";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { Explorer } from "@/flowsheet/Explorer";
import { PanelGrip } from "@/flowsheet/PanelGrip";
import { useIssues } from "@/flowsheet/useIssues";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import type { Step } from "@/steps";
import { WorkflowNav } from "./WorkflowNav";

/**
 * Left pane in every view (T170): the case as a tree and, below it, the views.
 * Closed, it keeps a narrow strip with the views.
 */
export function NavPane({ step, onStepChange }: { step: Step; onStepChange: (step: Step) => void }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { navOpen, leftWidth } = useWorkspace();
  const issues = useIssues(doc);
  const label = t(navOpen ? "nav.close" : "nav.open");
  const Icon = navOpen ? PanelLeftClose : PanelLeftOpen;
  return (
    <>
      <aside aria-label={t("explorer.title")} style={{ width: navOpen ? leftWidth : 45 }}
        className={cn("nav-pane flex shrink-0 flex-col bg-surface", !navOpen && "border-r border-border")}>
        <div className="flex h-[34px] shrink-0 items-center border-b border-border bg-surface-muted pl-3 pr-1.5">
          {navOpen && <h2 className="flex-1 text-xs font-semibold">{t("explorer.title")}</h2>}
          <button type="button" aria-label={label} title={label} aria-expanded={navOpen} onClick={() => setWorkspace({ navOpen: !navOpen })}
            className="rounded-sm p-1.5 text-muted hover:bg-surface hover:text-text"><Icon aria-hidden className="size-4" /></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">{navOpen && <Explorer issues={issues} />}</div>
        <WorkflowNav current={step} onChange={onStepChange} layout={navOpen ? "list" : "rail"} />
      </aside>
      {navOpen && <PanelGrip side="left" />}
    </>
  );
}
