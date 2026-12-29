import type { Flowsheet } from "@/opd/types";
import { flowsheetReducer, type FlowsheetAction } from "./flowsheet";

/** The document with the earlier and later versions that undo and redo step through (T142A). */
export interface History {
  doc: Flowsheet;
  generation: number;
  past: Flowsheet[];
  future: Flowsheet[];
  /** Edits with the same group are one step, e.g. a deleted unit and its streams. */
  group: number;
}

export type HistoryAction = { type: "undo" } | { type: "redo" } | { type: "edit"; action: FlowsheetAction; group: number };

const LIMIT = 100;

export const startHistory = (doc: Flowsheet): History => ({ doc, generation: 0, past: [], future: [], group: -1 });

export function historyReducer(state: History, action: HistoryAction): History {
  if (action.type === "undo") {
    if (!state.past.length) return state;
    return { ...state, doc: state.past[state.past.length - 1], past: state.past.slice(0, -1), future: [state.doc, ...state.future], group: -1 };
  }
  if (action.type === "redo") {
    if (!state.future.length) return state;
    return { ...state, doc: state.future[0], past: [...state.past, state.doc], future: state.future.slice(1), group: -1 };
  }
  // Another process starts its own history: undo never leads from one file into another.
  if (action.action.type === "replace") return { ...startHistory(action.action.doc), generation: state.generation + 1 };
  const doc = flowsheetReducer(state.doc, action.action);
  if (doc === state.doc || JSON.stringify(doc) === JSON.stringify(state.doc)) return state;
  const past = action.group === state.group ? state.past : [...state.past, state.doc].slice(-LIMIT);
  return { ...state, doc, past, future: [], group: action.group };
}
