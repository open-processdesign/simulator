import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, Calculation, Column, PartialResult } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { formatNumber } from "@/lib/format";
import { DataTables } from "./DataTable";
import { IssueList } from "@/results/IssueList";
import { useUnits } from "@/units/UnitSetProvider";

export type Outcome = { state: "idle" } | { state: "running"; partial?: PartialResult } | { state: "failed"; error: string } | { state: "done"; result: AnalysisResult };

/** Runs one calculation in the engine; a later answer never replaces a newer one. With `live`, the rows calculated so far come with the running state. */
export function useCalculation(name: Calculation, live = false) {
  const { client, status } = useEngine();
  const [outcome, setOutcome] = useState<Outcome>({ state: "idle" });
  const run = async (doc: unknown, request: unknown) => {
    if (!client) return;
    setOutcome({ state: "running" });
    try {
      const result = await (live
        ? client.calculate(name, doc, request, (partial) => setOutcome((old) => (old.state === "running" ? { state: "running", partial: joined(old.partial, partial) } : old)))
        : client.calculate(name, doc, request));
      setOutcome({ state: "done", result });
      return result;
    } catch (error) {
      setOutcome({ state: "failed", error: String(error) });
    }
  };
  return { outcome, run, ready: status.state === "ready" && outcome.state !== "running" };
}

/** The rows sent so far and the new ones. */
export function joined(old: PartialResult | undefined, next: PartialResult): PartialResult {
  if (!old) return next;
  return { ...next, columns: Object.fromEntries(Object.entries(next.columns).map(([key, c]) => [key, { ...c, values: [...(old.columns[key]?.values ?? []), ...c.values] }])) };
}

const same = (v: number) => v;

/** The rows of two columns where both have a value. */
export function pointsOf(x: Column, y: Column, showX = same, showY = same): [number, number][] {
  return x.values.flatMap((v, k) => {
    const w = y.values[k];
    return v == null || w == null ? [] : [[showX(v), showY(w)] as [number, number]];
  });
}

/** Compositions, one row per point, from the named columns. */
export const rowsOf = (columns: Record<string, Column>, names: string[]) =>
  columns[names[0]].values.map((_, k) => names.map((n) => columns[n].values[k] ?? 0));

/** Inputs on the left, the answer on the right. */
export function ToolLayout({ inputs, outcome, ready, onRun, blocked, idle, action, live, children }: {
  inputs: ReactNode; outcome: Outcome; ready: boolean; onRun: () => void; blocked?: string; /** Other words than "calculate". */ idle?: string; action?: string; /** The rows calculated so far, while it runs. */ live?: (partial: PartialResult) => ReactNode; children: (result: AnalysisResult) => ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form className="flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[23rem]"
        onSubmit={(e) => { e.preventDefault(); onRun(); }}>
        {inputs}
        {blocked && <p className="text-sm text-muted">{blocked}</p>}
        <Button type="submit" className="mt-1 self-end" disabled={!ready || !!blocked}>{action ?? t("analysis.calculate")}</Button>
      </form>
      <section aria-live="polite" className="flex w-full min-w-0 flex-1 flex-col gap-4">
        {outcome.state === "idle" && <p className="text-sm text-muted">{idle ?? t("analysis.idle")}</p>}
        {outcome.state === "running" && !(live && outcome.partial) && <p className="text-sm text-muted">{t("run.running")}</p>}
        {outcome.state === "running" && live && outcome.partial && live(outcome.partial)}
        {outcome.state === "failed" && <p role="alert" className="text-sm text-error">{t("results.engine_error", { error: outcome.error })}</p>}
        {outcome.state === "done" && (
          <>
            {outcome.result.issues.length > 0 && <IssueList issues={outcome.result.issues} />}
            {outcome.result.ok && children(outcome.result)}
            {outcome.result.ok && <DataTables result={outcome.result} />}
          </>
        )}
      </section>
    </div>
  );
}

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-3 rounded-md border border-border bg-surface p-4">
      {title && <h2 className="text-sm font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

export function Choice({ label, value, options, onChange }: {
  label: string; value: string; options: { value: string; label: string }[]; onChange: (value: string) => void;
}) {
  return (
    <label className="flex items-center justify-between gap-2 text-sm text-muted">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}
        className="h-7 w-44 rounded-sm border border-border-strong bg-surface px-1.5 text-sm text-text">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

/** The main numbers of an answer; `kind` is a unit kind or OPD name. */
export function KeyFigures({ items }: { items: { label: string; kind: string; value: number | null; digits?: number; /** The button to its calculation. */ step?: ReactNode }[] }) {
  const { i18n } = useTranslation();
  const units = useUnits();
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-surface lg:grid-cols-4">
      {items.map((f) => (
        <div key={f.label} className="px-4 py-3 shadow-[0_0_0_1px_var(--opd-border)]">
          <dt className="text-xs text-muted">{f.label}{f.step}</dt>
          <dd className="num mt-0.5 text-lg">
            {f.value === null ? "–" : formatNumber(units.toDisplay(f.kind, f.value), i18n.resolvedLanguage, f.digits ?? units.digits(f.kind))}
            {f.value !== null && units.unit(f.kind) !== "–" && <span className="ml-1 text-xs text-muted">{units.unit(f.kind)}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function ValueTable({ columns, rows }: { columns: { label: string; kind: string; digits?: number }[]; rows: (number | null)[][] }) {
  const { i18n } = useTranslation();
  const units = useUnits();
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{columns.map((c) => (
            <th key={c.label} className="px-2 py-1.5 text-right font-medium">{c.label}{units.unit(c.kind) !== "–" && ` [${units.unit(c.kind)}]`}</th>
          ))}</tr>
        </thead>
        <tbody>
          {rows.map((row, k) => (
            <tr key={k} className="border-b border-border last:border-b-0">
              {row.map((v, j) => (
                <td key={j} className="num px-2 py-1 text-right">
                  {v === null ? "–" : formatNumber(units.toDisplay(columns[j].kind, v), i18n.resolvedLanguage, columns[j].digits ?? units.digits(columns[j].kind))}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
