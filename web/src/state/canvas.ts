import { useSyncExternalStore } from "react";

import type { CanvasContext, Command, ObjectRef, Objects, Point, commandButton } from "@/lib/commands";

export interface CanvasActions {
  selected: Objects;
  sideOpen: boolean;
  locate?: (object: ObjectRef) => void;
  center?: () => Point;
  bind: <T>(command: Command<CanvasContext, T>, target: T) => ReturnType<typeof commandButton<CanvasContext, T>>;
}

interface Canvas {
  actions: CanvasActions | null;
  /** Only the drawing is shown. */
  focus: boolean;
  /** The subflowsheet that is open on the drawing; null for the main sheet (T275). */
  sheet: string | null;
}

let current: Canvas = { actions: null, focus: false, sheet: null };
const listeners = new Set<() => void>();

export function setCanvas(patch: Partial<Canvas>) {
  current = { ...current, ...patch };
  listeners.forEach((l) => l());
}

export function useCanvas(): Canvas {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
