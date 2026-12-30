import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useCanvas } from "@/state/canvas";
import { useEngine } from "@/engine/EngineProvider";
import { useRun } from "@/state/RunProvider";
import { getWorkspace } from "@/state/workspace";
import { downloadDocumentAs, fileName } from "@/state/persistence";
import { recentCopy, recentDocuments } from "@/state/recentDocuments";
import { drawingValue, useDrawingExport } from "@/components/useExports";
import { useUnits } from "@/units/UnitSetProvider";
import { commandButton, commands, type AddTarget, type Objects } from "@/lib/commands";
import { SOURCES, METHODS } from "@/thermo/methods";
import type { Alignment, Axis } from "./align";
import { UNITS, unitDef } from "./catalog";

export const panelNames: Record<string, string> = {
  recent: commands.recent.name, saveAs: commands.saveAs.name, makeCopy: commands.makeCopy.name,
  export: commands.export.name, print: commands.print.name, documentInfo: commands.documentInfo.name, version: commands.version.name,
  methodSources: commands.methodSources.name, quickAccess: commands.quickAccess.name, shortcuts: commands.shortcuts.name,
  align: commands.align.name, distribute: commands.distribute.name, reconnect: commands.reconnect.name, add: commands.add.name,
};
const button = "rounded-md border border-border px-3 py-2 text-start text-sm hover:bg-surface-muted disabled:opacity-40";

export function WorkspaceAction({ action, value, close }: { action: string; value?: unknown; close: () => void }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const desk = useDocuments();
  const { actions } = useCanvas();
  const { status } = useEngine();
  const { snapshot } = useRun();
  const drawing = useDrawingExport();
  const units = useUnits();
  const sheet = desk?.book.sheets.find(s => s.id === desk.book.active);
  const [name, setName] = useState(action === "saveAs" ? fileName(doc) : doc.name);
  const [error, setError] = useState(false);
  const [end, setEnd] = useState<"from" | "to">("to");
  const row = (binding: ReturnType<typeof commandButton>, label = binding.label) =>
    <button key={label} type="button" className={button} aria-disabled={binding.disabled}
      aria-description={binding["aria-description"]} onClick={() => {
        if (!binding.disabled) close();
        binding.onClick();
      }}>{label}{binding.disabled && <small className="block text-muted">{binding["aria-description"]}</small>}</button>;
  let body;
  switch (action) {
    case "saveAs":
    case "makeCopy":
      body = <form className="flex flex-wrap items-end gap-2" onSubmit={e => {
        e.preventDefault();
        if (!name.trim()) return;
        if (action === "saveAs") {
          if (sheet && desk) desk.save(sheet, name);
          else downloadDocumentAs(doc, name);
        } else {
          const { results: _results, ...copy } = structuredClone(doc);
          desk?.open([{ ...copy, name: name.trim() }]);
        }
        close();
      }}>
        <label className="grid flex-1 gap-1">{t("file.process_name")}
          <input autoFocus value={name} onFocus={e => e.target.select()} onChange={e => setName(e.target.value)} className={button} />
        </label>
        <button type="submit" className={button} disabled={!name.trim()}>{t(action === "saveAs" ? "file.save" : commands.makeCopy.name)}</button>
      </form>;
      break;
    case "recent": {
      const entries = recentDocuments();
      body = entries.length ? entries.map(item => <button key={item.id} type="button" className={button} onClick={() => {
        close();
        if (desk?.book.sheets.some(s => s.id === item.id)) desk.activate(item.id);
        else {
          const copy = recentCopy(item.id);
          if (copy && desk) desk.open([copy]);
          else commandButton(commands.openFile, undefined, undefined).onClick();
        }
      }}><span className="block">{item.name}</span><time className="text-xs text-muted">
        {new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeStyle: "short" }).format(item.date)}
      </time></button>) : <p>{t("studio.none")}</p>;
      break;
    }
    case "export":
      body = drawing ? (["svg", "png", "dxf"] as const).map(format =>
        <button key={format} type="button" className={button} onClick={() => {
          setError(false);
          void drawing(format).then(close, () => setError(true));
        }}>{format.toUpperCase()}</button>) : <p>{t("studio.pick")}</p>;
      break;
    case "print":
      body = <><strong>{doc.name}</strong>
        <button type="button" className={button} onClick={() => {
          setError(false);
          void Promise.all([import("@/report/figure"), import("@/report/render")]).then(([{ flowsheetSvg }, render]) => {
            const look = getWorkspace();
            const pid = look.drawing === "pid" ? { value: drawingValue(units, i18n.language) } : undefined;
            const figure = doc.units.length ? flowsheetSvg(doc, snapshot.full?.results, look, pid) : null;
            const title = render.escapeHtml(doc.name);
            const description = render.escapeHtml(doc.description ?? "");
            render.printHtml(render.htmlPage(doc.name, i18n.language, `<h1>${title}</h1><p>${description}</p>`
              + (figure ? `<div class="fig">${figure.svg}</div>` : ""), "A4 landscape"));
            close();
          }).catch(() => setError(true));
        }}>{t(commands.print.name)}</button></>;
      break;
    case "documentInfo":
      body = <><strong>{doc.name}</strong>{doc.description && <p>{doc.description}</p>}
        <p>{t("status_bar.size", { units: doc.units.length, streams: doc.streams.length })}</p><p>{doc.thermo.package}</p></>;
      break;
    case "version":
      body = <><p>{t("app.name")} {__APP_VERSION__}</p>
        <p>{status.state === "ready" ? status.version : t(status.state === "loading" ? "engine.loading" : "engine.failed")}</p></>;
      break;
    case "methodSources": {
      const method = METHODS.find(m => m.id === doc.thermo.package);
      const sources = [...new Set([method?.range.source, ...(method?.limits.map(limit => limit.source) ?? [])])];
      body = <><strong>{doc.thermo.package}</strong>{sources.map(key => {
        const source = key && SOURCES[key];
        return source ? <p key={key}>{source.url ? <a className="underline" href={source.url} target="_blank" rel="noreferrer">{source.text}</a> : source.text}</p> : null;
      })}</>;
      break;
    }
    case "align":
    case "distribute": {
      const directions: (Alignment | Axis)[] = action === "align" ? ["left", "center", "right", "top", "middle", "bottom"] : ["horizontal", "vertical"];
      body = actions && directions.map(direction => row(actions.bind(commands[action], { objects: value as Objects, direction }), t(`workspace_cmd.${direction}`)));
      break;
    }
    case "reconnect": {
      const stream = doc.streams.find(s => s.id === value);
      body = stream && actions && <>
        <strong>{stream.id} · {stream.from.unit} → {stream.to.unit}</strong>
        <label className="flex gap-2">{t(commands.reconnect.name)}
          <select className={button} value={end} onChange={e => setEnd(e.target.value === "from" ? "from" : "to")}>
            <option value="from">{t(commands.source.name)}</option>
            <option value="to">{t(commands.target.name)}</option>
          </select>
        </label>
        {doc.units.flatMap(unit => (unitDef(unit.type)?.[end === "from" ? "outlets" : "inlets"] ?? [])
          .map(port => row(actions.bind(commands.reconnect, { id: stream.id, end, port: { unit: unit.id, port } }),
            `${unit.id} · ${t(`flowsheet.ports.${port}`, { defaultValue: port })}`)))}
      </>;
      break;
    }
    case "add": {
      const { to, name } = value as { to: AddTarget; name: string };
      const command = [commands.add, commands.addAfter, commands.insert].find(cmd => cmd.name === name) ?? commands.add;
      body = actions && UNITS.filter(unit => unit.available && ("at" in to ||
        (unit.inlets.length && (!("stream" in to) || unit.outlets.length))))
        .map(unit => row(actions.bind(command, { to, type: unit.type }), t(`units.${unit.type}`)));
      break;
    }
  }
  return <div className="grid max-h-[60dvh] gap-2 overflow-auto p-4">
    {body}{error && <p role="alert">{t("file.error_drawing")}</p>}
  </div>;
}
