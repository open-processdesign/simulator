import { useTranslation } from "react-i18next";
import { exportDatasheets, exportDrawing, exportReport, type DrawingFormat } from "@/report/export";
import { formatNumber } from "@/lib/format";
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

/** The drawing as a file; it needs units on the drawing, not a run. */
export function useDrawingExport() {
  const { i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const units = useUnits();
  if (!doc.units.length) return null;
  const results = run.state === "done" && !stale ? run.results ?? undefined : undefined;
  return (format: DrawingFormat) => exportDrawing(format, doc, results, (name, si) => {
    const value = units.toDisplay(name, si);
    return `${formatNumber(value, i18n.resolvedLanguage, Math.abs(value) >= 1000 ? 0 : 1)} ${units.unit(name)}`;
  });
}
