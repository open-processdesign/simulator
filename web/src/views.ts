import { createElement, lazy, Suspense, useState, type ComponentProps } from "react";
import type { SettingsWindow as Settings } from "@/flowsheet/SettingsWindow";

const analysis = () => import("@/analysis/AnalysisPage");
const results = () => import("@/results/ResultsPage");

let settings: typeof Settings | undefined;
/** The window of a double click; once it is here, it opens without waiting. */
export const loadSettingsWindow = () => import("@/flowsheet/SettingsWindow").then((m) => ({ default: (settings = m.SettingsWindow) }));
const LazySettings = lazy(loadSettingsWindow);

/** Views that a visit does not start with; their code comes when they open or when the browser has time (T1023). */
export const AnalysisPage = lazy(() => analysis().then((m) => ({ default: m.AnalysisPage })));
export const ResultsPage = lazy(() => results().then((m) => ({ default: m.ResultsPage })));
export const ThermoPage = lazy(() => import("@/pages/ThermoPage").then((m) => ({ default: m.ThermoPage })));

export function SettingsWindow(props: ComponentProps<typeof Settings>) {
  const [View] = useState(() => settings ?? LazySettings);
  return createElement(Suspense, { fallback: null }, createElement(View, props));
}

/** Fetches them ahead, so that opening one does not wait. A failure shows when the view is opened. */
export const loadViews = () => Promise.allSettled([loadSettingsWindow(), results(), analysis()]);
