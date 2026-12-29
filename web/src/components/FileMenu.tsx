import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown } from "lucide-react";
import { OPEN_TYPES, useDocuments } from "@/state/Documents";
import type { EXAMPLES } from "@/examples";
import { newFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { commandButton, commands } from "@/lib/commands";
import { parseDocument } from "@/state/persistence";
import { useSelection } from "@/state/SelectionProvider";
import { usePhone } from "@/lib/useCompact";
import { cn } from "@/lib/utils";
import { useDrawingExport } from "./useExports";
import { OfflineInfo } from "./OfflineInfo";
import { SharePanel } from "@/views";
import { openFeedImport } from "@/feeds/FeedImport";
import { openReport } from "@/reportIssue/openReport";

/** File menu: new, open, save, and the example gallery. Files are OPD JSON (`.opd.json`). */
export function FileMenu() {
  const { t } = useTranslation();
  const phone = usePhone();
  const documents = useDocuments();
  const documentState = useFlowsheet();
  const { doc, dispatch } = documentState;
  const save = commandButton(commands.save, documentState, undefined);
  const { setSelection } = useSelection();
  const [open, setOpen] = useState(false);
  const [examples, setExamples] = useState<typeof EXAMPLES>();
  const [sharing, setSharing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const drawing = useDrawingExport();

  useEffect(() => {
    if (!open) return;
    if (!examples) void import("@/examples").then(({ EXAMPLES }) => setExamples(EXAMPLES), () => setExamples([]));
  }, [open, examples]);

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
        <div role="menu" aria-label={t("file.menu")} className="absolute left-0 top-full z-50 max-h-[80vh] w-72 overflow-y-auto rounded-md border border-border bg-surface p-1 text-text shadow-[var(--opd-shadow)]">
          <button role="menuitem" type="button" className={item} onClick={() => replace(newFlowsheet(t("file.untitled")))}>{t("file.new")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => fileInput.current?.click()}>{t("file.open")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { save.onClick(); setOpen(false); }}>{save.label}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); openFeedImport(); }}>{t("feeds.menu")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); setSharing(true); }}>{t("share.menu")}</button>
          <div role="group" aria-label={t("file.drawing")} className="flex items-center gap-1 px-3 py-1 text-sm">
            <span className="flex-1">{t("file.drawing")}</span>
            {(["svg", "png", "dxf"] as const).map((format) => (
              <button key={format} role="menuitem" type="button" disabled={!drawing}
                className="rounded-sm border border-border px-1.5 py-0.5 text-xs uppercase hover:border-accent disabled:opacity-40"
                onClick={() => { setOpen(false); setError(null); drawing?.(format).catch(() => setError(t("file.error_drawing"))); }}>{format}</button>
            ))}
          </div>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); commandButton(commands.tour, undefined, undefined).onClick(); }}>{t("tour.menu")}</button>
          <button role="menuitem" type="button" className={item} onClick={() => { setOpen(false); openReport(); }}>{t("report_issue.menu")}</button>
          {!phone && <div className="px-3 py-1 empty:hidden"><OfflineInfo onAction={() => setOpen(false)} /></div>}
          <div className="my-1 border-t border-border" />
          <p className="px-3 py-1 text-xs font-semibold uppercase tracking-wide text-subtle">{t("file.examples")}</p>
          {!examples && <p role="status" className="px-3 py-1 text-xs text-muted">{t("run.opening")}</p>}
          {examples?.map((ex) => (
            <button key={ex.file} role="menuitem" type="button" title={ex.doc.description} className={cn(item, "flex flex-col")}
              onClick={() => { replace(structuredClone(ex.doc)); window.location.hash = "#/flowsheet"; }}>
              <span>{ex.doc.name}</span>
            </button>
          ))}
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
