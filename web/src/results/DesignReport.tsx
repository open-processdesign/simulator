import { ArrowDown, ArrowUp } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useEngine } from "@/engine/EngineProvider";
import { REPORT_START } from "@/lib/commands";
import type { Flowsheet } from "@/opd/types";
import { publishReport, type FrozenReport } from "@/report/export";
import { reportRun } from "@/report/parts";
import { freezeReport, reportScope, TITLES } from "@/report/scoped";
import { deleteTemplate, moveSection, renameTemplate, saveTemplate, setCurrent, STARTS, TEMPLATE_LIMIT,
  toggleSection, useReportDesign, type ReportDesign, type StartKey } from "@/report/template";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { useWorkspace } from "@/state/workspace";
import { useUnits } from "@/units/UnitSetProvider";
import { MarginFields } from "./DocumentsSection";
import { tableView } from "./tableSelection";

const control = "block min-h-9 w-full rounded-sm border border-border-strong bg-surface px-2 text-text";
const check = "accent-[var(--opd-accent)]";
const modes = ["summary", "full", "sheets", "own"] as const;
const partOn = (design: ReportDesign, key: string) => design.sections.some(section => section.key === key && section.on);
const startFromHash = () => window.location.hash.split("/")[3] ?? "";

export function DesignReport({ doc }: { doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const current = useRun();
  const { client } = useEngine();
  const units = useUnits();
  const look = useWorkspace();
  const { selection } = useSelection();
  const { current: design, templates } = useReportDesign();
  const [start, setStart] = useState<StartKey>("own");
  const [streamIds, setStreamIds] = useState<string[]>();
  const [unitIds, setUnitIds] = useState<string[]>();
  const [chartRevision, updateCharts] = useState(0);
  const [templateId, chooseTemplate] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [frozen, setFrozen] = useState<{ token: object; report: FrozenReport }>();
  const preview = useRef<HTMLDivElement>(null);
  const templateControl = useRef<HTMLSelectElement>(null);
  const lang = i18n.resolvedLanguage ?? "en";
  const available = useMemo(() => reportRun(doc, current), [doc, current.snapshot, current.identity, current.lastSuccess]);
  const table = tableView(doc, current.document);
  const selected = {
    streams: streamIds ?? (table?.source === "streams" ? table.ids : selection?.kind === "stream" ? [selection.id] : []),
    units: unitIds ?? (selection?.kind === "unit" ? [selection.id] : table?.source === "units" ? table.ids : []),
  };
  const selectionKey = JSON.stringify(selected);
  const scope = useMemo(() => available && reportScope(doc, available, design, selected), [doc, available, design, selectionKey]);
  const token = useMemo(() => ({}), [available, design, lang, units.set, look, selectionKey, chartRevision]);
  const active = useRef<object | null>(null);
  useLayoutEffect(() => {
    active.current = token;
    return () => { active.current = null; };
  }, [token]);

  useEffect(() => {
    const changed = () => { active.current = null; updateCharts(n => n + 1); };
    window.addEventListener("opd:chart-data", changed);
    window.addEventListener("storage", changed);
    return () => {
      window.removeEventListener("opd:chart-data", changed);
      window.removeEventListener("storage", changed);
    };
  }, []);

  const applyStart = (mode: StartKey) => {
    setStart(mode);
    setCurrent(STARTS[mode]);
    chooseTemplate("");
    setName("");
    setError("");
  };
  useEffect(() => {
    const open = () => {
      const mode = startFromHash();
      if (modes.includes(mode as StartKey)) applyStart(mode as StartKey);
      if (mode === "streams" || mode === "drawing" || mode === "instruments") {
        setStart("own");
        chooseTemplate("");
        setName("");
        setError("");
        const base = STARTS.own;
        const sections = mode === "drawing" ? ["flowsheet", "pid", "issues"] : [mode, "issues"];
        setCurrent({ ...base, streams: mode === "streams" ? "selected" : "all",
          sections: base.sections.map(s => ({ ...s, on: sections.includes(s.key) })) });
      }
      if (mode === "templates") templateControl.current?.focus();
      if (["preview", "pdf", "word", "print"].includes(mode)) {
        const target = preview.current?.querySelector<HTMLButtonElement>(`button[data-format="${mode}"]:enabled`);
        (target ?? preview.current?.querySelector<HTMLButtonElement>("button:enabled"))?.focus();
      }
    };
    open();
    window.addEventListener("hashchange", open);
    window.addEventListener(REPORT_START, open);
    return () => {
      window.removeEventListener("hashchange", open);
      window.removeEventListener(REPORT_START, open);
    };
  }, []);

  const fresh = !!available && frozen?.token === token;
  const eligible = () => active.current === token;
  const stale = () => { if (active.current) setError(t("report_publish.stale")); };
  const change = (patch: Partial<ReportDesign>) => setCurrent({ ...design, ...patch });
  const reportError = (e: unknown) => { if (eligible()) setError(t("report.failed", { error: e instanceof Error ? e.message : String(e) })); };
  const build = async () => {
    if (!available || !scope || !eligible()) return;
    setError("");
    setBusy(true);
    try {
      const report = await freezeReport({ source: available, current, design, scope, look, t: i18n.getFixedT(lang), units, lang, client });
      if (eligible()) setFrozen({ token, report });
      else stale();
    } catch (e) { reportError(e); }
    finally { setBusy(false); }
  };
  const publish = async (format: "pdf" | "docx") => {
    if (!fresh || !frozen) return stale();
    setError("");
    setBusy(true);
    try { await publishReport(format, frozen.report, eligible, stale); }
    catch (e) { if (eligible()) reportError(e); else stale(); }
    finally { setBusy(false); }
  };
  const templateAction = (action: "save" | "rename" | "delete") => {
    const reason = action === "save" ? saveTemplate(name, design) : action === "rename"
      ? renameTemplate(templateId, name) : deleteTemplate(templateId);
    setError(reason ? t(`report_publish.${reason}`, { limit: TEMPLATE_LIMIT }) : "");
    if (action === "delete" && !reason) { chooseTemplate(""); setName(""); }
  };
  const selectedTemplate = templates.find(template => template.id === templateId);
  const setTemplate = (id: string) => {
    chooseTemplate(id);
    const template = templates.find(item => item.id === id);
    setName(template?.name ?? "");
    if (template) {
      setStart("own");
      setCurrent({ ...template.design, author: design.author, project: design.project });
    }
  };
  const select = <K extends "page" | "margin" | "streams" | "units">(key: K, label: string, options: [ReportDesign[K], string][]) => (
    <label className="min-w-0 text-sm">{t(label)}
      <select className={control} value={design[key]} onChange={e => change({ [key]: e.target.value })}>
        {options.map(([value, text]) => <option key={value} value={value}>{t(text)}</option>)}
      </select>
    </label>
  );
  const pick = (kind: "streams" | "units") => {
    const label = t(`table_view.${kind}`);
    const entries = kind === "streams" ? doc.streams : doc.units.filter(u => u.type !== "feed" && u.type !== "product");
    const ids = selected[kind];
    const set = kind === "streams" ? setStreamIds : setUnitIds;
    return <details className="text-sm">
      <summary className="cursor-pointer">{label} ({ids.length})</summary>
      <div className="max-h-40 overflow-auto rounded-sm border border-border p-2">
        {entries.map(({ id, label }) => (
          <label className="flex min-h-8 items-center gap-2 break-all" key={id}>
            <input className={check} type="checkbox" checked={ids.includes(id)}
              onChange={e => set(e.target.checked ? [...ids, id] : ids.filter(item => item !== id))} />
            <span>{label ? `${id} · ${label}` : id}</span>
          </label>
        ))}
      </div>
    </details>;
  };
  return (
    <div className="grid min-w-0 gap-5 xl:grid-cols-[minmax(16rem,1fr)_minmax(0,2fr)]">
      <div className="flex min-w-0 flex-col gap-3">
        <div className="flex items-end gap-2">
          <label className="min-w-0 flex-1 text-sm">{t("report_publish.start")}
            <select className={control} value={start} onChange={e => applyStart(e.target.value as StartKey)}>
              {modes.map(mode => <option key={mode} value={mode}>{t(mode === "own" ? "report_publish.own" : mode === "sheets" ? "datasheet.button" : mode === "summary" ? "report_publish.summary" : "report_publish.full")}</option>)}
            </select>
          </label>
          <Button variant="secondary" onClick={() => applyStart(start)}>{t("report_publish.reset")}</Button>
        </div>
        <fieldset className="rounded-md border border-border px-2 pb-2">
          <legend className="px-1 text-sm font-medium">{t("report.parts")}</legend>
          <ol className="divide-y divide-border">
            {design.sections.map(({ key, on }, index) => {
              const label = t(TITLES[key]);
              const reason = on && scope?.reason(key);
              return <li key={key} className="flex items-center justify-between gap-1 py-1">
                <label className="flex min-w-0 items-center gap-2 break-words text-sm">
                  <input className={check} type="checkbox" disabled={key === "issues"} checked={on}
                    onChange={() => setCurrent(toggleSection(design, key))} />
                  <span>{label}{reason && <small className="block text-muted">{t(reason)}</small>}</span>
                </label>
                <div className="flex shrink-0">
                  <Button className="h-9 w-9 px-0" variant="ghost" aria-label={t("table_view.up", { label })} disabled={!index}
                    onClick={() => setCurrent(moveSection(design, key, -1))}><ArrowUp aria-hidden /></Button>
                  <Button className="h-9 w-9 px-0" variant="ghost" aria-label={t("table_view.down", { label })} disabled={index === design.sections.length - 1}
                    onClick={() => setCurrent(moveSection(design, key, 1))}><ArrowDown aria-hidden /></Button>
                </div>
              </li>;
            })}
          </ol>
        </fieldset>
        <div className="grid gap-2 sm:grid-cols-2">
          {select("page", "report_publish.a4", [["portrait", "report_publish.portrait"], ["landscape", "report_publish.landscape"]])}
          {select("margin", "report_publish.margins", [["normal", "report_publish.normal"], ["narrow", "report_publish.narrow"]])}
          {select("streams", "table_view.streams", [["all", "report_publish.all"], ["selected", "report_publish.selected"]])}
          {select("units", "table_view.units", [["all", "report_publish.all"], ["selected", "report_publish.selected"]])}
          {(["project", "author"] as const).map(key => <label className="text-sm" key={key}>{t(`report_publish.${key}`)}
            <input className={control} value={design[key]} maxLength={120} onChange={e => change({ [key]: e.target.value })} />
          </label>)}
        </div>
        {design.streams === "selected" && pick("streams")}
        {design.units === "selected" && pick("units")}
        {(partOn(design, "equipment") || partOn(design, "lines")) && <MarginFields compact />}
        <fieldset className="grid gap-2 rounded-md border border-border px-2 pb-2">
          <legend className="px-1 text-sm font-medium">{t("report_publish.templates")}</legend>
          <p className="text-xs text-muted">{t("report_publish.limit", { limit: TEMPLATE_LIMIT })}</p>
          <select aria-label={t("report_publish.templates")} className={control} ref={templateControl}
            value={selectedTemplate?.id ?? ""} onChange={e => setTemplate(e.target.value)}>
            <option value="">{t("report_publish.own")}</option>
            {templates.map(template => <option key={template.id} value={template.id}>{template.name}</option>)}
          </select>
          <input aria-label={t("report_publish.name")} placeholder={t("report_publish.name")} className={control} value={name}
            maxLength={60} onChange={e => setName(e.target.value)} />
          <div className="flex flex-wrap gap-1">
            <Button variant="secondary" disabled={!name.trim()} onClick={() => templateAction("save")}>{t("actions.save")}</Button>
            <Button variant="secondary" disabled={!selectedTemplate || !name.trim()} onClick={() => templateAction("rename")}>{t("xy_keep.rename")}</Button>
            <Button variant="secondary" disabled={!selectedTemplate} onClick={() => templateAction("delete")}>{t("menu.delete")}</Button>
          </div>
        </fieldset>
      </div>
      <section className="flex min-w-0 flex-col gap-3" aria-label={t("xy_chart.preview")}>
        <div className="flex flex-wrap gap-2" ref={preview}>
          <Button data-format="preview" disabled={!available || busy} onClick={() => void build()}>
            {t(frozen ? "report_publish.refresh" : "xy_chart.preview")}
          </Button>
          <Button data-format="pdf" variant="secondary" disabled={!fresh || busy} onClick={() => void publish("pdf")}>{t("report.pdf")}</Button>
          <Button data-format="word" variant="secondary" disabled={!fresh || busy} onClick={() => void publish("docx")}>{t("report.docx")}</Button>
          <Button data-format="print" variant="secondary" disabled={!fresh || busy} onClick={() => void publish("pdf")}>{t("report_publish.print")}</Button>
        </div>
        {busy && <p role="status" className="text-sm text-muted">{t("run.opening")}</p>}
        {error && <p role="alert" className="text-sm text-error">{error}</p>}
        {frozen && !fresh && <p role="status" className="text-sm text-warn-text">{t("report_publish.stale")}</p>}
        {!available && <p className="text-sm text-muted">{t("table_view.stale")}</p>}
        {frozen && <iframe title={t("xy_chart.preview")} sandbox="" className="h-[75vh] min-h-96 w-full rounded-md border border-border bg-white"
          srcDoc={frozen.report.html} />}
      </section>
    </div>
  );
}
