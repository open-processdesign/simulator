import { useTranslation } from "react-i18next";
import { AlertTriangle, CircleX, Info } from "lucide-react";
import type { EngineIssue } from "@/engine/bootstrap";
import { goToNextInput, issueInput } from "@/components/nextInput";
import { issueText } from "@/flowsheet/SidePanel";
import type { RunResults } from "@/state/RunProvider";
import { showOnCanvas, useSelection, type Selection } from "@/state/SelectionProvider";
import { useExplanation } from "./useExplanation";

/** Issues with a link to the unit or stream they concern (DESIGN_SYSTEM.md → Messages). */
export function IssueList({ issues, checks, inputs = false, codes = false }: {
  issues: EngineIssue[]; checks?: string[][]; inputs?: boolean; codes?: boolean;
}) {
  const { t } = useTranslation();
  const { setSelection, setSettings } = useSelection();
  return (
    <ul className="flex flex-col gap-1.5">
      {issues.map((issue, k) => {
        const Icon = issue.severity === "error" ? CircleX : issue.severity === "warning" ? AlertTriangle : Info;
        const color = issue.severity === "error" ? "text-error" : issue.severity === "warning" ? "text-warn-text" : "text-info";
        const kind = issue.target?.kind;
        const target: Selection = issue.target?.id && (kind === "unit" || kind === "stream") ? { kind, id: issue.target.id } : null;
        const input = inputs || issue.severity === "error" || issue.params?.spec || issue.params?.option || issue.params?.port
          ? issueInput(issue, !inputs) : null;
        return (
          <li key={k} className="flex items-start gap-2 text-sm">
            <Icon aria-label={t(`results.severity.${issue.severity}`)} className={`mt-0.5 size-4 shrink-0 ${color}`} />
            <div className="flex-1">
              <span>{issueText(t, issue)}</span>
              {codes && <code className="ml-2 text-xs text-muted">{issue.code}</code>}
              {checks?.[k]?.length ? (
                <details className="mt-0.5 text-xs text-muted" open={issue.severity === "error"}>
                  <summary className="cursor-pointer">{t("assistant.title")}</summary>
                  <ul className="mt-1 flex max-w-3xl list-disc flex-col gap-0.5 pl-5">{checks[k].map((c) => <li key={c}>{t(`assistant.checks.${c}`)}</li>)}</ul>
                </details>
              ) : null}
            </div>
            {(target || input) && (
              <button type="button" className="text-xs text-accent-strong hover:underline" onClick={() => {
                if (input) goToNextInput(input, setSelection, setSettings);
                else showOnCanvas(setSelection, target);
              }}>
                {target ? t("results.show_on_canvas", { id: target.id }) : t("steps.components")}
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** The messages of a run or of the input checks, each with what to look at (T318). */
export function ExplainedIssues({ issues, results, codes }: { issues: EngineIssue[]; results: RunResults | null; codes?: boolean }) {
  const explanation = useExplanation(issues, results);
  return <IssueList issues={issues} checks={explanation?.diagnostics.map((d) => d.checks)} codes={codes} />;
}
