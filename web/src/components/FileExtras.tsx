import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { commandButton, commands } from "@/lib/commands";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { usePhone } from "@/lib/useCompact";
import { cn } from "@/lib/utils";
import { useDrawingExport } from "./useExports";
import { OfflineInfo } from "./OfflineInfo";
import { openFeedImport } from "@/feeds/FeedImport";

export default function FileExtras({ item, close, replace, setError }: {
  item: string; close: () => void; replace: (doc: Flowsheet) => void; setError: (error: string | null) => void;
}) {
  const { t } = useTranslation();
  const phone = usePhone();
  const drawing = useDrawingExport();
  const drawingExport = commandButton(commands.export, useFlowsheet(), undefined);
  const [examples, setExamples] = useState<typeof EXAMPLES>();
  useEffect(() => {
    let active = true;
    void import("@/examples").then(({ EXAMPLES }) => { if (active) setExamples(EXAMPLES); }, () => { if (active) setExamples([]); });
    return () => { active = false; };
  }, []);
  return <>
    {[commands.examples, commands.recent, commands.saveAs, commands.makeCopy, commands.import,
      commands.print, commands.documentInfo, commands.closeFile].map(command => {
      const button = commandButton(command, undefined, undefined);
      return <button key={button.id} role="menuitem" type="button" className={item}
        onClick={() => { close(); button.onClick(); }}>{button.label}</button>;
    })}
    <button role="menuitem" type="button" className={item} onClick={() => { close(); openFeedImport(); }}>{t("feeds.menu")}</button>
    <div role="group" aria-label={t("file.drawing")} className="flex items-center gap-1 px-3 py-1 text-sm">
      <button type="button" role="menuitem" className="flex-1 text-start disabled:opacity-40" disabled={drawingExport.disabled}
        aria-description={drawingExport["aria-description"]} onClick={() => { close(); drawingExport.onClick(); }}>{drawingExport.label}</button>
      {(["svg", "png", "dxf"] as const).map((format) => (
        <button key={format} role="menuitem" type="button" disabled={!drawing}
          className="rounded-sm border border-border px-1.5 py-0.5 text-xs uppercase hover:border-accent disabled:opacity-40"
          onClick={() => { close(); setError(null); drawing?.(format).catch(() => setError(t("file.error_drawing"))); }}>{format}</button>
      ))}
    </div>
    <button role="menuitem" type="button" className={item} onClick={() => { close(); commandButton(commands.reportIssue, undefined, undefined).onClick(); }}>{t("report_issue.menu")}</button>
    {!phone && <div className="px-3 py-1 empty:hidden"><OfflineInfo onAction={() => close()} /></div>}
    <div className="my-1 border-t border-border" />
    <p className="px-3 py-1 text-xs font-semibold uppercase tracking-wide text-subtle">{t("file.examples")}</p>
    {!examples && <p className="px-3 py-1 text-xs text-muted">{t("run.opening")}</p>}
    {examples?.map((ex) => (
      <button key={ex.file} role="menuitem" type="button" title={ex.doc.description} className={cn(item, "flex flex-col")}
        onClick={() => { replace(structuredClone(ex.doc)); window.location.hash = "#/flowsheet"; }}>
        <span>{ex.doc.name}</span>
      </button>
    ))}
  </>;
}
