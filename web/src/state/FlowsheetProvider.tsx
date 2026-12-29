import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, useState, type Dispatch, type ReactNode } from "react";
import i18n from "@/i18n";
import { newFlowsheet, type Flowsheet } from "@/opd/types";
import type { FlowsheetAction } from "./flowsheet";
import { historyReducer, startHistory } from "./history";
import { loadDraft, saveDraft } from "./persistence";
import { decodeShare, readShareHash } from "./share";
import { allowedInAssignment } from "@/assignment/assignment";

interface FlowsheetContextValue {
  doc: Flowsheet;
  generation: number;
  dispatch: Dispatch<FlowsheetAction>;
  /** Step back or forward through the edits since the process was opened. */
  canUndo: boolean;
  canRedo: boolean;
  undo: () => void;
  redo: () => void;
  /** A shared process opened read-only (T133): edits are ignored and the draft is not touched. */
  readOnly: boolean;
  /** Leave read-only mode: the shared process becomes the user's own editable draft. */
  makeCopy: () => void;
  /** Set when a share link could not be read. */
  shareError: boolean;
  dismissShareError: () => void;
}

const FlowsheetContext = createContext<FlowsheetContextValue | null>(null);

/**
 * Holds the OPD document. Without `initial`, the last draft from this browser is restored
 * and every change is kept as the new draft (`persist`). With `persist`, a share link in the
 * URL fragment (`#share=…`) is opened as well, read-only or as a copy.
 */
export function FlowsheetProvider({ initial, persist = false, readOnly: startReadOnly = false, children }: {
  initial?: Flowsheet;
  persist?: boolean;
  readOnly?: boolean;
  children: ReactNode;
}) {
  const [{ doc, generation, past, future }, change] = useReducer(
    historyReducer,
    undefined,
    () => startHistory(initial ?? (persist ? loadDraft() : null) ?? newFlowsheet("Untitled process")),
  );
  // Edits sent by one event are one undo step.
  const group = useRef({ id: 0, open: false });
  const rawDispatch = useCallback((action: FlowsheetAction) => {
    if (!group.current.open) {
      group.current = { id: group.current.id + 1, open: true };
      setTimeout(() => { group.current.open = false; }, 0);
    }
    change({ type: "edit", action, group: group.current.id });
  }, []);
  const [readOnly, setReadOnly] = useState(startReadOnly);
  const [shareError, setShareError] = useState(false);

  const docRef = useRef(doc);
  docRef.current = doc;
  const dispatch = useCallback<Dispatch<FlowsheetAction>>((action) => {
    if (action.type === "replace") {
      setReadOnly(false); // opening another process (file, example, new) leaves the shared view
      rawDispatch(action);
    } else if (!readOnly && allowedInAssignment(docRef.current, action)) {
      rawDispatch(action);
    }
  }, [readOnly, rawDispatch]);
  const undo = useCallback(() => { if (!readOnly) change({ type: "undo" }); }, [readOnly]);
  const redo = useCallback(() => { if (!readOnly) change({ type: "redo" }); }, [readOnly]);

  useEffect(() => {
    if (!persist) return;
    const share = readShareHash(window.location.hash);
    if (!share) return;
    let cancelled = false;
    void decodeShare(share.payload).then((shared) => {
      if (cancelled) return;
      window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#/flowsheet`);
      if (!shared) {
        setShareError(true);
        return;
      }
      // An editable copy replaces this browser's draft: ask first if the draft holds work.
      const draft = loadDraft();
      const hasWork = !!draft && (draft.components.length > 0 || draft.units.length > 0);
      const copy = share.mode === "copy"
        && (!hasWork || window.confirm(i18n.t("file.confirm_replace", { name: draft!.name })));
      rawDispatch({ type: "replace", doc: shared });
      setReadOnly(!copy);
    });
    return () => { cancelled = true; };
  }, [persist, rawDispatch]);

  useEffect(() => {
    if (!persist || readOnly) return;
    const timer = setTimeout(() => saveDraft(doc), 400);
    return () => clearTimeout(timer);
  }, [doc, persist, readOnly]);

  const makeCopy = useCallback(() => {
    const draft = persist ? loadDraft() : null;
    const hasWork = !!draft && (draft.components.length > 0 || draft.units.length > 0);
    if (hasWork && !window.confirm(i18n.t("file.confirm_replace", { name: draft!.name }))) return;
    setReadOnly(false);
  }, [persist]);
  const dismissShareError = useCallback(() => setShareError(false), []);

  return (
    <FlowsheetContext.Provider value={{ doc, generation, dispatch, undo, redo, canUndo: !!past.length, canRedo: !!future.length, readOnly, makeCopy, shareError, dismissShareError }}>
      {children}
    </FlowsheetContext.Provider>
  );
}

/** Inside, the property method is the one of a unit (T344): `doc.thermo` reads it and edits go to it. */
export function UnitThermoScope({ id, children }: { id: string; children: ReactNode }) {
  const outer = useFlowsheet();
  const { doc, dispatch } = outer;
  const thermo = doc.units.find((u) => u.id === id)?.thermo;
  const value = useMemo(() => ({
    ...outer,
    doc: thermo ? { ...doc, thermo } : doc,
    dispatch: (action: FlowsheetAction) => dispatch({ type: "in_unit", id, action }),
  }), [outer, doc, thermo, dispatch, id]);
  return <FlowsheetContext.Provider value={value}>{children}</FlowsheetContext.Provider>;
}

export function useFlowsheet() {
  const value = useContext(FlowsheetContext);
  if (!value) throw new Error("useFlowsheet must be used inside <FlowsheetProvider>");
  return value;
}
