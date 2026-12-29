import { GraduationCap } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";

/** Under the top bar while an assignment is open (student view). */
export function AssignmentBanner() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const a = doc.assignment;
  if (!a) return null;
  return (
    <div role="region" aria-label={t("assignment.banner_label")} className="flex flex-col gap-1 border-b border-border bg-surface px-4 py-1.5 text-sm">
      <div className="flex items-center gap-2">
        <GraduationCap aria-hidden className="size-4 text-accent-strong" />
        <span className="font-medium">{t("assignment.banner", { title: a.title })}</span>
        <span className="text-muted">{t("assignment.banner_help", { n: a.inputs.length })}</span>
        <a href="#/results" className="ml-auto text-accent-strong hover:underline">{t("assignment.check_link")}</a>
      </div>
      {a.instructions && <p className="whitespace-pre-line text-muted">{a.instructions}</p>}
    </div>
  );
}
