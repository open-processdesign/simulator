import { flowsheetReducer } from "./flowsheet";
const LIMIT = 100;
export const startHistory = (doc) => ({ doc, past: [], future: [], group: -1 });
export function historyReducer(state, action) {
    if (action.type === "undo") {
        if (!state.past.length)
            return state;
        return { doc: state.past[state.past.length - 1], past: state.past.slice(0, -1), future: [state.doc, ...state.future], group: -1 };
    }
    if (action.type === "redo") {
        if (!state.future.length)
            return state;
        return { doc: state.future[0], past: [...state.past, state.doc], future: state.future.slice(1), group: -1 };
    }
    // Another process starts its own history: undo never leads from one file into another.
    if (action.action.type === "replace")
        return startHistory(action.action.doc);
    const doc = flowsheetReducer(state.doc, action.action);
    if (doc === state.doc || JSON.stringify(doc) === JSON.stringify(state.doc))
        return state;
    const past = action.group === state.group ? state.past : [...state.past, state.doc].slice(-LIMIT);
    return { doc, past, future: [], group: action.group };
}
