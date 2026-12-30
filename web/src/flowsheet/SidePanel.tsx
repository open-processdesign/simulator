import { ComponentPicker } from "./ComponentPicker";
import { lazy, Suspense, useState, Fragment, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import i18n from "@/i18n";
import { fixedLayer } from "@/drawing/model";
import type { TFunction } from "i18next";
import { Trash2, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { InputBlock, InputRow, InputTable, tableInput } from "@/components/InputTable";
import { useDraftText } from "@/components/useDraftText";
import { QuantityField } from "@/components/QuantityField";
import type { EngineIssue } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Flowsheet, Stream, Unit } from "@/opd/types";
import { streamAsked, streamTraces } from "@/results/streamSteps";
import { UnitResultList, unitSteps } from "@/results/UnitResults";
import { useRun, type RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { UnitSymbol, symbolKey } from "./icons";
import { Connections } from "./Connections";
import { openFeedImport } from "@/feeds/FeedImport";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { specUnit, type SpecGroup } from "./catalog";
import { groupRequired, specGroups } from "./missingInputs";
import { portSpecName, SPLIT_BASES, SPLIT_UNITS, splitBasisOf, UNPROVEN, type SplitBasis } from "./portSpec";
import { issuesForUnit } from "./useIssues";
import { SymbolPicker } from "./SymbolPicker";
import { UnitHints } from "./UnitHints";
import { CoefficientTable } from "./window/CoefficientTable";
import { calculatedValue } from "./window/calculated";
import { RateLawTerms, type RateLaw } from "./RateLawTerms";
import { AirSideEditor } from "./AirSideEditor";
import { GeometryTypes, geometryType } from "./GeometryTypes";
import { unitModel } from "./models";
import { ModelSettings } from "./models/ModelSettings";
import { SolidsEditor } from "./SolidsEditor";
import { SharesEditor } from "./SharesEditor";
import { rateUnit } from "./rateUnit";
import { massFractions, meanMolarMass, moleFractions, withoutMolarMass } from "@/opd/mass";
import { GoalCard } from "@/goals/DesignGoals";
import { goalFor } from "@/goals/goals";
import { isOpen } from "@/assignment/assignment";

import { useSelection, type Selection } from "@/state/SelectionProvider";
import { tagProblem } from "@/state/tags";

/** Right-hand panel: settings of the selected unit or stream. A double click opens them in a window (T169). */
export function SidePanel({ selection, issues, onDeleted }: {
  selection: Selection;
  issues: EngineIssue[] | null;
  onDeleted: () => void;
}) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const unit = selection?.kind === "unit" ? doc.units.find((u) => u.id === selection.id) : undefined;
  const stream = selection?.kind === "stream" ? doc.streams.find((s) => s.id === selection.id) : undefined;
  const goal = goalFor(doc);
  const { settings } = useSelection();
  // One place to edit at a time: while its window is open, the panel only names the unit.
  const inWindow = !!settings && settings.kind === selection?.kind && settings.id === selection.id;
  const { sideTab } = useWorkspace();
  const { snapshot: { objects: results } } = useRun();
  const hasResults = !!(unit && Object.keys(results?.units[unit.id] ?? {}).length > 0) || !!(stream && results?.streams[stream.id]);
  // A calculated stream has no inputs, so it goes straight to its results.
  const calculated = !!stream && doc.units.find((u) => u.id === stream.from.unit)?.type !== "feed";
  const tabbed = hasResults && !calculated;
  const showResults = hasResults && (calculated || sideTab === "results");

  return (
    <aside data-inspector tabIndex={-1}
      aria-label={unit ? `${t("flowsheet.unit")} ${unit.id}` : stream ? `${t("flowsheet.stream")} ${stream.id}` : t("flowsheet.unit")}
      className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto bg-surface-muted p-4"
    >
      {(unit || stream) && <PanelHeader unit={unit} stream={stream} onDeleted={onDeleted} />}
      {inWindow ? <p className="text-sm text-muted">{t("settings.in_window")}</p> : <>
      {tabbed && (
        <div role="tablist" aria-label={t("panel.tabs")} className="-mt-1 flex border-b border-border-strong">
          {(["inputs", "results"] as const).map((key) => (
            <button key={key} type="button" role="tab" aria-selected={sideTab === key} onClick={() => setWorkspace({ sideTab: key })}
              className={cn("-mb-px border-b-2 px-3 py-1 text-sm", sideTab === key ? "border-accent font-medium" : "border-transparent text-muted hover:text-text")}>
              {t(`panel.${key}`)}
            </button>
          ))}
        </div>
      )}
      {showResults && stream ? <StreamResults id={stream.id} results={results!} doc={doc} />
        : showResults && unit ? <div className="rounded-md border border-border bg-surface p-3"><UnitResultList values={results!.units[unit.id]} steps={unitSteps(doc, results, unit.id)} /></div>
        : null}
      <fieldset disabled={readOnly} hidden={showResults} className={cn("m-0 min-w-0 flex-col gap-4 border-0 p-0", showResults ? "hidden" : "flex")}>
      {unit ? (
        <UnitPanel unit={unit} issues={issues} />
      ) : stream ? (
        <StreamInputs stream={stream} />
      ) : (
        <>
          {goal && <GoalCard goal={goal} doc={doc} />}
          <div className="flex items-center gap-2 text-sm font-semibold">
            <SlidersHorizontal size={16} className="text-accent-strong" />{t("studio.right")}
          </div>
          <p className="text-sm text-muted">{t("flowsheet.panel_empty")}</p>
          <dl className="rounded-lg border border-border bg-surface px-3 text-xs">
            {([["components", doc.components.length], ["thermo", doc.thermo.package], ["flowsheet", doc.units.length]] as const)
              .map(([key, value]) => <div key={key} className="flex justify-between border-b border-border py-3 last:border-none">
                <dt>{key === "flowsheet" ? t("flowsheet.palette") : t(`steps.${key}`)}</dt>
                <dd className="num font-medium">{value}</dd>
              </div>)}
          </dl>
        </>
      )}
      </fieldset>
      </>}
    </aside>
  );
}

/** Drawing, name and id of the selected unit or stream, with the delete button. */
function PanelHeader({ unit, stream, onDeleted }: { unit?: Unit; stream?: Stream; onDeleted: () => void }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const key = unit && symbolKey(unit, run.state === "done" && !stale ? run.results?.units[unit.id] : undefined, doc.layout?.[unit.id]?.symbol);
  const text = unit ? t("flowsheet.delete_unit") : t("flowsheet.delete_stream");
  return (
    <header className="flex items-start gap-3">
      {key && <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-md border border-border bg-surface p-1">
        <UnitSymbol type={key} color={doc.layout?.[unit!.id]?.color} className="size-full" />
      </span>}
      <div className="min-w-0 flex-1">
        <p className="text-xs text-muted">{unit ? t(`units.${unit.type}`) : t("flowsheet.stream")}</p>
        <h2 className="num text-lg font-semibold leading-6">{(unit ?? stream)!.id}</h2>
        {unit?.label && <p className="truncate text-xs text-muted">{unit.label}</p>}
        {stream && (
          <p className="num text-xs text-muted">
            {t("flowsheet.from_to", { from: `${stream.from.unit}.${stream.from.port}`, to: `${stream.to.unit}.${stream.to.port}` })}
          </p>
        )}
      </div>
      <Button variant="ghost" size="sm" aria-label={text} title={text} disabled={readOnly || !!doc.assignment || fixedLayer(doc, unit ? "equipment" : "pipes")}
        onClick={() => { dispatch(unit ? { type: "remove_unit", id: unit.id } : { type: "remove_stream", id: stream!.id }); onDeleted(); }}>
        <Trash2 aria-hidden />
      </Button>
    </header>
  );
}

/** State and composition of a solved stream. */
export function StreamResults({ id, results, doc }: { id: string; results: RunResults; doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const { run } = useRun();
  const state = results.streams[id];
  const quantities = Object.fromEntries((["temperature", "pressure", "molar_flow", "vapor_fraction"] as const)
    .flatMap((name) => (state[name] ? [[name, state[name]!]] : [])));
  return (
    <div className="flex flex-col gap-3 rounded-md border border-border bg-surface p-3">
      <UnitResultList values={quantities} steps={(name, value) => streamAsked(t, doc, results, streamTraces(run), id, name, value)} />
      <dl className="grid grid-cols-[1fr_auto] gap-x-2 border-t border-border pt-2 text-sm">
        {doc.components.map((c) => (
          <div key={c.id} className="contents">
            <dt className="text-muted">x {c.name}</dt>
            <dd className="num text-right">{state.mole_fractions?.[c.id] === undefined ? "–" : formatNumber(state.mole_fractions[c.id], i18n.resolvedLanguage, 4)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function UnitPanel({ unit, issues }: { unit: Unit; issues: EngineIssue[] | null }) {
  const { doc } = useFlowsheet();
  return (
    <>
      <SymbolPicker key={`${unit.id}-symbol`} unit={unit} />
      <UnitInputs unit={unit} />
      {(hasSolveSettings(unit.type) || hasSizing(unit.type)) && <fieldset disabled={!!doc.assignment} className="contents"><UnitSpecific unit={unit} /></fieldset>}
      <UnitIssues unit={unit} issues={issues} />
    </>
  );
}

/** Types whose own table in the window needs nothing after it. */
const COMPLETE = new Set(["shortcut_column", "distillation_column"]);

/** Inputs shared by the inspector and the equipment window, which brings the tag, the hints and the connections itself (`row`), and for some types a table of its own in place of the plain list (`own`). */
export function UnitInputs({ unit, row = false, own }: { unit: Unit; row?: boolean; own?: ReactNode }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const assigned = !!doc.assignment;
  const block = (content: ReactNode) => row ? <InputBlock>{content}</InputBlock> : content;
  const label = t("flowsheet.label");
  const [name, setName] = useDraftText(unit.label ?? "");
  const field = <input aria-label={row ? label : undefined} disabled={readOnly} value={name} onChange={(e) => setName(e.target.value)}
    onBlur={() => { if (name !== (unit.label ?? "")) dispatch({ type: "set_label", id: unit.id, label: name }); }}
    className={row ? tableInput : "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text"} />;

  const inputs = <>
      {!row && <TagField unit={unit} />}
      {row ? <InputRow label={label}>{field}</InputRow> : <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}{field}</label>}
      {unit.thermo && block(<p className="text-sm text-muted">{t("thermo.scope.unit", { method: t(`thermo.packages.${unit.thermo.package}.name`) })}</p>)}
      {!row && <UnitHints type={unit.type} />}
      {assigned && block(<p className="text-xs text-muted">{t("assignment.panel_note")}</p>)}
      {own ?? (unit.type === "heater" ? [...specGroups(unit)].reverse() : specGroups(unit)).map((g) => <SpecGroupEditor key={g.key} unit={unit} group={g} row={row} />)}
      {!row && unit.type === "distillation_column" && ["in2", "in3"]
        .filter((port) => doc.streams.some((stream) => stream.to.unit === unit.id && stream.to.port === port))
        .map((port) => {
          const name = `feed_stage_${port}`;
          return <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name="feed_stage" field={name} row={row}
            value={unit.specs?.[name]?.value} disabled={readOnly || !isOpen(doc, "unit", unit.id, name)}
            onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
              quantity: value === null ? null : { value, unit: "1" } })} />;
        })}
      {!row && unit.type === "distillation_column" && ["liquid_side_draw", "vapor_side_draw"]
        .filter((port) => doc.streams.some((stream) => stream.from.unit === unit.id && stream.from.port === port))
        .map((port) => (
          <Fragment key={port}>
            {(["stage", "rate"] as const).map((field) => {
              const name = `${port}_${field}`;
              return <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)}
                name={field === "stage" ? "feed_stage" : "molar_flow"} field={name} row={row}
                value={unit.specs?.[name]?.value} disabled={readOnly || !isOpen(doc, "unit", unit.id, name)}
                onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
                  quantity: value === null ? null : { value, unit: field === "stage" ? "1" : "mol/s" } })} />;
            })}
          </Fragment>
        ))}
      {row && ["absorber", "stripper"].includes(unit.type) && block(<p className="text-xs text-muted">{t("equipment_window.contact_stages")}</p>)}
      {unit.type === "pump" && <PumpSwitches unit={unit} row={row} />}
      {unit.type === "splitter" && <SplitterEditor unit={unit} row={row} />}
      {unit.type === "feed" && block(<fieldset disabled={readOnly} className="min-w-0"><FeedEditor unit={unit} /></fieldset>)}
      {row && !COMPLETE.has(unit.type) && hasSolveSettings(unit.type) && <UnitSpecific unit={unit} section="solve" row />}
      {!row && <Connections unit={unit} />}
    </>;
  return row ? <InputTable label={t("panel.inputs")}>{inputs}</InputTable> : inputs;
}

const DRIVERS = ["pump", "compressor", "polytropic_compressor", "multistage_compressor"];
const SIZING = new Set(["distillation_column", "heat_exchanger", "flash", "valve", ...DRIVERS]);
const SOLVE_SETTINGS = new Set(["conversion_reactor", "equilibrium_reactor", "cstr", "pfr", "shortcut_column", "distillation_column",
  "component_splitter", "yield_reactor", "heat_exchanger", "air_cooler"]);
export const hasSizing = (type: string) => SIZING.has(type);
const hasSolveSettings = (type: string) => SOLVE_SETTINGS.has(type) || !!unitModel(type)?.settings.length;

/** Settings only this kind of equipment has. */
export function UnitSpecific({ unit, section, row = false }: { unit: Unit; section?: "solve" | "sizing"; row?: boolean }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const locked = readOnly || !!doc.assignment;
  const group = (content: ReactNode) => <fieldset disabled={locked} className="m-0 flex min-w-0 flex-col gap-4 border-0 p-0">{content}</fieldset>;
  // `holds` names what the engine asks for, so that the line at the bottom of the window finds the editor.
  const block = (content: ReactNode, holds = "reactions") => row ? <InputBlock><div data-holds={holds}>{group(content)}</div></InputBlock> : content;
  const select = (key: string, labels: string, values: string[]) => {
    const label = t(`flowsheet.${labels}.label`);
    const current = String(unit.options?.[key] ?? "");
    const control = <select aria-label={row ? label : undefined} disabled={locked}
      value={values.includes(current) ? current : values[0]}
      onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { [key]: e.target.value } })}
      className={row ? tableInput : "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text"}>
      {values.map((value) => <option key={value} value={value}>{t(`flowsheet.${labels}.${value}`)}</option>)}
    </select>;
    return row ? <InputRow label={label}>{control}</InputRow>
      : <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}{control}</label>;
  };

  return <>
    {section !== "sizing" && <>
      {unit.type === "conversion_reactor" && block(<ReactionsEditor unit={unit} />)}
      {(unit.type === "component_splitter" || unit.type === "yield_reactor") && block(<SharesEditor key={unit.id} unit={unit} />, "recoveries yields")}
      {unit.type === "shortcut_column" && block(<KeysEditor unit={unit} />, "light_key heavy_key")}
      {unit.type === "distillation_column" && <>
        {select("condenser_type", "condenser_type", ["total", "partial"])}
        {select("reboiler_type", "reboiler_type", ["kettle", "thermosiphon"])}
        {unit.options?.reboiler_type === "thermosiphon" && (
          <QuantityField label={t("flowsheet.specs.reboiler_vapor_fraction")} name="vapor_fraction" field="reboiler_vapor_fraction"
            value={unit.specs?.reboiler_vapor_fraction?.value} row={row} disabled={locked}
            onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name: "reboiler_vapor_fraction",
              quantity: value === null ? null : { value, unit: "1" } })} />
        )}
        {block(<ColumnTargetEditor unit={unit} />, "column_target_component column_target_product")}
      </>}
      {(unit.type === "cstr" || unit.type === "pfr") && block(<KineticsEditor unit={unit} />)}
      {unit.type === "equilibrium_reactor" && block(<EquilibriumEditor unit={unit} />)}
      {unit.type === "heat_exchanger" && select("flow", "flow_direction", ["counter_current", "co_current"])}
      {unitModel(unit.type) && <ModelSettings unit={unit} row={row} />}
      {unitModel(unit.type)?.kinetics && block(<KineticsEditor unit={unit} />)}
      {unit.type === "air_cooler" && block(<AirSideEditor unit={unit} />, "")}
    </>}
    {section !== "solve" && group(<>
      {unit.type === "distillation_column" && <ColumnSizingEditor unit={unit} />}
      {unit.type === "heat_exchanger" && !geometryType(unit) && <GeometryEditor unit={unit} />}
      {unit.type === "heat_exchanger" && <GeometryTypes unit={unit} />}
      {unit.type === "heat_exchanger" && <ZonesEditor unit={unit} />}
      {unit.type === "flash" && <VesselSizingEditor unit={unit} />}
      {unit.type === "valve" && <ValveSizingEditor unit={unit} />}
      {DRIVERS.includes(unit.type) && <DriverSizingEditor unit={unit} />}
    </>)}
  </>;
}

/** What the engine still misses, or reports, about a unit. */
export function UnitIssues({ unit, issues }: { unit: Unit; issues: EngineIssue[] | null }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const own = issues ? issuesForUnit(unit.id, doc, issues) : null;
  if (!own) return null;
  return (
    <section data-issues className="flex flex-col gap-1">
      <h3 className="text-sm font-semibold">{t("flowsheet.issues")}</h3>
      {own.length === 0 ? (
        <p className="text-sm text-ok">{t("flowsheet.no_issues")}</p>
      ) : (
        <ul className="flex flex-col gap-1 text-sm">
          {own.map((i, k) => (
            <li key={k} className={i.severity === "error" ? "text-error" : "text-warn-text"}>
              {issueText(t, i)}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Translate an engine issue; list parameters are joined, spec names translated. */
export function issueText(t: TFunction, issue: EngineIssue): string {
  const params: Record<string, unknown> = { target: issue.target?.id ?? "", ...issue.params };
  for (const [k, v] of Object.entries(params)) if (Array.isArray(v)) params[k] = v.join(", ");
  if (typeof params.spec === "string") {
    params.spec = params.spec
      .split(" / ")
      .map((s) => t([`flowsheet.specs.${s}`, `quantities.${s}`], { defaultValue: s.replace(/_/g, " ") }))
      .join(" / ");
  }
  // A tool that names itself does so with its title, not with its key.
  if (String(params.target).includes("_")) params.target = t(`analysis.${params.target}.title`, { defaultValue: params.target });
  // A tool has no unit to name in "{{target}}: the pressure…".
  return t(issue.message_key, params as Record<string, string>).replace(/^: (.)/, (_, first: string) => first.toLocaleUpperCase(i18n.resolvedLanguage));
}

function ColumnTargetEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const metric = unit.options?.column_target_metric ?? "fixed";
  const config = (key: string, value: string) => {
    dispatch({ type: "set_options", id: unit.id, options: { [key]: value } });
  };
  const selectClass = "rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text";
  const bounds = metric === "purity" ? ["target_reflux_min", "target_reflux_max"]
    : ["target_distillate_min", "target_distillate_max"];
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.column_target.label")}</legend>
      <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.column_target.metric")}
        <select value={String(metric)} className={selectClass}
          onChange={(e) => config("column_target_metric", e.target.value)}>
          {(["fixed", "purity", "recovery"] as const).map((mode) => (
            <option key={mode} value={mode}>{t(`flowsheet.column_target.${mode}`)}</option>
          ))}
        </select>
      </label>
      {(metric === "purity" || metric === "recovery") && (
        <>
          <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.column_target.component")}
            <select value={String(unit.options?.column_target_component ?? "")} className={selectClass}
              onChange={(e) => config("column_target_component", e.target.value)}>
              <option value="">{t("flowsheet.column_target.choose")}</option>
              {doc.components.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.column_target.product")}
            <select value={String(unit.options?.column_target_product ?? "distillate")} className={selectClass}
              onChange={(e) => config("column_target_product", e.target.value)}>
              <option value="distillate">{t("flowsheet.ports.distillate")}</option>
              <option value="bottoms">{t("flowsheet.ports.bottoms")}</option>
            </select>
          </label>
          <ComponentPicker />
          {["column_target_fraction", ...bounds].map((name) => (
            <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name}
              value={unit.specs?.[name]?.value}
              onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
                quantity: value === null ? null : { value, unit: specUnit(name) || "1" } })} />
          ))}
        </>
      )}
    </fieldset>
  );
}

function SpecGroupEditor({ unit, group, row }: { unit: Unit; group: SpecGroup; row: boolean }) {
  const { t } = useTranslation();
  const { run, stale } = useRun();
  const results = run.state === "done" && !stale ? run.results : null;
  const { doc, dispatch, readOnly } = useFlowsheet();
  const name = t(`flowsheet.groups.${group.key}`);
  const open = (spec: string) => isOpen(doc, "unit", unit.id, spec);
  const alternatives = group.options.length > 1;
  const missing = groupRequired(unit, group) && group.options.every((spec) => unit.specs?.[spec] === undefined);
  // In the window the line at the bottom says what is missing.
  const heading = alternatives && <p><span className="font-semibold">{name}</span> <span className="text-xs text-muted">{t(groupRequired(unit, group) ? "equipment_window.one_of" : "equipment_window.at_most_one")}</span></p>;
  const hint = (alternatives || missing) && <p className="text-xs text-muted">
    {alternatives && t("equipment_window.one_spec")}{alternatives && missing && " "}
    {missing && <span role="status" className="text-warn-text">{t("feed_window.missing", { fields: name })}</span>}
  </p>;
  const pair = group.key === "hx_spec" ? ["u_overall", "area"] : [];
  const fields = [...group.options, ...pair].map((spec) => {
    const exclusive = [...group.options.filter((other) => other !== spec), ...(pair.includes(spec) ? [] : pair)];
    return <QuantityField key={spec} row={row} label={t(`flowsheet.specs.${spec}`)} name={spec}
      value={unit.specs?.[spec]?.value} calculated={row ? calculatedValue(unit, spec, doc, results) : undefined}
      disabled={readOnly || !open(spec) || (unit.specs?.[spec] === undefined && exclusive.some((other) => unit.specs?.[other] && !open(other)))}
      onCommit={(v) => dispatch({
        type: "set_spec", id: unit.id, name: spec,
        quantity: v === null ? null : { value: v, unit: specUnit(spec) },
        exclusive: v === null ? undefined : exclusive.filter(open),
      })} />;
  });
  const paired = pair.length > 0 && <p className="text-xs text-muted">
    {t("flowsheet.specs.u_overall")} × {t("flowsheet.specs.area")}
  </p>;
  // No heat added or removed is a duty of zero for the engine.
  const adiabatic = group.key === "reactor_thermal" && group.options.includes("duty") && <InputRow label={t("equipment_window.adiabatic")}>
    <input type="checkbox" aria-label={t("equipment_window.adiabatic")} checked={unit.specs?.duty?.value === 0} disabled={readOnly || !group.options.every(open)} className="accent-[var(--opd-accent)]"
      onChange={(e) => dispatch({ type: "set_spec", id: unit.id, name: "duty", quantity: e.target.checked ? { value: 0, unit: "W" } : null, exclusive: e.target.checked ? ["temperature"] : undefined })} />
  </InputRow>;
  const unproven = (unit.type === "heater" || unit.type === "pump") && group.options.some((o) => UNPROVEN.has(o) && unit.specs?.[o]) && <Unproven />;
  if (row) return <>{heading && <InputBlock>{heading}</InputBlock>}{adiabatic}{fields.slice(0, group.options.length)}
    {unproven && <InputBlock>{unproven}</InputBlock>}
    {paired && <InputBlock>{paired}</InputBlock>}{fields.slice(group.options.length)}</>;
  return <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
    <legend className="px-1 text-sm font-semibold">{name}</legend>
    {hint}{fields.slice(0, group.options.length)}{unproven}{paired}{fields.slice(group.options.length)}
  </fieldset>;
}

/** For an input that the engine solves and nobody has compared with a published example. */
function Unproven() {
  const { t } = useTranslation();
  return <p role="note" className="text-xs text-warn-text">{t("equipment_window.unproven")}</p>;
}

/** Whether a pump runs, and whether its suction is rated. */
function PumpSwitches({ unit, row }: { unit: Unit; row: boolean }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  return <>{(["switched_off", "npsh"] as const).map((key) => {
    const label = t(`equipment_window.${key}`);
    const box = <input type="checkbox" aria-label={label} checked={unit.options?.[key] === true} disabled={readOnly || !!doc.assignment} className="accent-[var(--opd-accent)]"
      onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { [key]: e.target.checked || undefined } })} />;
    return row ? <InputRow key={key} label={label}>{box}</InputRow>
      : <label key={key} className="flex items-center justify-between gap-2 text-sm text-muted">{label}{box}</label>;
  })}</>;
}

/** A value for every outlet; the one left empty takes the rest, so exactly one stays without a value. */
function SplitterEditor({ unit, row }: { unit: Unit; row: boolean }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const solved = run.state === "done" && !stale ? run.results : null;
  // The choice counts by itself only until a value says which basis is used.
  const [chosen, setChosen] = useState<SplitBasis>("split_");
  const given = Object.keys(unit.specs ?? {}).some((k) => SPLIT_BASES.some((b) => k.startsWith(b)));
  const basis = given ? splitBasisOf(unit) : chosen;
  const outlets = doc.streams.filter((s) => s.from.unit === unit.id).sort((a, b) => a.from.port.localeCompare(b.from.port));
  if (outlets.length < 2) {
    const hint = <p className="text-sm text-muted">{t("flowsheet.split_connect")}</p>;
    return row ? <InputBlock>{hint}</InputBlock> : hint;
  }
  const names = outlets.map((s) => `${basis}${s.from.port}`);
  const share = (name: string) => unit.specs?.[name]?.value;
  const empty = names.filter((name) => share(name) === undefined);
  const rest = 1 - names.reduce((sum, name) => sum + (share(name) ?? 0), 0);
  /** Flow of an outlet in the last run, in the unit of a basis. */
  const found = (s: Stream, of: SplitBasis) => {
    const state = solved?.streams[s.id];
    if (of !== "split_") return state?.[of === "molar_flow_" ? "molar_flow" : "mass_flow"]?.value;
    const total = outlets.reduce((sum, o) => sum + (solved?.streams[o.id]?.molar_flow?.value ?? NaN), 0);
    return state?.molar_flow && total > 0 ? state.molar_flow.value / total : undefined;
  };
  const change = (next: SplitBasis) => {
    // Values of the last run keep the split as it was; without a run the new fields start empty.
    outlets.filter((_, k) => share(names[k]) !== undefined).forEach((s) => {
      const value = found(s, next);
      if (value !== undefined) dispatch({ type: "set_spec", id: unit.id, name: `${next}${s.from.port}`, quantity: { value, unit: SPLIT_UNITS[next] }, exclusive: names });
    });
    names.filter((name) => share(name) !== undefined).forEach((name) => dispatch({ type: "set_spec", id: unit.id, name, quantity: null }));
    setChosen(next);
  };
  const fields = outlets.map((s, k) => {
    const name = names[k];
    // A value for the last open outlet opens another one: the last of the others.
    const opens = empty.length === 1 && empty[0] === name ? names.filter((n) => n !== name).slice(-1) : [];
    return <QuantityField key={name} label={`${portSpecName(t, name)} · ${s.id}`} name={basis === "split_" ? "fraction" : name} row={row} field={name} value={share(name)}
      calculated={basis !== "split_" ? found(s, basis) : empty.length === 1 && rest >= 0 ? rest : undefined}
      disabled={readOnly || !isOpen(doc, "unit", unit.id, name) || opens.some((n) => !isOpen(doc, "unit", unit.id, n))}
      onCommit={(v) => dispatch({ type: "set_spec", id: unit.id, name, quantity: v === null ? null : { value: v, unit: SPLIT_UNITS[basis] }, exclusive: v === null ? undefined : opens })} />;
  });
  const by = <label className="flex items-center justify-between gap-2 text-sm"><span className="font-semibold">{t("equipment_window.split_by")}</span>
    <select value={basis} disabled={readOnly || names.some((n) => !isOpen(doc, "unit", unit.id, n))} onChange={(e) => change(e.target.value as SplitBasis)} className="h-7 rounded-sm border border-border-strong bg-surface px-1 text-sm text-text">
      <option value="split_">{t("equipment_window.by_fraction")}</option>
      <option value="molar_flow_">{t("flowsheet.specs.molar_flow")}</option>
      <option value="mass_flow_">{t("properties.mass_flow")}</option>
    </select></label>;
  const note = basis !== "split_" && <Unproven />;
  const hint = <p className="text-xs text-muted">{t("equipment_window.split_hint")}</p>;
  return row ? <><InputBlock>{by}{hint}{note}</InputBlock>{fields}</>
    : <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">{by}{fields}{hint}{note}</fieldset>;
}

function FeedEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const stream = doc.streams.find((s) => s.from.unit === unit.id);
  if (!stream) return <p className="text-sm text-muted">{t("flowsheet.feed_connect_first")}</p>;
  return <FeedStreamEditor stream={stream} doc={doc} />;
}

function FeedStreamEditor({ stream, doc }: { stream: Stream; doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const { dispatch } = useFlowsheet();
  const st = stream.state ?? {};
  const [thermal, setThermal] = useState<"temperature" | "vapor_fraction">(st.vapor_fraction ? "vapor_fraction" : "temperature");
  const fractions = st.mole_fractions ?? {};
  const sum = Object.values(fractions).reduce((a, b) => a + b, 0);
  const open = (name: string) => isOpen(doc, "stream", stream.id, name);
  const { feedBasis } = useWorkspace();
  const unknown = withoutMolarMass(doc.components);
  const mass = feedBasis === "mass" && unknown.length === 0;
  const shown = mass ? massFractions(fractions, doc.components) : fractions;
  const mean = meanMolarMass(fractions, doc.components);
  /** Mass basis: a new composition keeps the mass flow, so the molar flow follows. */
  const setComposition = (next: Record<string, number>) => {
    if (!Object.keys(next).length) return dispatch({ type: "set_composition", id: stream.id, fractions: null });
    const x = mass ? moleFractions(next, doc.components) : next;
    const after = meanMolarMass(x, doc.components);
    const flow = mass && mean && after && st.molar_flow && open("molar_flow") ? { molar_flow: { value: (st.molar_flow.value * mean) / after, unit: "mol/s" } } : {};
    dispatch({ type: "set_composition", id: stream.id, fractions: x, ...flow });
  };

  const setField = (field: "temperature" | "pressure" | "molar_flow" | "vapor_fraction", v: number | null, exclusive?: ("temperature" | "vapor_fraction")[]) =>
    dispatch({ type: "set_stream_state", id: stream.id, field, quantity: v === null ? null : { value: v, unit: specUnit(field) }, exclusive });

  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.feed_conditions")} <span className="num font-normal text-muted">({stream.id})</span></legend>
      <div role="radiogroup" aria-label={t("flowsheet.thermal_state")} className="flex gap-3">
        {(["temperature", "vapor_fraction"] as const).map((o) => (
          <label key={o} className="flex items-center gap-1 text-sm">
            <input type="radio" checked={thermal === o} className="accent-[var(--opd-accent)]" disabled={!!doc.assignment}
              onChange={() => { setThermal(o); const other = o === "temperature" ? "vapor_fraction" : "temperature"; if (st[other]) setField(other, null); }} />
            {t(`flowsheet.specs.${o}`)}
          </label>
        ))}
      </div>
      <QuantityField label={t(`flowsheet.specs.${thermal}`)} name={thermal} value={st[thermal]?.value} disabled={!open(thermal)}
        onCommit={(v) => setField(thermal, v, [thermal === "temperature" ? "vapor_fraction" : "temperature"])} />
      <QuantityField label={t("flowsheet.specs.pressure")} name="pressure" value={st.pressure?.value} disabled={!open("pressure")} onCommit={(v) => setField("pressure", v)} />
      {mass ? (
        <QuantityField label={t("properties.mass_flow")} name="mass_flow" field="molar_flow" value={st.molar_flow && mean ? st.molar_flow.value * mean : undefined}
          disabled={!open("molar_flow") || !mean} onCommit={(v) => setField("molar_flow", v === null ? null : v / mean!)} />
      ) : (
        <QuantityField label={t("flowsheet.specs.molar_flow")} name="molar_flow" value={st.molar_flow?.value} disabled={!open("molar_flow")} onCommit={(v) => setField("molar_flow", v)} />
      )}

      <h4 className="mt-2 text-sm font-semibold">{t(mass ? "flowsheet.composition_mass" : "flowsheet.composition")}</h4>
      {doc.components.length > 0 && (
        <select aria-label={t("flowsheet.basis.label")} value={mass ? "mass" : "mole"} className={tableInput}
          onChange={(e) => setWorkspace({ feedBasis: e.target.value === "mass" ? "mass" : "mole" })}>
          <option value="mole">{t("flowsheet.basis.mole")}</option>
          <option value="mass" disabled={unknown.length > 0}>{t("flowsheet.basis.mass")}</option>
        </select>
      )}
      {mass && !mean && <p className="text-xs text-muted">{t("flowsheet.basis.composition_first")}</p>}
      {unknown.length > 0 && <p className="text-xs text-muted">{t("flowsheet.basis.no_molar_mass", { names: unknown.map((c) => c.name).join(", ") })}</p>}
      {doc.components.length === 0 ? (
        <ComponentPicker />
      ) : (
        <>
          {doc.components.map((c) => (
            <QuantityField key={c.id} label={c.name} name="fraction" field="mole_fractions" value={shown[c.id]} disabled={!open("mole_fractions")}
              onCommit={(v) => {
                const next = { ...shown };
                if (v === null) delete next[c.id];
                else next[c.id] = v;
                setComposition(next);
              }} />
          ))}
          <div className="flex items-center justify-between">
            <span className={Math.abs(sum - 1) > 1e-6 ? "num text-sm text-warn-text" : "num text-sm text-muted"}>
              {t("flowsheet.sum", { sum: formatNumber(sum, i18n.resolvedLanguage, 4) })}
            </span>
            <Button variant="secondary" size="sm" disabled={!open("mole_fractions") || sum <= 0 || Math.abs(sum - 1) < 1e-12}
              onClick={() => dispatch({ type: "set_composition", id: stream.id,
                fractions: Object.fromEntries(Object.entries(fractions).map(([k, x]) => [k, x / sum])) })}>
              {t("flowsheet.normalize")}
            </Button>
          </div>
        </>
      )}
      {!doc.assignment && <button type="button" className="self-start text-sm text-accent-strong underline" onClick={openFeedImport}>{t("feeds.open")}</button>}
      <SolidsEditor key={stream.id} stream={stream} disabled={!open("solids")} />
    </fieldset>
  );
}

export function StreamInputs({ stream }: { stream: Stream }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const source = doc.units.find((u) => u.id === stream.from.unit);
  return (
    <>
      {source?.type === "feed" ? <FeedStreamEditor stream={stream} doc={doc} /> : <p className="text-sm text-muted">{t("flowsheet.calculated")}</p>}
    </>
  );
}

/** The numbers with one of them changed; an empty field or a zero takes its component out. */
const withNumber = (numbers: Record<string, number>, id: string, value: number | null) => {
  const { [id]: _old, ...rest } = numbers;
  return value ? { ...rest, [id]: value } : rest;
};

type Reaction = { stoichiometry: Record<string, number>; key: string; conversion: number };

function ReactionsEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const reactions = (unit.options?.reactions as Reaction[] | undefined) ?? [];
  const save = (next: Reaction[]) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
  const update = (k: number, patch: Partial<Reaction>) => save(reactions.map((r, i) => (i === k ? { ...r, ...patch } : r)));

  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-3 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.specs.reactions")}</legend>
      {reactions.map((r, k) => (
        <div key={k} className="flex flex-col gap-1.5 border-b border-border pb-3 last:border-0 last:pb-0">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">{t("flowsheet.reaction_n", { n: k + 1 })}</span>
            <Button variant="ghost" size="sm" aria-label={t("flowsheet.remove_reaction", { n: k + 1 })}
              onClick={() => save(reactions.filter((_, i) => i !== k))}>
              <Trash2 aria-hidden />
            </Button>
          </div>
          <p className="text-xs text-muted">{t("flowsheet.stoich_hint")}</p>
          <CoefficientTable components={doc.components} coefficients={r.stoichiometry}
            onCoefficient={(id, v) => update(k, { stoichiometry: withNumber(r.stoichiometry, id, v) })} />
          <label className="flex items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.key_component")}
            <select value={r.key} onChange={(e) => update(k, { key: e.target.value })}
              className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
              <option value="">–</option>
              {doc.components.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <QuantityField label={t("flowsheet.conversion")} name="fraction" value={r.conversion}
            onCommit={(v) => update(k, { conversion: v ?? 0 })} />
        </div>
      ))}
      <Button variant="secondary" size="sm" onClick={() => save([...reactions, { stoichiometry: {}, key: "", conversion: 0.5 }])}>
        {t("flowsheet.add_reaction")}
      </Button>
      <ComponentPicker />
    </fieldset>
  );
}

function KeysEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.keys")}</legend>
      {(["light_key", "heavy_key"] as const).map((key) => (
        <label key={key} className="flex items-center justify-between gap-2 text-sm text-muted">
          {t(`flowsheet.specs.${key}`)}
          <select value={(unit.options?.[key] as string | undefined) ?? ""}
            onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { [key]: e.target.value || undefined } })}
            className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
            <option value="">–</option>
            {doc.components.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
      ))}
      <p className="text-xs text-muted">{t("flowsheet.column_note")}</p>
      <ComponentPicker />
    </fieldset>
  );
}

const PublishedLaws = lazy(() => import("./PublishedLaws"));

function KineticsEditor({ unit }: { unit: Unit }) {
  const { t, i18n } = useTranslation();
  const [library, setLibrary] = useState(false); // asked for only when it is opened
  const { doc, dispatch } = useFlowsheet();
  const reactions = (unit.options?.reactions as RateLaw[] | undefined) ?? [];
  const phase = (unit.options?.phase as string | undefined) ?? "gas";
  const save = (next: RateLaw[]) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
  const update = (k: number, patch: Partial<RateLaw>) => save(reactions.map((r, i) => (i === k ? { ...r, ...patch } : r)));
  const setMap = (k: number, key: "stoichiometry" | "orders", cid: string, v: number | null) => {
    update(k, { [key]: withNumber(reactions[k][key], cid, v) } as Partial<RateLaw>);
  };

  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-3 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.kinetics")}</legend>
      <label className="flex items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.phase")}
        <select value={phase} onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { phase: e.target.value } })}
          className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
          <option value="gas">{t("flowsheet.phase_gas")}</option>
          <option value="liquid">{t("flowsheet.phase_liquid")}</option>
        </select>
      </label>
      {unit.type === "cstr" && unit.specs?.duty && <>
        <label className="flex items-center justify-between gap-2 text-sm text-muted">
          {t("flowsheet.steady_state")}
          <select value={(unit.options?.steady_state as string | undefined) ?? "cold"}
            onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { steady_state: e.target.value === "hot" ? "hot" : undefined } })}
            className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
            <option value="cold">{t("flowsheet.steady_cold")}</option>
            <option value="hot">{t("flowsheet.steady_hot")}</option>
          </select>
        </label>
        <p className="text-xs text-muted">{t("flowsheet.steady_hint")}</p>
      </>}
      {reactions.some((r) => r.per === "catalyst_mass") && (
        <QuantityField label={t("flowsheet.specs.catalyst_mass")} name="catalyst_mass" value={unit.specs?.catalyst_mass?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name: "catalyst_mass", quantity: value === null ? null : { value, unit: "kg" } })} />
      )}
      <p className="text-xs text-muted">{t("flowsheet.rate_hint")}</p>
      {reactions.map((r, k) => (
        <div key={k} className="flex flex-col gap-1.5 border-t border-border pt-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">{t("flowsheet.reaction_n", { n: k + 1 })}</span>
            <Button variant="ghost" size="sm" aria-label={t("flowsheet.remove_reaction", { n: k + 1 })}
              onClick={() => save(reactions.filter((_, i) => i !== k))}>
              <Trash2 aria-hidden />
            </Button>
          </div>
          <CoefficientTable components={doc.components} coefficients={r.stoichiometry} orders={r.orders}
            onCoefficient={(id, v) => setMap(k, "stoichiometry", id, v)} onOrder={(id, v) => setMap(k, "orders", id, v)} />
          <QuantityField label={t("flowsheet.k0")} name="rate_constant" suffix={rateUnit(r, r.orders, i18n.resolvedLanguage)} value={r.k0} onCommit={(v) => update(k, { k0: v ?? 0 })} />
          <QuantityField label={t("flowsheet.Ea")} name="activation_energy" value={r.Ea} onCommit={(v) => update(k, { Ea: v ?? 0 })} />
          <RateLawTerms law={r} gas={phase === "gas"} components={doc.components} onChange={(patch) => update(k, patch)} />
        </div>
      ))}
      <Button variant="secondary" size="sm" onClick={() => save([...reactions, { stoichiometry: {}, k0: 1, Ea: 0, orders: {} }])}>
        {t("flowsheet.add_reaction")}
      </Button>
      <details className="rounded-sm border border-border bg-surface-muted px-2 py-1.5" onToggle={(e) => e.currentTarget.open && setLibrary(true)}>
        <summary className="cursor-pointer text-sm font-medium">{t("flowsheet.published.title")}</summary>
        <div className="mt-2">
          {library && <Suspense fallback={null}>
            {/* A reaction that is still empty makes room for the published one. */}
            <PublishedLaws components={doc.components} onAdd={(law, of) => dispatch({ type: "set_options", id: unit.id,
              options: { phase: of, reactions: [...reactions.filter((r) => Object.keys(r.stoichiometry).length > 0), law] } })} />
          </Suspense>}
        </div>
      </details>
      <ComponentPicker />
    </fieldset>
  );
}

type EqReaction = { stoichiometry: Record<string, number>; ln_k?: { a?: number; b?: number; c?: number } };

function EquilibriumEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const reactions = (unit.options?.reactions as EqReaction[] | undefined) ?? [];
  const phase = (unit.options?.phase as string | undefined) ?? "gas";
  const save = (next: EqReaction[]) => dispatch({ type: "set_options", id: unit.id, options: { reactions: next } });
  const update = (k: number, r: EqReaction) => save(reactions.map((x, i) => (i === k ? r : x)));
  if (doc.components.length === 0) return <ComponentPicker />;
  return (
    <fieldset className="flex flex-col gap-3 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.specs.reactions")}</legend>
      <label className="flex items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.phase")}
        <select value={phase} onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { phase: e.target.value } })}
          className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
          <option value="gas">{t("flowsheet.phase_gas")}</option>
          <option value="liquid">{t("flowsheet.phase_liquid")}</option>
        </select>
      </label>
      <p className="text-xs text-muted">{t(phase === "liquid" ? "flowsheet.equilibrium_hint_liquid" : "flowsheet.equilibrium_hint")}</p>
      {reactions.map((r, k) => (
        <div key={k} className="flex flex-col gap-1.5 border-t border-border pt-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">{t("flowsheet.reaction_n", { n: k + 1 })}</span>
            <Button variant="ghost" size="sm" aria-label={t("flowsheet.remove_reaction", { n: k + 1 })}
              onClick={() => save(reactions.filter((_, i) => i !== k))}>
              <Trash2 aria-hidden />
            </Button>
          </div>
          <CoefficientTable components={doc.components} coefficients={r.stoichiometry}
            onCoefficient={(id, v) => update(k, { ...r, stoichiometry: withNumber(r.stoichiometry, id, v) })} />
          <label className="flex items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.k_source")}
            <select value={r.ln_k ? "correlation" : "formation"}
              onChange={(e) => {
                const next: EqReaction = { stoichiometry: r.stoichiometry };
                if (e.target.value === "correlation") next.ln_k = { a: 0 };
                update(k, next);
              }}
              className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text">
              <option value="formation">{t("flowsheet.k_formation")}</option>
              <option value="correlation">{t("flowsheet.k_correlation")}</option>
            </select>
          </label>
          {r.ln_k && (
            <>
              <p className="text-xs text-muted">{t("flowsheet.k_correlation_hint")}</p>
              {(["a", "b", "c"] as const).map((name) => (
                <QuantityField key={name} label={t(`flowsheet.k_coef_${name}`)} name="number" value={r.ln_k?.[name]}
                  onCommit={(v) => {
                    const lnk = { ...r.ln_k };
                    if (v === null || v === 0) delete lnk[name];
                    else lnk[name] = v;
                    update(k, { ...r, ln_k: Object.keys(lnk).length ? lnk : { a: 0 } });
                  }} />
              ))}
            </>
          )}
        </div>
      ))}
      <Button variant="secondary" size="sm" onClick={() => save([...reactions, { stoichiometry: {} }])}>
        {t("flowsheet.add_reaction")}
      </Button>
      <ComponentPicker />
    </fieldset>
  );
}

/** Number of equal-duty zones of a heat exchanger (engine default 10; phase changes add zones). */
function ColumnSizingEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const internals = unit.options?.column_internals ?? "none";
  const fields = internals === "trays" ? ["column_vapor_velocity", "column_tray_spacing", "column_tray_efficiency"]
    : internals === "packing" ? ["column_vapor_velocity", "column_hetp"] : [];
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.column_sizing.label")}</legend>
      <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.column_sizing.internals")}
        <select value={String(internals)} className="rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text"
          onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { column_internals: e.target.value } })}>
          {(["none", "trays", "packing"] as const).map((mode) => (
            <option key={mode} value={mode}>{t(`flowsheet.column_sizing.${mode}`)}</option>
          ))}
        </select>
      </label>
      {fields.map((name) => (
        <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name}
          value={unit.specs?.[name]?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
            quantity: value === null ? null : { value, unit: specUnit(name) } })} />
      ))}
    </fieldset>
  );
}

function VesselSizingEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const enabled = unit.options?.vessel_sizing === true;
  const fields = ["vessel_k_factor", "vessel_retention_time", "vessel_height_ratio", "vessel_liquid_level"];
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.vessel_sizing.label")}</legend>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={enabled} className="accent-[var(--opd-accent)]"
          onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { vessel_sizing: e.target.checked } })} />
        {t("flowsheet.vessel_sizing.enable")}
      </label>
      {enabled && fields.map((name) => (
        <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name}
          value={unit.specs?.[name]?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
            quantity: value === null ? null : { value, unit: specUnit(name) || "1" } })} />
      ))}
    </fieldset>
  );
}

function ValveSizingEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const mode = unit.options?.valve_sizing ?? "none";
  const fields = ["valve_diameter", "valve_fl", "valve_fd"];
  if (mode === "gas") fields.push("valve_xt");
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.valve_sizing.label")}</legend>
      <label className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.valve_sizing.service")}
        <select value={String(mode)} className="rounded-sm border border-border-strong bg-surface px-2 py-1 text-sm text-text"
          onChange={(e) => dispatch({ type: "set_options", id: unit.id, options: { valve_sizing: e.target.value } })}>
          {["none", "liquid", "gas"].map((service) => (
            <option key={service} value={service}>{t(`flowsheet.valve_sizing.${service}`)}</option>
          ))}
        </select>
      </label>
      {mode !== "none" && fields.map((name) => (
        <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name}
          value={unit.specs?.[name]?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
            quantity: value === null ? null : { value, unit: specUnit(name) } })} />
      ))}
    </fieldset>
  );
}

function DriverSizingEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.driver_sizing")}</legend>
      {["shaft_design_factor", "driver_efficiency"].map((name) => (
        <QuantityField key={`${unit.id}-${name}`} label={t(`flowsheet.specs.${name}`)} name={name}
          value={unit.specs?.[name]?.value}
          onCommit={(value) => dispatch({ type: "set_spec", id: unit.id, name,
            quantity: value === null ? null : { value, unit: specUnit(name) } })} />
      ))}
    </fieldset>
  );
}

function ZonesEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const zones = unit.options?.zones as number | undefined;
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.zone_analysis")}</legend>
      <label className="flex items-center justify-between gap-2 text-sm text-muted">
        {t("flowsheet.specs.zones")}
        <input type="number" min={1} max={100} step={1} inputMode="numeric" placeholder="10"
          value={zones ?? ""}
          onChange={(e) => {
            const v = e.target.value === "" ? undefined : Math.round(Number(e.target.value));
            dispatch({ type: "set_options", id: unit.id, options: { zones: v !== undefined && Number.isFinite(v) ? v : undefined } });
          }}
          className="num h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-right text-sm text-text" />
      </label>
      <p className="text-xs text-muted">{t("flowsheet.zones_hint")}</p>
    </fieldset>
  );
}

/** Starting geometry when the user switches shell-and-tube on (SI; 19 mm tubes, 2 passes). */
const DEFAULT_GEOMETRY = {
  tube_outer_diameter: 0.019, tube_inner_diameter: 0.0148, tube_length: 4.88, tube_count: 160, tube_passes: 2,
  pitch: 0.0254, layout: "triangular", shell_inner_diameter: 0.489, baffle_spacing: 0.2, tube_side: "cold",
};
const GEOMETRY_FIELDS = ["tube_outer_diameter", "tube_inner_diameter", "tube_length", "tube_count", "pitch",
  "shell_inner_diameter", "baffle_spacing", "wall_conductivity", "fouling_tube", "fouling_shell"] as const;

const BELL_FIELDS = ["crossflow_area", "crossflow_tube_fraction", "shell_leakage_area", "tube_leakage_area",
  "bundle_bypass_fraction", "seal_strips", "crossflow_rows", "total_rows"] as const;
type ExchangerGeometry = Record<string, number | string | Record<string, number>>;

/** Optional shell-and-tube geometry. */
function GeometryEditor({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const geometry = unit.options?.geometry as ExchangerGeometry | undefined;
  const bell = geometry?.bell as Record<string, number> | undefined;
  const set = (next: ExchangerGeometry | undefined) =>
    dispatch({ type: "set_options", id: unit.id, options: { geometry: next } });
  const select = "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  return (
    <fieldset className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3">
      <legend className="px-1 text-sm font-semibold">{t("flowsheet.geometry")}</legend>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={!!geometry} onChange={(e) => set(e.target.checked ? { ...DEFAULT_GEOMETRY } : undefined)} />
        {t("flowsheet.geometry_enable")}
      </label>
      <p className="text-xs text-muted">{t("flowsheet.geometry_hint")}</p>
      {geometry && (
        <>
          <label className="flex items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.geometry_fields.tube_side")}
            <select value={(geometry.tube_side as string) ?? "cold"} className={select}
              onChange={(e) => set({ ...geometry, tube_side: e.target.value })}>
              <option value="cold">{t("flowsheet.geometry_fields.side_cold")}</option>
              <option value="hot">{t("flowsheet.geometry_fields.side_hot")}</option>
            </select>
          </label>
          <label className="flex items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.geometry_fields.tube_passes")}
            <select value={String(geometry.tube_passes ?? 1)} className={select}
              onChange={(e) => set({ ...geometry, tube_passes: Number(e.target.value) })}>
              {[1, 2, 4, 6, 8].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <label className="flex items-center justify-between gap-2 text-sm text-muted">
            {t("flowsheet.geometry_fields.layout")}
            <select value={(geometry.layout as string) ?? "triangular"} className={select}
              onChange={(e) => set({ ...geometry, layout: e.target.value })}>
              <option value="triangular">{t("flowsheet.geometry_fields.triangular")}</option>
              <option value="square">{t("flowsheet.geometry_fields.square")}</option>
            </select>
          </label>
          {GEOMETRY_FIELDS.map((name) => (
            <QuantityField key={name} label={t(`flowsheet.geometry_fields.${name}`)} name={name}
              value={geometry[name] as number | undefined}
              onCommit={(v) => {
                const next = { ...geometry };
                if (v === null) delete next[name];
                else next[name] = name === "tube_count" ? Math.round(v) : v;
                set(next);
              }} />
          ))}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={!!bell} onChange={(e) => {
              const next = { ...geometry };
              if (e.target.checked) next.bell = { shell_leakage_area: 0, tube_leakage_area: 0,
                bundle_bypass_fraction: 0, seal_strips: 0 };
              else delete next.bell;
              set(next);
            }} />
            {t("flowsheet.bell.label")}
          </label>
          {bell && (
            <>
              <p className="text-xs text-muted">{t("flowsheet.bell.hint")}</p>
              {BELL_FIELDS.map((name) => (
                <QuantityField key={name} label={t(`flowsheet.bell.${name}`)} name={name}
                  value={bell[name]} onCommit={(v) => {
                    const next = { ...bell };
                    if (v === null) delete next[name];
                    else next[name] = v;
                    set({ ...geometry, bell: next });
                  }} />
              ))}
            </>
          )}
        </>
      )}
    </fieldset>
  );
}

/** The unit's tag (its id); a change renames it everywhere (T273). */
export function TagField({ unit }: { unit: Unit }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { setSelection, settings, setSettings } = useSelection();
  const [problem, setProblem] = useState<string | null>(null);
  const commit = (value: string) => {
    const next = value.trim();
    if (next === unit.id) return setProblem(null);
    const found = tagProblem(doc, unit.id, next);
    setProblem(found);
    if (found) return;
    dispatch({ type: "retag", mapping: { [unit.id]: next } });
    setSelection({ kind: "unit", id: next });
    if (settings?.kind === "unit" && settings.id === unit.id) setSettings({ ...settings, id: next });
  };
  const [tag, setTag] = useDraftText(unit.id);
  const label = t("tags.tag");
  const field = <input value={tag} onChange={(e) => setTag(e.target.value)}
    disabled={readOnly || !!doc.assignment} aria-invalid={!!problem} onBlur={() => commit(tag)}
    onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
    className="h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text" />;
  const error = problem && <p role="alert" className="text-xs text-error">{t(`tags.problems.${problem}`)}</p>;
  return <div className="flex flex-col gap-1">
    <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}{field}</label>
    {error}
  </div>;
}
