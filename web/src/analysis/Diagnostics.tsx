import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AnalysisResult } from "@/engine/bootstrap";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useEngine } from "@/engine/EngineProvider";
import { useRun } from "@/state/RunProvider";
import { useRunState } from "@/components/useRunState";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { XYChart } from "./charts";
import { Grid } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

export interface UnitFreedom {
  id: string; type: string; given: string[]; missing: string[]; surplus: string[]; open_ports: string[];
  /** Missing inputs minus surplus ones. */
  degrees: number; status: "ok" | "under" | "over" | "inconsistent" | "open";
  mass_error?: number | null; energy_error?: number | null;
}
export interface RecycleLoop {
  units: string[]; tears: string[]; history: { residual: number; stream: string; quantity: string }[]; unit_changes: Record<string, number>;
  passes: number; residual: number; converged: boolean; rate: number | null; growing: string[]; passes_left: number | null;
  advice: "none" | "slow_converged" | "build_up" | "too_few" | "diverging" | "stalled" | "more_passes";
}
type Diagnosis = AnalysisResult & { units: UnitFreedom[]; loops: RecycleLoop[]; converged: boolean; failed_unit: string | null };

const LIMITS = ["50", "100", "200", "500"], TOLERANCES = ["1e-4", "1e-6", "1e-8", "1e-10"];

/** The existing diagnostics view can also present the main solver's own record in the drawer. */
export function SolverDiagnostics() {
  const { t, i18n } = useTranslation();
  const { setSelection } = useSelection();
  const { identity, run } = useRun();
  const { status } = useEngine();
  const state = useRunState();
  const [now, setNow] = useState(Date.now);
  const running = run.state === "running";
  useEffect(() => {
    if (!running) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 250);
    return () => window.clearInterval(timer);
  }, [running, identity?.id]);
  const elapsed = identity ? Math.max(0, (identity.finishedAt ? Date.parse(identity.finishedAt) : now) - Date.parse(identity.startedAt)) : null;
  const diagnostics = run.state === "done" || run.state === "cancelled" ? run.diagnostics : undefined;
  const number = new Intl.NumberFormat(i18n.resolvedLanguage, { maximumSignificantDigits: 8 });
  const residual = new Intl.NumberFormat(i18n.resolvedLanguage, { notation: "scientific", maximumSignificantDigits: 8 });
  return (
    <div className="space-y-3 p-3 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5" role="status">
          <span aria-hidden className={cn("size-2 rounded-full", state.dot)} />{state.text}
          {status.state === "loading" && <span>{t("engine.loading")}</span>}
          {status.state === "failed" && <span>{t("engine.failed")}</span>}
        </span>
        {elapsed !== null && <span className="num text-muted">{number.format(Math.floor(elapsed / 100) / 10)} s</span>}
        {run.state === "done" && !run.preflight && <span className="num text-muted">{number.format(run.ms)} ms</span>}
        {identity && <span className="text-muted">{identity.method}</span>}
      </p>
      {!!diagnostics?.order.length && <Card title={t("analysis.diagnostics.order")}>
        <ol className="flex flex-wrap gap-x-3 gap-y-1" aria-label={t("analysis.diagnostics.order")}>
          {diagnostics.order.map((id, index) => <li key={id} className="flex items-center gap-1">
            <span className="num text-muted">{index + 1}.</span>
            <button type="button" className="hover:underline" onClick={() => showOnCanvas(setSelection, { kind: "unit", id })}>{id}</button>
          </li>)}
        </ol>
      </Card>}
      {diagnostics?.loops.map((loop) => (
        <Card key={loop.tears[0]} title={t("analysis.diagnostics.loop", { streams: loop.tears.join(", ") })}>
          <p className="text-sm">{t(`trace.steps.recycle.${loop.method}.title`, { defaultValue: loop.method })}</p>
          <Grid headers={["quantity", "value"].map(k => t(`analysis.diagnostics.${k}`))} rows={[
            { key: "passes", cells: [t("analysis.diagnostics.passes"), number.format(loop.passes)] },
            { key: "iterations", cells: [t("trace.values.iterations"), number.format(loop.history.length)] },
            { key: "limit", cells: [t("analysis.diagnostics.limit"), number.format(loop.limit)] },
            { key: "tolerance", cells: [t("analysis.diagnostics.tolerance"), residual.format(loop.tolerance)] },
          ]} />
          {loop.reason && <p>{t(`trace.steps.recycle.stop_${loop.reason}.title`, { defaultValue: loop.reason })}</p>}
          {loop.start.length > 0 && <details>
            <summary className="cursor-pointer">{t("trace.steps.recycle.start.title")}</summary>
            <Grid headers={[t("phone.stream"), ...["start_temperature", "start_pressure", "start_flow"].map(k => t(`trace.values.${k}`))]}
              rows={loop.start.map(({ stream, temperature, pressure, flow }) => ({ key: stream,
                cells: [stream, `${number.format(temperature)} K`, `${number.format(pressure)} Pa`, `${number.format(flow)} mol/s`] }))} />
          </details>}
          {loop.history.length > 0 && <Grid headers={[t("analysis.diagnostics.pass"), t("analysis.diagnostics.change")]}
            rows={loop.history.map((row) => ({ key: String(row.pass), cells: [number.format(row.pass), residual.format(row.residual)] }))} />}
        </Card>
      ))}
    </div>
  );
}

/** Degrees of freedom of every unit and the course of the recycle iteration (T291, T296). */
export function Diagnostics() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("diagnose");
  const [method, setMethod] = useState("wegstein");
  const [limit, setLimit] = useState("200");
  const [tolerance, setTolerance] = useState("1e-8");
  const [used, setUsed] = useState(1e-8);
  const start = () => {
    setUsed(Number(tolerance));
    void run(doc, { method, max_iterations: Number(limit), tolerance: Number(tolerance) });
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} onRun={start} idle={t("analysis.diagnostics.idle")} action={t("analysis.diagnostics.run")}
      blocked={doc.units.length ? undefined : t("analysis.diagnostics.empty")}
      inputs={<>
        <p className="text-sm text-muted">{t("analysis.diagnostics.settings_help")}</p>
        <Choice label={t("analysis.diagnostics.method")} value={method} onChange={setMethod}
          options={["wegstein", "direct", "broyden", "newton"].map((value) => ({ value, label: t(`analysis.diagnostics.methods.${value}`) }))} />
        <Choice label={t("analysis.diagnostics.limit")} value={limit} onChange={setLimit} options={LIMITS.map((value) => ({ value, label: value }))} />
        <Choice label={t("analysis.diagnostics.tolerance")} value={tolerance} onChange={setTolerance}
          options={TOLERANCES.map((value) => ({ value, label: power(Number(value)) }))} />
      </>}>
      {(result) => <Answer result={result as Diagnosis} tolerance={used} />}
    </ToolLayout>
  );
}

const SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹";
const power = (v: number) => `10⁻${[...String(Math.round(-Math.log10(v)))].map((d) => SUPERSCRIPT[Number(d)]).join("")}`;

function Answer({ result, tolerance }: { result: Diagnosis; tolerance: number }) {
  const { t } = useTranslation();
  const { setSelection } = useSelection();
  const small = useSmall();
  const count = (test: (u: UnitFreedom) => boolean) => result.units.filter(test).length;
  const spec = (name: string) => name.split(" / ").map((s) => {
    const outlet = s.startsWith("split_") && s.slice(6);
    return outlet ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${outlet}`, { defaultValue: outlet }), defaultValue: s }) : t(`flowsheet.specs.${s}`, { defaultValue: s });
  }).join(" / ");
  const problem = (u: UnitFreedom) => [
    u.missing.length > 0 && t("analysis.diagnostics.missing", { list: u.missing.map(spec).join(", ") }),
    u.surplus.length > 0 && t("analysis.diagnostics.surplus", { list: u.surplus.map(spec).join(", ") }),
    u.open_ports.length > 0 && t("analysis.diagnostics.open_ports", { list: u.open_ports.map((p) => t(`flowsheet.ports.${p}`, { defaultValue: p })).join(", ") }),
    u.id === result.failed_unit && t("analysis.diagnostics.failed_here"),
  ].filter(Boolean).join(" ");
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.diagnostics.units"), kind: "number", value: result.units.length, digits: 0 },
        { label: t("analysis.diagnostics.missing_inputs"), kind: "number", value: result.units.reduce((n, u) => n + u.missing.length, 0), digits: 0 },
        { label: t("analysis.diagnostics.over_specified"), kind: "number", value: count((u) => u.surplus.length > 0), digits: 0 },
        { label: t("analysis.diagnostics.loops"), kind: "number", value: result.loops.length, digits: 0 }]} />
      <p className={cn("border-l-2 pl-3 text-sm", result.converged ? "border-border-strong" : "border-accent font-medium")}>
        {t(`analysis.diagnostics.verdict.${result.converged ? "solved" : count((u) => u.status !== "ok") ? "inputs" : result.failed_unit ? "unit" : result.loops.some((l) => !l.converged) ? "loop" : "other"}`, { unit: result.failed_unit })}
      </p>
      {result.loops.map((loop) => <Loop key={loop.tears[0]} loop={loop} tolerance={tolerance} />)}
      <Card title={t("analysis.diagnostics.freedom")}>
        <Grid headers={["unit", "state", "degrees", "mass_error", "energy_error"].map((k) => t(`analysis.diagnostics.${k}`))}
          rows={result.units.map((u) => ({ key: u.id, cells: [
            <button key="b" type="button" className="text-left underline-offset-2 hover:underline" onClick={() => showOnCanvas(setSelection, { kind: "unit", id: u.id })}>
              {u.id} <span className="text-muted">{t(`units.${u.type}`, { defaultValue: u.type })}</span></button>,
            <span key="s" className={u.status === "ok" && u.id !== result.failed_unit ? "" : "text-accent-strong"}>{problem(u) || t("analysis.diagnostics.complete")}</span>,
            u.degrees > 0 ? `+${u.degrees}` : u.degrees < 0 ? `−${-u.degrees}` : "0",
            u.mass_error == null ? "–" : small(Math.abs(u.mass_error)), u.energy_error == null ? "–" : small(Math.abs(u.energy_error))] }))} />
        <p className="text-xs text-subtle">{t("analysis.diagnostics.freedom_help")}</p>
      </Card>
    </>
  );
}

/** Relative numbers from 1 down to rounding errors. */
function useSmall() {
  const { i18n } = useTranslation();
  return (v: number) => v < 1e-12 ? "0" : v >= 1e-3 ? v.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 2 })
    : `${(v / 10 ** Math.floor(Math.log10(v))).toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: 1 })}·${power(10 ** Math.floor(Math.log10(v)))}`;
}

function Loop({ loop, tolerance }: { loop: RecycleLoop; tolerance: number }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const small = useSmall();
  const component = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const quantity = (q: string) => (q === "pressure" || q === "temperature" ? t(`flowsheet.specs.${q}`) : component(q));
  const title = t("analysis.diagnostics.loop", { streams: loop.tears.join(", ") });
  const last = loop.history.at(-1)!;
  const slowest = Object.entries(loop.unit_changes).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const points = loop.history.flatMap((h, k) => (h.residual > 0 ? [[k + 1, Math.log10(h.residual)] as [number, number]] : []));
  return (
    <Card title={title}>
      <p className="text-sm">
        {t(`analysis.diagnostics.advice.${loop.advice}`, { passes: loop.passes, left: loop.passes_left, components: loop.growing.map(component).join(", "), stream: last.stream })}
      </p>
      {points.length > 1 && (
        <XYChart title={title} xLabel={t("analysis.diagnostics.pass")} yLabel={t("analysis.diagnostics.log_change")}
          lines={[{ id: "r", name: t("analysis.diagnostics.change"), color: "var(--opd-series-1)", points },
            { id: "t", name: t("analysis.diagnostics.tolerance"), color: "var(--opd-text-subtle)", dashed: true, points: [[1, Math.log10(tolerance)], [loop.passes, Math.log10(tolerance)]] }]} />
      )}
      <Grid headers={["quantity", "value"].map((k) => t(`analysis.diagnostics.${k}`))} rows={[
        { key: "passes", cells: [t("analysis.diagnostics.passes"), loop.passes] },
        { key: "last", cells: [t("analysis.diagnostics.last_change"), `${small(last.residual)} (${last.stream}, ${quantity(last.quantity)})`] },
        { key: "rate", cells: [t("analysis.diagnostics.rate"), loop.rate === null ? "–" : loop.rate.toLocaleString(i18n.resolvedLanguage, { maximumFractionDigits: 3 })] },
        { key: "order", cells: [t("analysis.diagnostics.order"), loop.units.join(" → ")] }]} />
      {!loop.converged && slowest.length > 0 && (
        <Grid headers={["unit", "outlet_change"].map((k) => t(`analysis.diagnostics.${k}`))}
          rows={slowest.map(([id, change]) => ({ key: id, cells: [id, small(change)] }))} />
      )}
      <p className="text-xs text-subtle">{t("analysis.diagnostics.rate_help")}</p>
    </Card>
  );
}
