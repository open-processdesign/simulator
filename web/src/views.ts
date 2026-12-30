import { createElement, lazy, Suspense, use, useState, type ComponentType } from "react";
import { useTranslation } from "react-i18next";
import { analysisTexts, prefetchAnalysisTexts } from "@/i18n/analysisTexts";
import i18n, { type Language } from "@/i18n";

const analysis = () => import("@/analysis/AnalysisPage");
let analysisView: ReturnType<typeof analysis> | undefined;
const loadAnalysis = () => analysisView ??= analysis();
const results = () => import("@/results/ResultsPage");

/** Keep the surrounding layout mounted, and open synchronously after the first load. */
function onDemand<P extends object>(importView: () => Promise<ComponentType<P>>) {
  let loaded: ComponentType<P> | undefined;
  const load = () => importView().then((view) => ({ default: (loaded = view) }));
  const Lazy = lazy(load);
  function Panel(props: P) {
    const [View] = useState(() => loaded ?? Lazy);
    return createElement(Suspense, { fallback: null }, createElement(View, props));
  }
  return [Panel, load] as const;
}

/** Views that a visit does not start with; their code comes when they open or when the browser has time (T1023). */
export function AnalysisPage() {
  const { i18n } = useTranslation();
  const view = loadAnalysis();
  const texts = analysisTexts(i18n.language as Language);
  const { AnalysisPage: Page } = use(view);
  use(texts);
  return createElement(Page);
}
export const SelectedRun = lazy(() => import("@/components/SelectedRun").then((m) => ({ default: m.SelectedRun })));
export const ResultsPage = lazy(() => results().then((m) => ({ default: m.ResultsPage })));
export const ThermoPage = lazy(() => import("@/pages/ThermoPage").then((m) => ({ default: m.ThermoPage })));

export const [SettingsWindow, loadSettingsWindow] = onDemand(() => import("@/flowsheet/SettingsWindow").then((m) => m.SettingsWindow));
export const [DrawingPanel, loadDrawingPanel] = onDemand(() => import("@/drawing/DrawingPanel").then((m) => m.DrawingPanel));
export const [PidPanel, loadPidPanel] = onDemand(() => import("@/pid/PidPanel").then((m) => m.PidPanel));
export const [SubPanel] = onDemand(() => import("@/subflowsheets/SubPanel").then(m => m.SubPanel));
export const [SharePanel, loadSharePanel] = onDemand(() => import("@/components/SharePanel").then((m) => m.SharePanel));
export const [ContextMenu, loadContextMenu] = onDemand(() => import("@/flowsheet/ContextMenu").then((m) => m.ContextMenu));
export const [MoreSheet, loadMoreSheet] = onDemand(() => import("@/components/MoreSheet").then((m) => m.MoreSheet));
export const [ChartEditor] = onDemand(() => import("@/results/ChartEditor").then((m) => m.ChartEditor));
export const [SolverDiagnostics] = onDemand(() => import("@/analysis/Diagnostics").then((m) => m.SolverDiagnostics));

/** Fetches them ahead, so that opening one does not wait. A failure shows when the view is opened. */
export const loadViews = () => Promise.allSettled([loadSettingsWindow(), results(), loadAnalysis(),
  prefetchAnalysisTexts(i18n.language as Language)]);
