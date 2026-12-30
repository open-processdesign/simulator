import { EquipmentAlternatives } from "./EquipmentAlternatives";
import { StudyCheck } from "./StudyCheck";
import { InputEffect } from "./InputEffect";
import { domain, independentInputs, validRange } from "./studyLimits";
import { StudyBudget } from "./StudyBudget";
import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { commandButton, commands } from "@/lib/commands";
import type { Column } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import type { FlowsheetStudy, StudyVariable } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type StudyResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { kindOf } from "@/units/units";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, type Outcome } from "./shared";
import { inputOptions, keyOf, namesIn, outputOptions, spaced, withParts, type StudyOption } from "./study";

const field = "h-7 w-full rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text";

export function useNames() {
  const { t } = useTranslation();
  const units = useUnits();
  const short = (v: StudyVariable) => v.kind === "stream" && v.field.startsWith("recovery.") ? `${t("studyGoals.recovery")} · ${v.field.slice(9)}`
    : v.kind === "stream" && v.field === "waste_mass" ? t("studyGoals.waste_mass")
    : v.kind === "plant" && ["product_mass", "power", "npv"].includes(v.field) ? t(`studyGoals.${v.field}`)
    : v.kind === "formula" ? v.id : v.kind === "plant" ? t(`analysis.study.plant.${v.id}.${v.field}`)
    : t(`flowsheet.specs.${v.field}`, { defaultValue: t(`properties.${v.field}`, { defaultValue: v.field }) });
  return {
    short,
    label: (v: StudyVariable) => (v.kind === "unit" || v.kind === "stream" ? `${v.id} · ${short(v)}` : short(v)),
    /** Display unit and value; a field without a unit kind keeps the engine's SI unit. */
    unit: (v: StudyVariable, si = "1") => { const u = units.unit(v.field); return u !== "–" ? u : si === "1" ? "" : si; },
    show: (v: StudyVariable, value: number) => units.toDisplay(v.field, value),
  };
}

/** One of the quantities of the flowsheet, grouped by unit and stream. */
export function VariableChoice({ label, value, options, onChange }: {
  label: string; value: StudyVariable | undefined; options: StudyOption[]; onChange: (option: StudyOption | undefined) => void;
}) {
  const { t } = useTranslation();
  const names = useNames();
  const groups = [...new Set(options.map((o) => o.group))];
  const current = value ? keyOf(value) : "";
  return (
    <label className="flex flex-col gap-1 text-sm text-muted">
      {label}
      <select className={field} value={current} onChange={(e) => onChange(options.find((o) => keyOf(o.variable) === e.target.value))}>
        <option value="">{t("analysis.study.choose")}</option>
        {value && !options.some((o) => keyOf(o.variable) === current) && <option value={current}>{names.label(value)}</option>}
        {groups.map((g) => (
          <optgroup key={g} label={["economics", "footprint"].includes(g) && options.some(o => o.group === g && o.variable.kind === "plant") ? t(`studyGoals.${g}`) : t(`analysis.study.groups.${g}`, { defaultValue: g })}>
            {options.filter((o) => o.group === g).map((o) => <option key={keyOf(o.variable)} value={keyOf(o.variable)}>{names.label(o.variable)}</option>)}
          </optgroup>
        ))}
      </select>
    </label>
  );
}

export function List<T>({ title, items, onChange, blank, max, children }: {
  title: string; items: T[]; onChange: (items: T[]) => void; blank: T; max: number; children: (item: T, set: (patch: Partial<T>) => void) => ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <>
      {items.map((item, k) => (
        <fieldset key={k} className="flex flex-col gap-2 border-t border-border pt-2.5">
          <div className="flex items-center justify-between text-xs font-medium text-subtle">
            {title} {k + 1}
            <Button type="button" variant="ghost" size="sm" aria-label={t("analysis.study.remove", { name: `${title} ${k + 1}` })}
              onClick={() => onChange(items.filter((_, i) => i !== k))}><Trash2 aria-hidden /></Button>
          </div>
          {children(item, (patch) => onChange(items.map((old, i) => (i === k ? { ...old, ...patch } : old))))}
        </fieldset>
      ))}
      <Button type="button" variant="secondary" size="sm" className="self-start" disabled={items.length >= max} onClick={() => onChange([...items, blank])}>
        <Plus aria-hidden />{title}
      </Button>
    </>
  );
}

/** Lower and upper value in the unit of `variable`. */
export function Range({ variable, item, set, labels = ["analysis.study.lower", "analysis.study.upper"] }: {
  variable: StudyVariable | undefined; item: { lower?: number; upper?: number }; set: (patch: { lower?: number; upper?: number }) => void; labels?: string[];
}) {
  const { t } = useTranslation();
  return <>{(["lower", "upper"] as const).map((k, n) => (
    <QuantityField key={k + (variable ? keyOf(variable) : "")} label={t(labels[n])} name={variable?.field ?? "number"} value={item[k]} onCommit={(v) => set({ [k]: v ?? undefined })} />
  ))}</>;
}

/**
 * The four study tools edit a draft. Calculate writes it to the flowsheet and starts an ordinary
 * run, because the engine solves the study around the flowsheet.
 */
function StudyTool({ owns, parts, saved, inputs, children }: {
  /** Parts of the study that this tool edits. */
  owns: (keyof FlowsheetStudy)[];
  /** Parts to store; undefined while the form is incomplete. */
  parts: Partial<FlowsheetStudy> | undefined; saved: boolean; inputs: ReactNode; children: (study: StudyResults) => ReactNode;
}) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale, start } = useRun();
  const { status } = useEngine();
  const { label } = useNames();
  const [pending, setPending] = useState(false);
  useEffect(() => {
    if (!pending) return;
    setPending(false);
    void start();
  }, [pending, start]);
  const outcome: Outcome = run.state === "running" || pending ? { state: "running" } : run.state === "failed" ? { state: "failed", error: run.error }
    : run.state === "done" && !stale && doc.study ? { state: "done", result: { ok: !!run.results?.study, issues: run.issues, columns: owns.includes("sensitivity") ? columnsOf(run.results?.study?.sensitivity, label) : undefined } } : { state: "idle" };
  const others = Object.keys(doc.study ?? {}).filter((k) => !owns.includes(k as keyof FlowsheetStudy));
  return (
    <ToolLayout outcome={outcome} ready={status.state === "ready" && run.state !== "running"}
      blocked={readOnly || doc.assignment ? t("analysis.study.locked") : parts ? undefined : t("analysis.study.incomplete")}
      onRun={() => { dispatch({ type: "set_study", study: withParts(doc.study, parts!) }); setPending(true); }}
      inputs={<>
        {inputs}
        <p className="text-xs text-subtle">{t("analysis.study.help")}</p>
        {others.length > 0 && <p className="text-xs text-subtle">{t("analysis.study.others", { names: others.map((k) => t(`analysis.study.parts.${k}`)).join(", ") })}</p>}
        {saved && !readOnly && !doc.assignment && (
          <Button type="button" variant="ghost" size="sm" className="self-start" onClick={() => dispatch({ type: "set_study",
            study: withParts(doc.study, Object.fromEntries(owns.map((k) => [k, undefined]))) })}>{t("analysis.study.delete")}</Button>
        )}
      </>}>
      {() => run.state === "done" && run.results?.study && children(run.results.study)}
    </ToolLayout>
  );
}

/** The sweep as columns for the table and CSV; a point that failed has only its input. */
function columnsOf(sweep: StudyResults["sensitivity"], label: (v: StudyVariable) => string): Record<string, Column> | undefined {
  if (!sweep?.rows.length) return undefined;
  const first = sweep.rows.find((r) => "outputs" in r);
  return Object.fromEntries([["input", { label: label(sweep.input), unit: sweep.rows[0].input.unit, values: sweep.rows.map((r) => r.input.value) }],
    ...sweep.outputs.map((v, k) => [`output_${k}`, { label: label(v), unit: first && "outputs" in first ? first.outputs[k].unit : "1",
      values: sweep.rows.map((r) => ("outputs" in r ? r.outputs[k].value : null)) }])]);
}

export function useOptions() {
  const { doc } = useFlowsheet();
  const { run } = useRun();
  const inputs = inputOptions(doc);
  const solved = run.state === "done" ? run.results : null;
  return { inputs, outputs: outputOptions(doc, solved), solved: !!solved };
}

export function NeedRun({ show }: { show: boolean }) {
  const { t } = useTranslation();
  return show ? <p className="text-sm text-muted">{t("analysis.study.need_run")}</p> : null;
}

/** One input over a range and what follows (T141). */
export function Sensitivity() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { inputs, outputs, solved } = useOptions();
  const old = doc.study?.sensitivity;
  const [variable, setVariable] = useState(old?.variable);
  const [range, setRange] = useState<{ lower?: number; upper?: number }>({ lower: old?.values[0], upper: old?.values.at(-1) });
  const [points, setPoints] = useState(old?.values.length ?? 11);
  const [observe, setObserve] = useState<{ variable?: StudyVariable }[]>(old?.observe.map((v) => ({ variable: v })) ?? [{}]);
  const chosen = observe.flatMap((o) => (o.variable ? [o.variable] : []));
  const complete = variable && range.lower !== undefined && range.upper !== undefined && range.lower !== range.upper && chosen.length > 0 && chosen.length === observe.length;
  const parts = complete ? { sensitivity: { variable, values: spaced(range.lower!, range.upper!, points), observe: chosen } } : undefined;
  return (
    <StudyTool owns={["sensitivity"]} parts={parts} saved={!!old} inputs={<>
      <VariableChoice label={t("analysis.study.input")} value={variable} options={inputs} onChange={(o) => {
        setVariable(o?.variable);
        setRange(o?.value ? { lower: 0.8 * o.value, upper: 1.2 * o.value } : {});
      }} />
      <Range variable={variable} item={range} set={(patch) => setRange({ ...range, ...patch })} labels={["analysis.study.from", "analysis.study.to"]} />
      <QuantityField label={t("analysis.study.points")} name="number" value={points} onCommit={(v) => v && setPoints(Math.min(Math.max(Math.round(v), 2), 101))} />
      <NeedRun show={!solved} />
      <List title={t("analysis.study.output")} items={observe} onChange={setObserve} blank={{}} max={6}>
        {(item, set) => <VariableChoice label={t("analysis.study.result")} value={item.variable} options={outputs} onChange={(o) => set({ variable: o?.variable })} />}
      </List>
    </>}>
      {(study) => study.sensitivity && <Sweep sweep={study.sensitivity} names={names} />}
    </StudyTool>
  );
}

function Sweep({ sweep, names }: { sweep: NonNullable<StudyResults["sensitivity"]>; names: ReturnType<typeof useNames> }) {
  const { t } = useTranslation();
  const { snapshot } = useRun();
  const solved = sweep.rows.flatMap((r) => ("error" in r ? [] : [r]));
  const data = solved.length > 0 && snapshot.full?.results.study?.sensitivity === sweep ? columnsOf(sweep, names.label) : undefined;
  const columns = data && Object.fromEntries([
    [`input/${keyOf(sweep.input)}`, { ...data.input, quantity: kindOf(sweep.input.field) }],
    ...sweep.outputs.map((output, i) => [`output/${keyOf(output)}`, { ...data[`output_${i}`], quantity: kindOf(output.field) }]),
  ]);
  const chart = columns && commandButton(commands.chart, undefined, { source: { kind: "sensitivity" }, expected: sweep, columns });
  const failed = sweep.rows.length - solved.length;
  const unit = (v: StudyVariable, si?: string) => { const u = names.unit(v, si); return names.label(v) + (u && ` [${u}]`); };
  const ends = sweep.rows.map((r) => names.show(sweep.input, r.input.value));
  return (
    <>
      {chart && <Button variant="secondary" className="self-start" onClick={chart.onClick}>{chart.label}</Button>}
      {failed > 0 && <p className="text-sm text-muted">{t("analysis.study.failed", { count: failed })}</p>}
      <div className="grid gap-4 2xl:grid-cols-2">
        {solved.length > 0 && sweep.outputs.map((v, k) => (
          <Card key={k} title={names.label(v)}>
            <XYChart title={names.label(v)} xLabel={unit(sweep.input, sweep.rows[0].input.unit)} yLabel={unit(v, solved[0].outputs[k].unit)}
              xRange={[Math.min(...ends), Math.max(...ends)]}
              lines={[{ id: "line", name: names.label(v), color: `var(--opd-series-${k + 1})`,
                points: solved.map((r) => [names.show(sweep.input, r.input.value), names.show(v, r.outputs[k].value)]) }]} />
          </Card>
        ))}
      </div>
    </>
  );
}

type Target = { variable?: StudyVariable; lower?: number; upper?: number; observe?: StudyVariable; target?: number; unit?: string };
type Link = { source?: StudyVariable; destination?: StudyVariable; factor: number; offset: number };

/** Inputs found from wanted results (Adjust) and inputs tied to others (Set) (T141). */
export function Targets() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { inputs, outputs, solved } = useOptions();
  const old = doc.study;
  const [targets, setTargets] = useState<Target[]>(() => old?.adjust?.map((a) => ({ ...a, target: a.target.value, unit: a.target.unit })) ?? (old?.sets ? [] : [{}]));
  const [links, setLinks] = useState<Link[]>(() => old?.sets?.map((s) => ({ factor: 1, offset: 0, ...s })) ?? []);
  const complete = targets.length + links.length > 0
    && targets.every((x) => x.variable && x.observe && x.target !== undefined && x.lower !== undefined && x.upper !== undefined && x.lower < x.upper)
    && links.every((x) => x.source && x.destination);
  const parts = complete ? {
    adjust: targets.map((x) => ({ variable: x.variable!, observe: x.observe!, target: { value: x.target!, unit: x.unit! }, lower: x.lower!, upper: x.upper! })),
    sets: links.map((x) => ({ source: x.source!, destination: x.destination!, factor: x.factor, offset: x.offset })) } : undefined;
  return (
    <StudyTool owns={["adjust", "sets"]} parts={parts} saved={!!(old?.adjust ?? old?.sets)} inputs={<>
      <NeedRun show={!solved} />
      <List title={t("analysis.study.target")} items={targets} onChange={setTargets} blank={{}} max={10}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.result")} value={item.observe} options={outputs} onChange={(o) => set({ observe: o?.variable, unit: o?.unit, target: o?.value })} />
          <QuantityField key={item.observe && keyOf(item.observe)} label={t("analysis.study.wanted")} name={item.observe?.field ?? "number"} value={item.target} onCommit={(v) => set({ target: v ?? undefined })} />
          <VariableChoice label={t("analysis.study.by_changing")} value={item.variable} options={inputs}
            onChange={(o) => set({ variable: o?.variable, lower: o?.value && 0.5 * o.value, upper: o?.value && 1.5 * o.value })} />
          <Range variable={item.variable} item={item} set={set} />
        </>}
      </List>
      <List title={t("analysis.study.link")} items={links} onChange={setLinks} blank={{ factor: 1, offset: 0 }} max={20}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.destination")} value={item.destination} options={inputs} onChange={(o) => set({ destination: o?.variable })} />
          <VariableChoice label={t("analysis.study.source")} value={item.source} options={inputs} onChange={(o) => set({ source: o?.variable })} />
          <QuantityField label={t("analysis.study.factor")} name="number" value={item.factor} onCommit={(v) => v !== null && set({ factor: v })} />
          <QuantityField label={t("analysis.study.offset")} name="number" value={item.offset} onCommit={(v) => v !== null && set({ offset: v })} />
        </>}
      </List>
    </>}>
      {(study) => study.adjustments.length > 0 && (
        <Card title={t("analysis.study.found")}>
          <Values rows={study.adjustments.flatMap((a) => [{ variable: a.input, q: a.value }, { variable: a.output, q: a.observed }])} names={names} />
        </Card>
      )}
    </StudyTool>
  );
}

export function Values({ rows, names }: { rows: { variable: StudyVariable; q: { value: number; unit: string }; note?: string }[]; names: ReturnType<typeof useNames> }) {
  const { i18n } = useTranslation();
  return (
    <table className="max-w-xl text-sm"><tbody>
      {rows.map(({ variable, q, note }, k) => (
        <tr key={k} className="border-b border-border last:border-b-0">
          <td className="px-2 py-1.5">{names.label(variable)}{note && <span className="block text-xs text-muted">{note}</span>}</td>
          <td className="num px-2 py-1.5 text-right">{names.show(variable, q.value).toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 6 })}</td>
          <td className="num px-2 py-1.5 text-xs text-muted">{names.unit(variable, q.unit)}</td>
        </tr>
      ))}
    </tbody></table>
  );
}

type Formula = { id: string; expression: string; unit: string; variables: Record<string, StudyVariable>; destination?: StudyVariable };

/** Own indicators, or inputs calculated from other inputs (T155B). */
export function Formulas() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { inputs, outputs, solved } = useOptions();
  const old = doc.study?.formulas;
  const [formulas, setFormulas] = useState<Formula[]>(() => old?.map((f) => ({ unit: "1", variables: {}, ...f })) ?? [{ id: "F1", expression: "", unit: "1", variables: {} }]);
  const used = (f: Formula) => Object.fromEntries(namesIn(f.expression).flatMap((n) => (f.variables[n] ? [[n, f.variables[n]]] : [])));
  const complete = formulas.length > 0 && new Set(formulas.map((f) => f.id)).size === formulas.length
    && formulas.every((f) => /^[A-Za-z][\w-]*$/.test(f.id) && f.expression.trim() && Object.keys(used(f)).length === namesIn(f.expression).length);
  const next = Array.from({ length: formulas.length + 1 }, (_, k) => `F${k + 1}`).find((id) => !formulas.some((f) => f.id === id))!;
  const text = (label: string, value: string, onChange: (v: string) => void) => (
    <label className="flex items-center justify-between gap-2 text-sm text-muted">{label}
      <input className="num h-7 w-44 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text" value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
  return (
    <StudyTool owns={["formulas"]} parts={complete ? { formulas: formulas.map((f) => ({ ...f, unit: f.unit.trim() || "1", variables: used(f) })) } : undefined} saved={!!old} inputs={<>
      <NeedRun show={!solved} />
      <p className="text-xs text-subtle">{t("analysis.study.formula_help")}</p>
      <List title={t("analysis.study.formula")} items={formulas} onChange={setFormulas} blank={{ id: next, expression: "", unit: "1", variables: {} }} max={20}>
        {(item, set) => <>
          {text(t("analysis.study.name"), item.id, (id) => set({ id }))}
          <label className="flex flex-col gap-1 text-sm text-muted">{t("analysis.study.expression")}
            <input className={`num ${field}`} value={item.expression} placeholder="a / (a + b)" onChange={(e) => set({ expression: e.target.value })} />
          </label>
          {namesIn(item.expression).map((n) => (
            <VariableChoice key={n} label={`${n} =`} value={item.variables[n]} options={item.destination ? inputs : outputs}
              onChange={(o) => { const { [n]: _old, ...rest } = item.variables; set({ variables: o ? { ...rest, [n]: o.variable } : rest }); }} />
          ))}
          {text(t("analysis.study.unit"), item.unit, (unit) => set({ unit }))}
          <VariableChoice label={t("analysis.study.write_to")} value={item.destination} options={inputs}
            onChange={(o) => set({ destination: o?.variable, ...(!!o === !!item.destination ? {} : { variables: {} }) })} />
        </>}
      </List>
    </>}>
      {(study) => (study.formulas?.length ?? 0) > 0 && (
        <Card title={t("analysis.study.values")}>
          <Values rows={study.formulas!.map((f) => ({ variable: { kind: "formula", id: f.id, field: "value" }, q: f.value }))} names={names} />
        </Card>
      )}
    </StudyTool>
  );
}

type Bounded = { variable?: StudyVariable; lower?: number; upper?: number };
type Limit = { observe?: StudyVariable; lower?: number; upper?: number };

/** Best values of up to five inputs (T155B). */
export function Optimiser() {
  return <><EquipmentAlternatives /><OptimiserForm /></>;
}

function OptimiserForm() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const names = useNames();
  const { outputs, solved } = useOptions();
  const inputs = independentInputs(doc);
  const old = doc.study?.optimize;
  const [goal, setGoal] = useState<"minimize" | "maximize">(old?.goal ?? "minimize");
  const [objective, setObjective] = useState(old?.objective);
  const [variables, setVariables] = useState<Bounded[]>(old?.variables ?? [{}]);
  const [constraints, setConstraints] = useState<Limit[]>(old?.constraints ?? []);
  const ordered = (x: { lower?: number; upper?: number }) => x.lower === undefined || x.upper === undefined || x.lower < x.upper;
  const complete = objective && variables.length > 0 && variables.every((x) => x.variable && inputs.some(o => keyOf(o.variable) === keyOf(x.variable!)) && validRange(doc, x.variable, x.lower, x.upper))
    && constraints.every((x) => x.observe && (x.lower !== undefined || x.upper !== undefined) && ordered(x));
  const parts = complete ? { optimize: { goal, objective, variables: (variables as Required<Bounded>[]).map(v => ["count", "tray"].includes(domain(doc, v.variable).reason) ? { ...v, integer: true } : v), constraints: constraints as (Limit & { observe: StudyVariable })[] } } : undefined;
  return (
    <StudyTool owns={["optimize"]} parts={parts} saved={!!old} inputs={<>
      <StudyBudget doc={doc} mode="optimize" request={parts?.optimize} />
      <NeedRun show={!solved} />
      <Choice label={t("analysis.study.goal")} value={goal} onChange={(v) => setGoal(v as "minimize")}
        options={["minimize", "maximize"].map((v) => ({ value: v, label: t(`analysis.study.${v}`) }))} />
      <VariableChoice label={t("analysis.study.objective")} value={objective} options={outputs} onChange={(o) => setObjective(o?.variable)} />
      {objective?.kind === "plant" && objective.field === "npv" && <p className="text-xs text-muted">{t("studyGoals.basis")}</p>}
      <List title={t("analysis.study.input")} items={variables} onChange={setVariables} blank={{}} max={5}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.by_changing")} value={item.variable} options={inputs}
            onChange={(o) => set({ variable: o?.variable, lower: undefined, upper: undefined })} />
          <Range variable={item.variable} item={item} set={set} />
          {item.variable && <InputEffect key={JSON.stringify([doc, objective, item])} doc={doc} objective={objective}
            variable={item.variable} lower={item.lower} upper={item.upper}
            unit={inputs.find(o => keyOf(o.variable) === keyOf(item.variable!))?.unit ?? ""} />}
        </>}
      </List>
      <List title={t("analysis.study.constraint")} items={constraints} onChange={setConstraints} blank={{}} max={10}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.result")} value={item.observe} options={outputs} onChange={(o) => set({ observe: o?.variable, lower: undefined, upper: undefined })} />
          <Range variable={item.observe} item={item} set={set} />
        </>}
      </List>
      <p className="text-xs text-subtle">{t("analysis.study.optimiser_help")}</p>
      <SampledStudy optimize={parts?.optimize} />
    </>}>
      {({ optimum }) => optimum && (
        <>
          <KeyFigures items={[{ label: t("analysis.study.evaluations"), kind: "number", value: optimum.evaluations, digits: 0 },
            { label: t("analysis.study.active"), kind: "number", value: optimum.active_constraints, digits: 0 }]} />
          <StudyCheck point={optimum} />
          <Card title={t("analysis.study.best")}>
            <Values names={names} rows={[{ variable: optimum.objective.output, note: t(`analysis.study.${optimum.goal}`),
              q: { value: optimum.objective.value, unit: outputs.find((o) => keyOf(o.variable) === keyOf(optimum.objective.output))?.unit ?? "1" } },
            ...optimum.variables.map((v) => ({ variable: v.input, q: v.value, note: v.at_bound ? t(`analysis.study.at_${v.at_bound}`) : undefined }))]} />
            {optimum.failed > 0 && <p className="text-xs text-subtle">{t("analysis.study.failed", { count: optimum.failed })}</p>}
          </Card>
        </>
      )}
    </StudyTool>
  );
}

type SampleInput = { variable?: StudyVariable; distribution: string; lower?: number; upper?: number };

function SampledStudy({ optimize }: { optimize?: FlowsheetStudy["optimize"] }) {
  const { doc } = useFlowsheet();
  const { t } = useTranslation();
  const [inputs, setInputs] = useState<SampleInput[]>([{ distribution: "uniform" }]);
  const [points, setPoints] = useState("3");
  const [samples, setSamples] = useState("10");
  const [seed, setSeed] = useState("1");
  const design = optimize?.variables[0];
  const options = independentInputs(doc).filter(o => (!design || keyOf(o.variable) !== keyOf(design.variable))
    && !["tray", "count"].includes(domain(doc, o.variable).reason));
  const solves = Number(points) * (Number(samples) + 1);
  const valid = optimize && design && optimize.variables.length === 1 && !doc.study?.adjust?.length
    && Number.isInteger(Number(points)) && Number(points) >= 2 && Number.isInteger(Number(samples)) && Number(samples) >= 10
    && solves <= 256 && seed !== "" && Number.isSafeInteger(Number(seed)) && inputs.length > 0
    && new Set(inputs.map(i => i.variable && keyOf(i.variable))).size === inputs.length
    && inputs.every(i => options.some(o => i.variable && keyOf(o.variable) === keyOf(i.variable))
       && validRange(doc, i.variable, i.lower, i.upper));
  const setting = (key: string, value: string, change: (v: string) => void) =>
    <label className="flex justify-between text-sm">{t(`sampledStudy.${key}`)}
      <input type="number" value={value} className="num w-20 border border-border-strong bg-surface text-right"
        onChange={e => change(e.target.value)} />
    </label>;
  return <details className="rounded-sm border border-border p-2">
    <summary className="cursor-pointer text-sm font-medium">{t("sampledStudy.title")}</summary>
    <div className="mt-2 flex flex-col gap-2">
      <p className="text-xs text-muted">{t("sampledStudy.help")}</p>
      {setting("points", points, setPoints)}
      {setting("samples", samples, setSamples)}
      {setting("seed", seed, setSeed)}
      <List items={inputs} onChange={setInputs} blank={{ distribution: "uniform" }} max={8} title={t("analysis.uncertainty.input")}>
        {(item, set) => <>
          <VariableChoice label={t("analysis.study.input")} options={options} value={item.variable}
            onChange={o => set({ variable: o?.variable, lower: undefined, upper: undefined })} />
          <Choice label={t("analysis.uncertainty.distribution")} value={item.distribution} onChange={distribution => set({ distribution })}
            options={["uniform", "normal"].map(value => ({ value, label: t(`analysis.uncertainty.${value}`) }))} />
          <Range variable={item.variable} item={item} set={set} />
        </>}
      </List>
      <p className="text-xs text-muted">{t("analysis.uncertainty.help")}</p>
      <p className="text-sm">{valid ? t("sampledStudy.total", { count: solves }) : t("sampledStudy.invalid")}</p>
      <StudyBudget doc={doc} mode="sample_grid" request={valid ? { optimize, inputs, points: Number(points),
        samples: Number(samples), seed: Number(seed) } : undefined} />
    </div>
  </details>;
}
