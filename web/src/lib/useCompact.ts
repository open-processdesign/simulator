import { useSyncExternalStore } from "react";

/** Below this width the side panels open over the drawing, one at a time. */
const WIDTH = 1080;

function subscribe(changed: () => void) {
  window.addEventListener("resize", changed);
  return () => window.removeEventListener("resize", changed);
}

export const useCompact = () => useSyncExternalStore(subscribe, () => window.innerWidth < WIDTH);
