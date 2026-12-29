import { useEffect, useRef, useState, type PointerEvent } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import { useCalculation } from "@/analysis/shared";
import { Button } from "@/components/ui/button";
import { IssueList } from "@/results/IssueList";
import { advanceInput, InputBlock, InputRow, InputTable } from "@/components/InputTable";
import { emptyInput } from "@/components/nextInput";
import type { EngineIssue } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import type { Quantity } from "@/opd/types";
import { cn } from "@/lib/utils";
import { usePhone } from "@/lib/useCompact";
import { ProfileCharts } from "@/results/ProfileChart";
import { StepButton } from "@/results/StepButton";
import { streamAsked, streamTraces } from "@/results/streamSteps";
import { resultName, unitSteps } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { useSelection, type SettingsTab, type SettingsTarget } from "@/state/SelectionProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { UnitSymbol, symbolKey } from "./icons";
import { Connections } from "./Connections";
import { FeedWindow } from "./FeedWindow";
import { missingInputs } from "./missingInputs";
import { pictureOf } from "./pictures";
import { StreamInputs, UnitInputs, UnitIssues, UnitSpecific, hasSizing } from "./SidePanel";
import { SymbolChoice, currentSubtype } from "./SymbolPicker";

const WIDTH = 460;

/** A touch screen opens its keyboard with the cursor. */
const touch = () => typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;

/**
 * Settings of one unit or stream in a window over the flowsheet (T169), opened with a double click
 * or from the right-click menu. It does not block the flowsheet and can be moved by its title.
 * While a unit misses a required input it opens there, with the cursor in the first empty one (T1309).
 * On a phone it fills the screen (T172). Changes apply at once, as in the side panel, and can be undone.
 */
export function SettingsWindow({ target, issues, onClose, onTab }: {
  target: SettingsTarget;
  issues: EngineIssue[] | null;
  onClose: () => void;
  onTab: (tab: SettingsTab) => void;
}) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const { setSelection, setSettings } = useSelection();
  const { run, stale } = useRun();
  const phone = usePhone();
  const root = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState(() => ({ left: Math.max(8, (window.innerWidth - WIDTH) / 2), top: Math.max(8, window.innerHeight * 0.14) }));
  const results = run.state === "done" && !stale ? run.results : null;
  const unit = target.kind === "unit" ? doc.units.find((u) => u.id === target.id) : undefined;
  const stream = target.kind === "stream" ? doc.streams.find((s) => s.id === target.id) : undefined;
  const item = unit ?? stream;

  // Read once, when the window opens for this unit: entering the last value must not turn the page.
  const missingNow = () => (unit && !target.tab ? missingInputs(unit, doc, issues) : []);
  const [opened, setOpened] = useState(() => ({ target, missing: missingNow() }));
  if (opened.target !== target) setOpened({ target, missing: target.tab ? opened.missing : missingNow() });
  const { missing } = opened;

  useEffect(() => { root.current?.focus(); }, [target.kind, target.id]);
  useEffect(() => {
    const input = root.current && missing.length ? emptyInput([root.current], missing) : undefined;
    input?.scrollIntoView?.({ block: "center" });
    if (!phone && !touch()) input?.focus({ preventScroll: true });
  }, [missing]); // eslint-disable-line react-hooks/exhaustive-deps -- once per opening, not when the window is resized
  useEffect(() => {
    if (target.kind === "unit" && target.tab === "results") root.current?.querySelector("[data-window-results]")?.scrollIntoView?.({ block: "start" });
  }, [target]);
  // The unit was deleted, or undone, while its window was open.
  useEffect(() => { if (!item) onClose(); }, [item, onClose]);
  if (!item) return null;

  const isFeed = !!stream && doc.units.find((u) => u.id === stream.from.unit)?.type === "feed";
  const feedWindow = unit?.type === "feed" && !doc.assignment;
  const feedLine = feedWindow ? doc.streams.find((s) => s.from.unit === unit.id) : undefined;
  const unitValues = unit && results?.units[unit.id];
  const profile = unit && results?.profiles?.[unit.id];
  const sizing = !!unit && (hasSizing(unit.type) || !!profile || !["feed", "product"].includes(unit.type));
  const streamId = stream?.id ?? (unit?.type === "product" ? doc.streams.find((s) => s.to.unit === unit.id)?.id : undefined);
  const tabs: SettingsTab[] = feedWindow ? ["inputs", "drawing"] : unit
    ? ["inputs", ...(sizing ? ["specific" as const] : []), "drawing"]
    : isFeed ? ["inputs", "results"] : ["results"];
  const tab = target.tab && tabs.includes(target.tab) ? target.tab : tabs[0];
  const picture = unit && pictureOf(unit.type, currentSubtype(unit, doc.layout?.[unit.id]?.symbol));
  const openStream = (id: string) => {
    const selected = { kind: "stream" as const, id };
    setSelection(selected);
    setSettings(selected);
  };
  const resultRows = <ResultRows key={item.id} results={results} streamId={streamId} unitId={unit?.id} />;
  const showResultRows = streamId || (unitValues && Object.keys(unitValues).length > 0) || target.tab === "results" || unit?.type === "product";

  const drag = (e: PointerEvent<HTMLElement>) => {
    if ((e.target as Element).closest("button")) return;
    e.preventDefault();
    const from = { x: e.clientX - at.left, y: e.clientY - at.top };
    const move = (m: globalThis.PointerEvent) => setAt({
      left: Math.min(window.innerWidth - 80, Math.max(80 - WIDTH, m.clientX - from.x)),
      top: Math.min(window.innerHeight - 40, Math.max(0, m.clientY - from.y)),
    });
    const stop = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", stop); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
  };

  return createPortal(
    <div ref={root} role="dialog" aria-label={t("settings.title", { id: item.id })} tabIndex={-1}
      style={phone ? { inset: 0 } : { ...at, width: `min(${WIDTH}px, calc(100vw - 16px))` }}
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); else advanceInput(e); }}
      className={cn("nokey settings-window fixed z-40 flex flex-col overflow-hidden bg-surface-muted text-text outline-none",
        !phone && "rounded-md border border-border-strong shadow-[var(--opd-shadow)]", !phone && "max-h-[calc(100vh-9rem)]")}>
      <header onPointerDown={phone ? undefined : drag} className="flex shrink-0 cursor-move touch-none select-none items-center gap-3 bg-chrome px-3 py-2 text-chrome-text">
        {unit && <button type="button" aria-label={t("symbols.title")} title={t("symbols.title")} onClick={() => onTab(feedWindow && tab === "drawing" ? "inputs" : "drawing")}
          className="flex size-14 shrink-0 cursor-pointer items-center justify-center rounded-sm bg-surface p-0.5 text-text">
          {picture ? <img src={picture} alt="" className="size-full object-contain" /> : <UnitSymbol type={symbolKey(unit, unitValues ?? undefined, doc.layout?.[unit.id]?.symbol)} color={doc.layout?.[unit.id]?.color} className="size-full" />}
        </button>}
        <div className="min-w-0 flex-1">
          <h2 className="num text-base font-semibold leading-5">{item.id}</h2>
          <p className="truncate text-xs text-chrome-muted">
            {unit ? [t(`units.${unit.type}`), unit.label].filter(Boolean).join(" · ")
              : t("flowsheet.from_to", { from: stream!.from.unit, to: stream!.to.unit })}
          </p>
        </div>
        <button type="button" aria-label={t("settings.close")} title={t("settings.close")} onClick={onClose}
          className="rounded-sm p-1 text-chrome-muted hover:bg-chrome-raised hover:text-chrome-text"><X aria-hidden className="size-4" /></button>
      </header>
      {(!feedWindow || tab === "drawing") && <div role="tablist" aria-label={t("settings.tabs")} className="flex shrink-0 border-b border-border-strong bg-surface px-2">
        {tabs.map((key) => (
          <button key={key} type="button" role="tab" aria-selected={key === tab} onClick={() => onTab(key)}
            className={cn("-mb-px border-b-2 px-3 py-1.5 text-sm", key === tab ? "border-accent font-medium" : "border-transparent text-muted hover:text-text")}>
            {key === "inputs" || key === "results" ? t(`panel.${key}`) : key === "drawing" ? t("symbols.title") : t("equipment_window.sizing")}
          </button>
        ))}
      </div>}
      <div role={feedWindow && tab === "inputs" ? undefined : "tabpanel"} className="min-h-0 flex-1 overflow-y-auto p-4">
        {stream && tab === "results" ? <InputTable label={t("panel.results")}>{resultRows}</InputTable>
          : tab === "drawing" ? (
            <fieldset disabled={readOnly} className="m-0 min-w-0 rounded-md border border-border bg-surface p-0">
              <SymbolChoice unit={unit!} />
            </fieldset>
          ) : tab === "specific" ? <>
            <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0">
              {hasSizing(unit!.type) && <UnitSpecific unit={unit!} section="sizing" />}
            </fieldset>
            {profile && <ProfileCharts unitId={unit!.id} profile={profile} doc={doc} />}
            <WindowCost key={unit!.id} unitId={unit!.id} results={results} />
          </> : (
            <div key={item.id} className="flex min-w-0 flex-col gap-4">
              {stream ? <fieldset disabled={readOnly} className="min-w-0"><StreamInputs stream={stream} /></fieldset>
                : feedWindow ? <>
                  <fieldset disabled={readOnly} className="flex min-w-0 flex-col gap-4"><FeedWindow unit={unit} plantResult={feedLine && results?.streams[feedLine.id]} /></fieldset>
                  <InputTable label={t("connections.title")}><Connections unit={unit} onStream={openStream} /></InputTable>
                </>
                : <>
                  <UnitInputs unit={unit!} onStream={openStream}>{showResultRows && resultRows}</UnitInputs>
                  <UnitIssues unit={unit!} issues={issues} />
                </>}
            </div>
          )}
      </div>
      <footer className="flex shrink-0 items-center justify-between gap-2 border-t border-border bg-surface px-3 py-2">
        <span className="text-xs text-muted">{readOnly || phone ? "" : t("settings.applied")}</span>
        <button type="button" onClick={onClose} className="h-7 rounded-sm border border-border-strong bg-surface px-3 text-sm hover:bg-surface-muted">{t("settings.close")}</button>
      </footer>
    </div>,
    document.body,
  );
}


function ResultRows({ results, streamId, unitId }: {
  results: RunResults | null | undefined; streamId?: string; unitId?: string;
}) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { run, stale } = useRun();
  const units = useUnits();
  const state = streamId ? results?.streams[streamId] : undefined;
  const unit = doc.units.find((u) => u.id === unitId);
  const pumpOutletId = unit?.type === "pump" ? doc.streams.find((s) => s.from.unit === unitId)?.id : undefined;
  const pumpOutlet = pumpOutletId ? results?.streams[pumpOutletId] : undefined;
  const unitValues = unitId ? results?.units[unitId] ?? {} : {};
  const streamFields = state
    ? ["temperature", "pressure", "molar_flow", "vapor_fraction", "molar_enthalpy", "mass_flow", "volumetric_flow"] as const
    : ["pressure", "mass_flow", "volumetric_flow"] as const;
  const streamValues = state ?? pumpOutlet;
  const values: [string, Quantity, string?][] = [
    ...Object.entries(unitValues),
    ...streamFields.flatMap((key): [string, Quantity, string?][] =>
      streamValues?.[key] && !unitValues[key] ? [[key, streamValues[key], streamId ?? pumpOutletId]] : []),
  ];
  const steps = unitSteps(doc, results, unitId ?? "");
  return <>
    <InputBlock><h3 data-window-results className="font-semibold">{t("panel.results")} {state && unitId && <span className="num text-muted">{streamId}</span>}</h3></InputBlock>
    {!values.length && <InputBlock><p className="text-muted">{stale ? t("results.stale") : t("dock.empty")}</p></InputBlock>}
    {values.map(([name, q, source]) => {
      const label = t([`flowsheet.specs.${name}`, `properties.${name}`], { defaultValue: resultName(t, name) });
      return <InputRow key={name} label={label}>
        <div className="flex items-center justify-end gap-1 text-muted">
          <output className="num break-all text-end">{formatNumber(units.toDisplay(name, q.value), i18n.resolvedLanguage, units.digits(name))} {units.unit(name)}</output>
          <StepButton label={label} results={() => [{ id: name, label, ...(source && results
            ? streamAsked(t, doc, results, streamTraces(run), source, name, q.value)
            : steps(name, q.value)) }]} />
        </div>
      </InputRow>;
    })}
    {state && doc.components.map((c) => <InputRow key={c.id} label={`x ${c.name}`}>
      <output className="num block text-end text-muted">{formatNumber(state.mole_fractions?.[c.id] ?? 0, i18n.resolvedLanguage, 4)}</output>
    </InputRow>)}
  </>;
}


function WindowCost({ unitId, results }: { unitId: string; results: RunResults | null | undefined }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, ready, run } = useCalculation("costing");
  const [calculated, setCalculated] = useState<typeof results>();
  const shown = calculated === results ? outcome : undefined;
  const money = new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "currency", currency: "USD", currencyDisplay: "code", maximumFractionDigits: 0,
  });
  const estimate = () => {
    setCalculated(results);
    void run({ ...doc, results }, { cepci: doc.economics?.estimate_cepci ?? 397 });
  };
  const rows = shown?.state === "done" ? shown.result.equipment?.filter((r) => r.unit === unitId) : undefined;
  return <section className="mt-3 space-y-2 text-sm">
    <h3 className="font-semibold">{t("analysis.costs.title")}</h3>
    {!results && <p className="text-muted">{t("analysis.hydraulics.need_run")}</p>}
    <Button type="button" size="sm" variant="secondary" disabled={!results || !ready} onClick={estimate}>{t("analysis.calculate")}</Button>
    <div aria-live="polite">
      {shown?.state === "running" && <p>{t("run.running")}</p>}
      {shown?.state === "failed" && <p className="text-error">{t("results.engine_error", { error: shown.error })}</p>}
      {shown?.state === "done" && <IssueList issues={shown.result.issues.filter((i) => !i.target?.id || i.target.id === unitId)} />}
      {rows?.length ? <InputTable label={t("analysis.costs.title")}>{rows.map((r, i) =>
        <InputRow key={i} label={t(`analysis.costs.names.${r.equipment}`)}>
          <div className="text-muted">{t("analysis.costs.purchase")} <output className="num">{money.format(r.purchase_cost.value)}</output></div>
          <div className="text-muted">{t("analysis.costs.installed")} <output className="num">{money.format(r.bare_module_cost.value)}</output></div>
        </InputRow>)}</InputTable> : shown?.state === "done" && <p className="text-muted">{t("dock.empty")}</p>}
    </div>
  </section>;
}
