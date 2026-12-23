import { useTranslation } from "react-i18next";
import { exportDatasheets, exportReport } from "@/report/export";
import { downloadCsv } from "@/results/csv";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Stream table, report and datasheets of the last run; null while there are no current results. */
export function useExports() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  if (run.state !== "done" || stale || !run.results) return null;
  const { results, issues } = run;
  return {
    csv: () => downloadCsv(doc, results, t, units, lang),
    report: (format: "pdf" | "docx") => void exportReport(format, doc, results, issues, t, units, lang),
    datasheets: () => void exportDatasheets(doc, results, issues, t, units, lang),
  };
}
