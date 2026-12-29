import { lazy, Suspense, useEffect, useState } from "react";

let loaded: typeof import("./FeedImportDialog").FeedImportDialog | undefined;
export const loadFeedImportDialog = () => import("./FeedImportDialog").then((module) => ({ default: (loaded = module.FeedImportDialog) }));
const LazyWindow = lazy(loadFeedImportDialog);

/** Opens the window from anywhere (File menu, feed editor). */
export const OPEN_FEEDS = "opd:open-feeds";
export const openFeedImport = () => window.dispatchEvent(new Event(OPEN_FEEDS));

/** The window for reading feeds from a table (T1025); one of it stands beside the pages. */
export function FeedImport() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN_FEEDS, show);
    return () => window.removeEventListener(OPEN_FEEDS, show);
  }, []);
  const Window = loaded ?? LazyWindow;
  return open ? <Suspense fallback={null}><Window onClose={() => setOpen(false)} /></Suspense> : null;
}
