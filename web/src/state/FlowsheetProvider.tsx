import { createContext, useCallback, useContext, useEffect, useReducer, useRef, useState, type Dispatch, type ReactNode } from "react";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { flowsheetReducer, type FlowsheetAction } from "./flowsheet";
import { loadDraft, saveDraft } from "./persistence";
import { decodeShare, readShareHash } from "./share";
import { allowedInAssignment } from "@/assignment/assignment";

interface FlowsheetContextValue {
  doc: Flowsheet;
  dispatch: Dispatch<FlowsheetAction>;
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
  const [doc, rawDispatch] = useReducer(
    flowsheetReducer,
    undefined,
    () => initial ?? (persist ? loadDraft() : null) ?? emptyFlowsheet("Untitled process"),
  );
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
  }, [readOnly]);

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
  }, [persist]);

  useEffect(() => {
    if (!persist || readOnly) return;
    const timer = setTimeout(() => saveDraft(doc), 400);
    return () => clearTimeout(timer);
  }, [doc, persist, readOnly]);

  const makeCopy = useCallback(() => {
    const draft = loadDraft();
    const hasWork = !!draft && (draft.components.length > 0 || draft.units.length > 0);
    if (hasWork && !window.confirm(i18n.t("file.confirm_replace", { name: draft!.name }))) return;
    setReadOnly(false);
  }, []);
  const dismissShareError = useCallback(() => setShareError(false), []);

  return (
    <FlowsheetContext.Provider value={{ doc, dispatch, readOnly, makeCopy, shareError, dismissShareError }}>
      {children}
    </FlowsheetContext.Provider>
  );
}

export function useFlowsheet() {
  const value = useContext(FlowsheetContext);
  if (!value) throw new Error("useFlowsheet must be used inside <FlowsheetProvider>");
  return value;
}
