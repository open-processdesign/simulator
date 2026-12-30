import { useLayoutEffect, useMemo, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { DrawingFormat } from "@/report/export";
import { useEngine } from "@/engine/EngineProvider";
import { bookOf, loadAdvice } from "@/advice/load";
import { loadEvidence } from "@/evidence/load";
import { formatNumber } from "@/lib/format";
import { downloadBlob, downloadCsv, downloadText, selectionCsv } from "@/results/csv";
import type { ResultSelection } from "@/results/tableSelection";
import type { Units } from "@/report/model";
import type { PartKey } from "@/report/parts";
import { getWorkspace } from "@/state/workspace";
import { fileName } from "@/state/persistence";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Stream table, report and datasheets of the last run; null while there are no current results. */
export function useExports(selection?: {
  table: ResultSelection;
  corner: string;
  matrix: () => (number | string | null)[][];
}) {
  const { t, i18n } = useTranslation();
  const { snapshot: { full } } = useRun();
  const units = useUnits();
  const { client } = useEngine();
  const lang = i18n.resolvedLanguage;
  // Recheck after lazy imports, evidence collection and Word rendering.
  const basis = selection?.table.view.set ?? units.set;
  const view = selection?.table.view;
  const source = useMemo(() => ({ full, basis, lang, view }), [full, basis, lang, view]);
  const active = useRef<typeof source | null>(null);
  useLayoutEffect(() => {
    active.current = source;
    return () => { active.current = null; };
  }, [source]);
  if (!full || (selection && (selection.table.reason || selection.table.identity !== full.identity))) return null;
  const { doc, results, issues } = full;
  const eligible = () => active.current === source;
  const name = (ext: string) => fileName(doc).replace(/\.opd\.json$/, (selection ? "-table." : "-results.") + ext);
  const refuse = (key: string) => window.dispatchEvent(new CustomEvent("opd-export-refused", { detail: t(key) }));
  const evidence = async () => { if (!client) throw new Error("no engine"); return loadEvidence(client, doc, results); };
  const advice = async () => { if (!client) throw new Error("no engine"); return { found: await loadAdvice(client, doc, results), book: bookOf(results) }; };
  const design = async (format: "pdf" | "docx", parts: readonly PartKey[]) => (await import("@/report/export")).exportReport(
    format, doc, results, issues, t, units, lang, evidence,
    { parts, margins: getWorkspace().margins, value: drawingValue(units, lang), advice }, eligible);
  return {
    csv: () => {
      if (!eligible()) {
        if (selection) refuse("xlsx.changed");
        return;
      }
      if (selection) downloadText(selectionCsv(selection.matrix(), lang), name("csv"));
      else downloadCsv(doc, results, t, units, lang);
    },
    excel: async () => {
      if (!eligible()) { refuse("xlsx.changed"); return; }
      try {
        const { resultsWorkbook } = await import("@/results/workbook");
        if (!eligible()) { refuse("xlsx.changed"); return; }
        const file = await resultsWorkbook(full, t, basis, lang, selection);
        if (eligible()) downloadBlob(file, name("xlsx"));
        else refuse("xlsx.changed");
      } catch { refuse(eligible() ? "xlsx.failed" : "xlsx.changed"); }
    },
    report: async (format: "pdf" | "docx") => (await import("@/report/export")).exportReport(format, doc, results, issues, t, units, lang, evidence, undefined, eligible),
    design,
    datasheets: async (only?: string) => (await import("@/report/export")).exportDatasheets(doc, results, issues, t, units, lang, only, eligible),
  };
}

/** The drawing as a file; it needs units on the drawing, not a run. */
export function useDrawingExport() {
  const { i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { snapshot } = useRun();
  const units = useUnits();
  if (!doc.units.length) return null;
  const results = snapshot.full?.results;
  return async (format: DrawingFormat) => (await import("@/report/export")).exportDrawing(format, doc, results, drawingValue(units, i18n.resolvedLanguage));
}

/** Values beside the instruments of the P&ID, with fewer digits than a table. */
export const drawingValue = (units: Units, lang: string | undefined) => (name: string, si: number) => {
  const value = units.toDisplay(name, si);
  return `${formatNumber(value, lang, Math.abs(value) >= 1000 ? 0 : 1)} ${units.unit(name)}`;
};
