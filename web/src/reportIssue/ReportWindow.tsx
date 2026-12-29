import { lazy, Suspense, useEffect, useState } from "react";
import { OPEN_REPORT } from "./openReport";

let loaded: typeof import("./IssueDialog").IssueDialog | undefined;
export const loadIssueDialog = () => import("./IssueDialog").then((module) => ({ default: (loaded = module.IssueDialog) }));
const LazyWindow = lazy(loadIssueDialog);

/** "Report a wrong result" (T1020): prepares a GitHub issue and shows its whole text. This app sends nothing. */
export function ReportWindow() {
  const [about, setAbout] = useState<{ item?: string } | null>(null);
  useEffect(() => {
    const show = (e: Event) => setAbout({ item: (e as CustomEvent<string | undefined>).detail });
    window.addEventListener(OPEN_REPORT, show);
    return () => window.removeEventListener(OPEN_REPORT, show);
  }, []);
  const Window = loaded ?? LazyWindow;
  return about ? <Suspense fallback={null}><Window item={about.item} onClose={() => setAbout(null)} /></Suspense> : null;
}
