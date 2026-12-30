import { useTranslation } from "react-i18next";
import { useRun } from "@/state/RunProvider";

/** The last run in a word, with the colour of its dot. */
export function useRunState(): { text: string; dot: string } {
  const { t } = useTranslation();
  const { runStatus, run } = useRun();
  return runStatus === "running" ? { text: t(run.state === "running" && run.stopping ? "solver.stopping" : "run.running"), dot: "animate-pulse bg-warn" }
    : runStatus === "failed" ? { text: t("documents.failed"), dot: "bg-error" }
    : runStatus === "idle" ? { text: t("status_bar.not_run"), dot: "bg-border-strong" }
    : runStatus === "cancelled" ? { text: t("run_identity.cancelled"), dot: "bg-warn" }
    : runStatus === "partial" ? { text: t("run_identity.partial"), dot: "bg-warn" }
    : runStatus === "stale" ? { text: t("status_bar.stale"), dot: "bg-warn" }
    : { text: t("run_identity.current"), dot: "bg-ok" };
}
