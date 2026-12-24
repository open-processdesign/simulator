import { lazy } from "react";

const analysis = () => import("@/analysis/AnalysisPage");
const results = () => import("@/results/ResultsPage");

/** Views that a visit does not start with; their code comes when they open or when the browser has time (T1023). */
export const AnalysisPage = lazy(() => analysis().then((m) => ({ default: m.AnalysisPage })));
export const ResultsPage = lazy(() => results().then((m) => ({ default: m.ResultsPage })));

/** Fetches them ahead, so that opening one does not wait. A failure shows when the view is opened. */
export const loadViews = () => Promise.allSettled([results(), analysis()]);
