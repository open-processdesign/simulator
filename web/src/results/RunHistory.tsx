import { useTranslation } from "react-i18next";
import { useRun } from "@/state/RunProvider";

/** Identify numbers from the preceding full run when they are displayed as history. */
export function RunHistory() {
  const { t, i18n } = useTranslation();
  const { lastSuccess, runStatus } = useRun();
  const timestamp = lastSuccess?.identity.finishedAt;
  if (!timestamp || runStatus === "solved") return null;
  const date = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeStyle: "medium" }).format(new Date(timestamp));
  const scope = lastSuccess.identity.scope;
  if (scope !== "full") return <p role="status" className="px-3 py-2 text-sm text-warn-text">
    {t("scope.history", { unit: scope.units.join(", "), outlet: scope.streams.join(", "), date })}
    {scope.runId !== undefined && !scope.sources && <> {t("scope.previous", { runId: scope.runId })}</>}
    {scope.sources && <> {t("run_identity.partial")}</>}
  </p>;
  return <p className="px-3 py-2 text-sm text-warn-text">
    {runStatus === "partial" && <>{t("run_identity.partial")} · </>}
    {t("run_identity.history", { date })}
  </p>;
}
