import { useSyncExternalStore } from "react";

/** Below this width the side panels open over the drawing, one at a time. */
const WIDTH = 1080;

function subscribe(changed: () => void) {
  window.addEventListener("resize", changed);
  return () => window.removeEventListener("resize", changed);
}

export const useCompact = () => useSyncExternalStore(subscribe, () => window.innerWidth < WIDTH);

/** A phone, upright or on its side: one bar at the top, the views at the foot (T172). `studio.css` has the same limits. */
const isPhone = () => window.innerWidth < 640 || (window.innerHeight < 480 && window.innerWidth < 960);

export const usePhone = () => useSyncExternalStore(subscribe, isPhone);
