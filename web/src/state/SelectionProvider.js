import { jsx as _jsx } from "react/jsx-runtime";
import { createContext, useContext, useState } from "react";
const SelectionContext = createContext(null);
/** The selected unit or stream, shared so that results and issue lists can point at the canvas. */
export function SelectionProvider({ children }) {
    const [selection, setSelection] = useState(null);
    const [settings, setSettings] = useState(null);
    return _jsx(SelectionContext.Provider, { value: { selection, setSelection, settings, setSettings }, children: children });
}
export function useSelection() {
    const value = useContext(SelectionContext);
    if (!value)
        throw new Error("useSelection must be used inside <SelectionProvider>");
    return value;
}
/** Select a unit or stream and open the flowsheet step. */
export function showOnCanvas(setSelection, target) {
    setSelection(target);
    window.location.hash = "#/flowsheet";
}
