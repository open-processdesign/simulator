import { useTranslation } from "react-i18next";
import { MISSING } from "@/flowsheet/useIssues";
import { useRun } from "@/state/RunProvider";

/** The last run in a word, with the colour of its dot. */
export function useRunState(): { text: string; dot: string } {
  const { t } = useTranslation();
  const { run, stale } = useRun();
  return run.state === "running" ? { text: t("run.running"), dot: "animate-pulse bg-warn" }
    : run.state === "failed" ? { text: t("status_bar.failed"), dot: "bg-error" }
    : run.state === "idle" ? { text: t("status_bar.not_run"), dot: "bg-border-strong" }
    : !run.converged && run.issues.some((i) => i.severity === "error" && MISSING.has(i.code)) ? { text: t("status_bar.not_solved"), dot: "bg-error" }
    : !run.converged ? { text: t("status_bar.not_converged"), dot: "bg-error" }
    : stale ? { text: t("status_bar.stale"), dot: "bg-warn" }
    : { text: t("status_bar.converged"), dot: "bg-ok" };
}
