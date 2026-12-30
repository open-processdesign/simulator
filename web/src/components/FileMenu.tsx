import { lazy, Suspense, useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { OPEN_TYPES, useDocuments } from "@/state/Documents";
import { newFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { commandButton, commands, WORKSPACE_ACTION } from "@/lib/commands";
import { parseDocument } from "@/state/persistence";
import { useSelection } from "@/state/SelectionProvider";
import { SharePanel } from "@/views";

const FileExtras = lazy(() => import("./FileExtras"));

/** File menu: new, open, save, and the example gallery. Files are OPD JSON (`.opd.json`). */
export function FileMenu() {
  const { t } = useTranslation();
  const documents = useDocuments();
  const documentState = useFlowsheet();
  const { doc, dispatch } = documentState;
  const save = commandButton(commands.save, documentState, undefined);
  const { setSelection } = useSelection();
  const [open, setOpen] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const act = (event: Event) => {
      if ((event as CustomEvent).detail.action === "openFile") {
        fileInput.current?.click();
        setOpen(false);
      }
    };
    window.addEventListener(WORKSPACE_ACTION, act);
    return () => window.removeEventListener(WORKSPACE_ACTION, act);
  }, []);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent) {
        if (e.key === "Escape") { setOpen(false); trigger.current?.focus(); }
      } else if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const replace = (next: Flowsheet) => {
    if (documents) {
      documents.open([next]);
      setOpen(false);
      return;
    }
    const hasWork = doc.components.length > 0 || doc.units.length > 0;
    if (hasWork && !window.confirm(t("file.confirm_replace", { name: doc.name }))) return;
    dispatch({ type: "replace", doc: next });
    setSelection(null);
    setOpen(false);
    setError(null);
  };

  const onFile = async (e: ChangeEvent<HTMLInputElement>) => {
    if (documents) {
      const files = Array.from(e.target.files ?? []);
      e.target.value = "";
      setOpen(false);
      await documents.importFiles(files);
      return;
    }
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const parsed = parseDocument(await file.text());
    if (!parsed.ok) {
      setError(t(`file.error_${parsed.reason}`, { file: file.name }));
      setOpen(false);
      return;
    }
    replace(parsed.doc);
    window.location.hash = "#/flowsheet";
  };

  const item = "w-full rounded-sm px-3 py-1.5 text-left text-sm hover:bg-surface-muted";

  return (
    <div ref={root} className="relative shrink-0">
      <button
        ref={trigger}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex h-full items-center gap-1 bg-accent-fill px-4 text-sm font-medium text-on-accent hover:bg-accent-hover"
      >
        {t("file.menu")}
        <ChevronDown aria-hidden className="size-3.5" />
      </button>
      {open && (
        <div role="menu" aria-label={t("file.menu")} className="absolute left-0 top-full z-50 max-h-[80vh] w-64 overflow-y-auto rounded-md border border-border bg-surface p-1 text-text shadow-[var(--opd-shadow)]"
          onKeyDown={e => {
            if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
            e.preventDefault();
            const buttons = [...e.currentTarget.querySelectorAll<HTMLButtonElement>("[role=menuitem]:enabled")];
            const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
            const step = e.key === "ArrowDown" ? 1 : -1;
            buttons[e.key === "Home" ? 0 : e.key === "End" ? buttons.length - 1 : (index + step + buttons.length) % buttons.length]?.focus();
          }}>
          <button role="menuitem" type="button" className={item} onClick={() => {
            if (documents) { commandButton(commands.newFile, undefined, undefined).onClick(); setOpen(false); }
            else replace(newFlowsheet(t("file.untitled")));
          }}>{t("file.new")}</button>
          <button role="menuitem" type="button" className={item} onClick={commandButton(commands.openFile, undefined, undefined).onClick}>{t("file.open")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { save.onClick(); setOpen(false); }}>{save.label}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); setSharing(true); }}>{t("share.menu")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); commandButton(commands.tour, undefined, undefined).onClick(); }}>{t("tour.menu")}</button>
          <Suspense fallback={null}><FileExtras item={item} close={() => setOpen(false)} replace={replace} setError={setError} /></Suspense>
        </div>
      )}
      {sharing && <SharePanel onClose={() => setSharing(false)} />}
      <input ref={fileInput} multiple={!!documents} type="file" accept={documents ? OPEN_TYPES : ".json,application/json"} className="hidden" aria-label={t("file.open")} onChange={onFile} />
      {error && (
        <p role="alert" className="absolute left-0 top-9 z-50 w-72 rounded-md border border-error bg-surface p-2 text-xs text-error">
          {error}
          <button type="button" className="ml-2 underline" onClick={() => setError(null)}>{t("file.dismiss")}</button>
        </p>
      )}
    </div>
  );
}

/** Process name, editable in place (top bar). */
export function ProcessName() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  return (
    <input
      readOnly={readOnly}
      key={doc.name}
      aria-label={t("file.process_name")}
      dir="auto"
      defaultValue={doc.name}
      onBlur={(e) => dispatch({ type: "set_name", name: e.target.value })}
      onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
      className="w-full min-w-0 max-w-sm truncate rounded-sm text-center border border-transparent bg-transparent px-1.5 py-0.5 text-sm text-chrome-muted hover:border-chrome-raised focus:border-chrome-muted focus:text-chrome-text"
    />
  );
}
