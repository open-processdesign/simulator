import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";
import { useEngine } from "@/engine/EngineProvider";
import { useIssues } from "@/flowsheet/useIssues";
import { IssueList } from "./IssueList";

/**
 * Pre-run check under the canvas (T104; was the Run page): what is still missing, each with a
 * link to its unit or stream. Collapsed to one line so the canvas keeps the space.
 */
export function MissingInputs({ doc }: { doc: Flowsheet }) {
  const { t } = useTranslation();
  const { status } = useEngine();
  const issues = useIssues(doc, 0);
  if (status.state !== "ready" || issues === null) return null;
  const errors = issues.filter((i) => i.severity === "error");
  if (errors.length === 0) return <p className="px-4 py-2 text-sm text-ok">{t("run.ready")}</p>;
  return (
    <details className="px-4 py-2">
      <summary className="cursor-pointer text-sm font-medium">{t("run.fix_first", { count: errors.length })}</summary>
      <div className="mt-2">
        <IssueList issues={errors} />
      </div>
    </details>
  );
}
