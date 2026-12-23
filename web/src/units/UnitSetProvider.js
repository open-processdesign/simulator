import { jsx as _jsx } from "react/jsx-runtime";
import { createContext, useContext, useState } from "react";
import { conversion, KIND_NAMES, kindOf, UNIT_SETS } from "./units";
const KEY = "opd.unitSet";
function stored() {
    try {
        const v = window.localStorage.getItem(KEY);
        return UNIT_SETS.includes(v ?? "") ? v : "SI";
    }
    catch {
        return "SI";
    }
}
const Ctx = createContext(null);
export function UnitSetProvider({ children, initial }) {
    const [set, setState] = useState(() => initial ?? stored());
    const setSet = (s) => {
        setState(s);
        try {
            window.localStorage.setItem(KEY, s);
        }
        catch {
            // not kept; fine for this visit
        }
    };
    return _jsx(Ctx.Provider, { value: { set, setSet }, children: children });
}
/** Current unit set and helpers to show / read SI values. Defaults to SI outside a provider. */
export function useUnits() {
    const ctx = useContext(Ctx);
    const set = ctx?.set ?? "SI";
    const conv = (kindOrName) => conversion(KINDS.has(kindOrName) ? kindOrName : kindOf(kindOrName), set);
    return {
        set,
        setSet: ctx?.setSet ?? (() => { }),
        /** Display unit label for a kind or OPD name. */
        unit: (k) => conv(k).unit,
        digits: (k) => conv(k).digits,
        toDisplay: (k, si) => conv(k).toDisplay(si),
        fromDisplay: (k, v) => conv(k).fromDisplay(v),
    };
}
const KINDS = new Set(KIND_NAMES);
