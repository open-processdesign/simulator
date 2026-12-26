import { createContext, useContext, useState, type ReactNode } from "react";

export type Selection = { kind: "unit" | "stream"; id: string } | null;

/** Tabs of the settings window; without one the window opens on what is special to the unit, or on the inputs while one is missing. */
export type SettingsTab = "inputs" | "specific" | "results" | "drawing";
export type SettingsTarget = NonNullable<Selection> & { tab?: SettingsTab };

const SelectionContext = createContext<{
  selection: Selection;
  setSelection: (s: Selection) => void;
  /** The unit or stream whose settings window is open (T169). */
  settings: SettingsTarget | null;
  setSettings: (s: SettingsTarget | null) => void;
} | null>(null);

/** The selected unit or stream, shared so that results and issue lists can point at the canvas. */
export function SelectionProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<Selection>(null);
  const [settings, setSettings] = useState<SettingsTarget | null>(null);
  return <SelectionContext.Provider value={{ selection, setSelection, settings, setSettings }}>{children}</SelectionContext.Provider>;
}

export function useSelection() {
  const value = useContext(SelectionContext);
  if (!value) throw new Error("useSelection must be used inside <SelectionProvider>");
  return value;
}

/** Select a unit or stream and open the flowsheet step. */
export function showOnCanvas(setSelection: (s: Selection) => void, target: Selection) {
  setSelection(target);
  window.location.hash = "#/flowsheet";
}
