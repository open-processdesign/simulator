import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AlarmState } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { resultName } from "@/results/UnitResults";
import { ALARMS, LIMITS, safetyOf, type AlarmLimits as Limits, type AlarmName, type AlarmRow, type AlarmSetting, type LimitName, type NodeRef } from "@/safety/record";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { kindOf } from "@/units/units";
import { useUnits } from "@/units/UnitSetProvider";
import { useShow } from "./CostTools";
import { Badge, CheckMessages, SafetyNote, SelectField, TextField, nodeKey, useCheck, useNodes } from "./SafetyFields";
import { Card } from "./shared";

const FLOW: Record<string, string> = { "mol/s": "molar_flow", "kg/s": "mass_flow", "m3/s": "volumetric_flow" };
const PRIORITIES = ["high", "medium", "low"];
const isAlarm = (name: LimitName): name is AlarmName => (ALARMS as readonly string[]).includes(name);
export const stateTone = (state: AlarmState) => (state === "normal" ? "ok" : state === "missing" ? "plain" : state === "outside_normal" || state === "L" || state === "H" ? "warn" : "error");
/** The name that fixes unit and digits of a row's numbers. */
export const quantityOf = (row: { variable: string; unit: string }) => (row.variable === "flow" ? FLOW[row.unit] ?? "molar_flow" : row.variable);

/** Design limits and alarm settings beside the last run (T267). */
export function AlarmLimits() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const units = useUnits();
  const show = useShow();
  const nodes = useNodes(doc);
  const rows = safetyOf(doc).alarms;
  const results = run.state === "done" && !stale ? run.results : null;
  const [chosen, setChosen] = useState(nodes[0] ? nodeKey(nodes[0].node) : "");
  const [variable, setVariable] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const answer = useCheck("alarms", { units: doc.units, streams: doc.streams, results }, rows.length ? { rows } : null);
  const result = answer.result?.ok ? answer.result : undefined;

  const save = (next: AlarmRow[]) => dispatch({ type: "set_safety", input: { alarms: { rows: next } } });
  const node = (nodes.find((n) => nodeKey(n.node) === chosen) ?? nodes[0])?.node;
  // A stream has fixed quantities; a unit has the results of the last run.
  const variables: { variable: string; unit: string }[] = !node ? [] : node.kind === "stream"
    ? [{ variable: "temperature", unit: "K" }, { variable: "pressure", unit: "Pa" }, ...Object.keys(FLOW).map((unit) => ({ variable: "flow", unit }))]
    : Object.entries(results?.units?.[node.id] ?? {}).map(([name, q]) => ({ variable: name, unit: q.unit }));
  const free = variables.filter((v) => !rows.some((r) => nodeKey(r.node) === nodeKey(node!) && r.variable === v.variable));
  const id = (v: { variable: string; unit: string }) => `${v.variable}|${v.unit}`;
  const pick = free.find((v) => id(v) === variable) ?? free[0];
  const label = (r: { variable: string; unit: string }) => resultName(t, quantityOf(r));
  const at = (ref: NodeRef | { kind: string; id: string }) => `${ref.id}`;
  const priorities = Object.entries(result?.priority_counts?.total.by_priority ?? {});
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-72 max-w-full"><SelectField label={t("safety.hazop.node")} value={node ? nodeKey(node) : ""} options={nodes.map((n) => ({ value: nodeKey(n.node), label: n.label }))} onChange={setChosen} /></div>
        <div className="w-56"><SelectField label={t("safety.alarms.variable")} value={pick ? id(pick) : ""} options={free.map((v) => ({ value: id(v), label: label(v) }))} onChange={setVariable} /></div>
        <Button type="button" disabled={readOnly || !pick} onClick={() => { save([...rows, { node: node!, ...pick!, limits: {} }]); setOpen(rows.length); }}>{t("safety.alarms.add")}</Button>
      </div>
      {!results && <p className="text-sm text-muted">{t("safety.alarms.need_run")}</p>}
      <CheckMessages answer={answer} />
      {rows.length > 0 && (
        <Card title={t("safety.alarms.table")}>
          <ul className="flex flex-col">
            {rows.map((row, index) => {
              const checked = result?.rows?.[index];
              const kind = quantityOf(row);
              const current = checked && checked.variable === row.variable && checked.node.id === row.node.id ? checked : undefined;
              return (
                <li key={`${nodeKey(row.node)}-${row.variable}`} className="border-b border-border last:border-b-0">
                  <button type="button" aria-expanded={open === index} onClick={() => setOpen(open === index ? null : index)}
                    className={cn("flex w-full flex-wrap items-center gap-x-3 px-1 py-1.5 text-left text-sm hover:bg-surface-muted", open === index && "bg-surface-muted")}>
                    <span className="w-56 shrink-0 font-medium">{at(row.node)}, {label(row)}</span>
                    <span className="num w-32 shrink-0 text-right">{show(kind, current?.value ?? undefined)} <span className="text-xs text-muted">{units.unit(kind)}</span></span>
                    <span className="num min-w-0 flex-1 truncate text-xs text-muted">
                      {LIMITS.filter((n) => row.limits[n] !== undefined).map((n) => `${t(`safety.alarms.short.${n}`)} ${show(kind, limitValue(row.limits, n))}`).join("  ·  ") || t("safety.alarms.no_limits")}
                    </span>
                    {current && <Badge tone={stateTone(current.state)}>{t(`safety.alarms.state.${current.state}`)}</Badge>}
                  </button>
                  {open === index && <LimitEditor row={row} disabled={readOnly} onChange={(limits) => save(rows.map((r, k) => (k === index ? { ...r, limits } : r)))}
                    onRemove={() => { setOpen(null); save(rows.filter((_, k) => k !== index)); }} />}
                </li>
              );
            })}
          </ul>
          {result && (priorities.length > 0 || !!result.priority_counts?.total.unassigned) && (
            <p className="text-xs text-muted">{t("safety.alarms.priorities")}: {[...priorities.map(([p, n]) => `${t(`safety.alarms.priority_${p}`, { defaultValue: p })} ${n}`),
              ...(result.priority_counts!.total.unassigned ? [`${t("safety.alarms.priority_none")} ${result.priority_counts!.total.unassigned}`] : [])].join(" · ")}</p>
          )}
        </Card>
      )}
      {!!result?.findings?.length && (
        <Card title={t("safety.findings")}>
          <ul className="flex flex-col gap-1 text-sm">
            {result.findings.map((f, k) => {
              const row = rows[f.row_index ?? -1];
              const name = (v: unknown) => t(`safety.alarms.limit.${String(v)}`, { defaultValue: String(v) });
              return (
                <li key={k}>
                  {row && <button type="button" className="mr-1 text-accent-strong hover:underline" onClick={() => setOpen(f.row_index!)}>{at(row.node)}, {label(row)}</button>}
                  {t(`safety.checks.${f.check}`, { defaultValue: f.check, field: name(f.field), lower: name(f.lower), upper: name(f.upper) })}
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      <p className="text-xs text-subtle">{t("safety.alarms.help")}</p>
      <SafetyNote />
    </div>
  );
}

const limitValue = (limits: Limits, name: LimitName) => (isAlarm(name) ? limits[name]?.value : limits[name]);

function LimitEditor({ row, disabled, onChange, onRemove }: { row: AlarmRow; disabled: boolean; onChange: (limits: Limits) => void; onRemove: () => void }) {
  const { t } = useTranslation();
  const kind = quantityOf(row);
  const base = kindOf(kind);
  const spread = base === "temperature" ? "temperature_difference" : base === "pressure" ? "pressure_difference" : kind;
  const set = (name: LimitName, value: number | null) => {
    const next: Record<string, unknown> = { ...row.limits };
    if (value === null) delete next[name];
    else next[name] = isAlarm(name) ? { ...row.limits[name], value } : value;
    onChange(next as Limits);
  };
  const detail = (name: AlarmName, next: Partial<AlarmSetting>) => {
    const setting = Object.fromEntries(Object.entries({ ...row.limits[name]!, ...next }).filter(([, v]) => v !== undefined && v !== ""));
    onChange({ ...row.limits, [name]: setting });
  };
  return (
    <div className="flex flex-col gap-3 bg-surface-muted px-3 pb-3 pt-2">
      <div className="grid gap-x-8 gap-y-1.5 md:grid-cols-2">
        {/* Lower limits on the left, upper limits on the right, the outermost first. */}
        {[0, 1, 2, 3].flatMap((k) => [LIMITS[k], LIMITS[7 - k]]).map((name) => (
          <QuantityField key={name} label={t(`safety.alarms.limit.${name}`)} name={kind} value={limitValue(row.limits, name)} disabled={disabled} onCommit={(v) => set(name, v)} />
        ))}
      </div>
      {ALARMS.filter((name) => row.limits[name]).map((name) => {
        const a = row.limits[name]!;
        return (
          <fieldset key={name} className="grid items-end gap-3 border-t border-border pt-2 md:grid-cols-[8rem_1fr_1fr_1.4fr]">
            <legend className="float-left w-full text-xs font-semibold md:col-span-4">{t(`safety.alarms.limit.${name}`)}</legend>
            <SelectField label={t("safety.alarms.priority")} value={a.priority ?? ""} disabled={disabled} onChange={(v) => detail(name, { priority: v || undefined })}
              options={[{ value: "", label: t("safety.alarms.priority_none") }, ...[...PRIORITIES, ...(a.priority && !PRIORITIES.includes(a.priority) ? [a.priority] : [])].map((p) => ({ value: p, label: t(`safety.alarms.priority_${p}`, { defaultValue: p }) }))]} />
            <TextField label={t("safety.alarms.cause")} value={a.cause ?? ""} disabled={disabled} onCommit={(v) => detail(name, { cause: v })} />
            <TextField label={t("safety.alarms.consequence")} value={a.consequence ?? ""} disabled={disabled} onCommit={(v) => detail(name, { consequence: v })} />
            <TextField label={t("safety.alarms.operator_action")} value={a.operator_action ?? ""} disabled={disabled} onCommit={(v) => detail(name, { operator_action: v })} />
            <div className="flex flex-wrap gap-x-8 gap-y-1.5 md:col-span-4">
              <QuantityField label={t("safety.alarms.response_time")} name="time" value={a.response_time} disabled={disabled} onCommit={(v) => detail(name, { response_time: v ?? undefined })} />
              <QuantityField label={t("safety.alarms.deadband")} name={spread} value={a.deadband} disabled={disabled} onCommit={(v) => detail(name, { deadband: v ?? undefined })} />
            </div>
          </fieldset>
        );
      })}
      <Button type="button" size="sm" variant="ghost" className="self-end" disabled={disabled} onClick={onRemove}>{t("safety.alarms.remove")}</Button>
    </div>
  );
}
