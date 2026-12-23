import { useSyncExternalStore } from "react";

/** What the open flowsheet can do for the ribbon, which sits outside of it (T170). */
export interface CanvasActions {
  /** Units selected on the drawing. */
  selected: string[];
  canPaste: boolean;
  /** Settings, results or drawing of the selected unit or stream. */
  settings: () => void;
  results: () => void;
  drawing: () => void;
  copy: () => void;
  paste: () => void;
  duplicate: () => void;
  remove: () => void;
  arrange: () => void;
  fit: () => void;
  toggleSide: () => void;
  sideOpen: boolean;
  toggleFocus: () => void;
}

interface Canvas {
  actions: CanvasActions | null;
  /** Only the drawing is shown. */
  focus: boolean;
}

let current: Canvas = { actions: null, focus: false };
const listeners = new Set<() => void>();

export function setCanvas(patch: Partial<Canvas>) {
  current = { ...current, ...patch };
  listeners.forEach((l) => l());
}

export function useCanvas(): Canvas {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
