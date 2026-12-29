import { useLayoutEffect, useMemo, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { DrawingFormat } from "@/report/export";
import { useEngine } from "@/engine/EngineProvider";
import { bookOf, loadAdvice } from "@/advice/load";
import { loadEvidence } from "@/evidence/load";
import { formatNumber } from "@/lib/format";
import { downloadCsv } from "@/results/csv";
import type { Units } from "@/report/model";
import type { PartKey } from "@/report/parts";
import { getWorkspace } from "@/state/workspace";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Stream table, report and datasheets of the last run; null while there are no current results. */
export function useExports() {
  const { t, i18n } = useTranslation();
  const { snapshot: { full } } = useRun();
  const units = useUnits();
  const { client } = useEngine();
  const lang = i18n.resolvedLanguage;
  // Recheck after lazy imports, evidence collection and Word rendering.
  const source = useMemo(() => ({ full, basis: units.set, lang }), [full, units.set, lang]);
  const active = useRef<typeof source | null>(null);
  useLayoutEffect(() => {
    active.current = source;
    return () => { active.current = null; };
  }, [source]);
  if (!full) return null;
  const { doc, results, issues } = full;
  const eligible = () => active.current === source;
  const evidence = async () => { if (!client) throw new Error("no engine"); return loadEvidence(client, doc, results); };
  const advice = async () => { if (!client) throw new Error("no engine"); return { found: await loadAdvice(client, doc, results), book: bookOf(results) }; };
  const design = async (format: "pdf" | "docx", parts: readonly PartKey[]) => (await import("@/report/export")).exportReport(
    format, doc, results, issues, t, units, lang, evidence,
    { parts, margins: getWorkspace().margins, value: drawingValue(units, lang), advice }, eligible);
  return {
    csv: () => { if (eligible()) downloadCsv(doc, results, t, units, lang); },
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
const drawingValue = (units: Units, lang: string | undefined) => (name: string, si: number) => {
  const value = units.toDisplay(name, si);
  return `${formatNumber(value, lang, Math.abs(value) >= 1000 ? 0 : 1)} ${units.unit(name)}`;
};
