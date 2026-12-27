import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AnalysisResult, EngineIssue } from "@/engine/bootstrap";
import { useEngine } from "@/engine/EngineProvider";
import { issueText } from "@/flowsheet/SidePanel";
import { formatNumber } from "@/lib/format";
import type { Flowsheet, ThermoPackage } from "@/opd/types";
import { resultName } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { METHODS } from "@/thermo/methods";
import type { RunResults } from "@/state/RunProvider";
import { kindOf } from "@/units/units";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart, type Line } from "./charts";
import { Grid } from "./CostTools";
import { Card, Choice, pointsOf } from "./shared";

/** Methods that can be compared for any mixture; the others need special components or your own data. */
export const MODELS = METHODS.filter((m) => ["ideal", "cubic", "activity"].includes(m.kind)).map((m) => m.id);
const CUBIC: ThermoPackage[] = ["PR", "SRK"];
type Mode = "txy" | "pxy" | "flowsheet";
type Answer = { diagram?: AnalysisResult; results?: RunResults; error?: string };

/** The flowsheet's own model and its usual alternatives. */
export function usualModels(own: ThermoPackage): ThermoPackage[] {
  const list: ThermoPackage[] = own === "IDEAL" || CUBIC.includes(own) ? ["IDEAL", ...CUBIC] : ["IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND"];
  return MODELS.filter((m) => m === own || list.includes(m));
}

/** The same calculation with several property models, side by side (T199). */
export function ModelComparison() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { client, status } = useEngine();
  const own = doc.thermo.package;
  const [models, setModels] = useState(() => usualModels(own));
  const [mode, setMode] = useState<Mode>("txy");
  const [pair, setPair] = useState([doc.components[0]?.id ?? "", doc.components[1]?.id ?? ""]);
  const [pressure, setPressure] = useState(101325);
  const [temperature, setTemperature] = useState(350);
  const [running, setRunning] = useState<ThermoPackage | null>(null);
  const [shown, setShown] = useState<{ mode: Mode; name: string; doc: Flowsheet; answers: [ThermoPackage, Answer][] } | null>(null);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  const blocked = models.length < 2 ? t("analysis.compare.choose_two")
    : mode === "flowsheet" ? (doc.units.length ? undefined : t("analysis.compare.no_units"))
    : options.length < 2 ? t("analysis.need_components", { count: 2 }) : pair[0] === pair[1] ? t("analysis.different") : undefined;

  const first = (issues: EngineIssue[]) => { const i = issues.find((x) => x.severity === "error") ?? issues[0]; return i ? issueText(t, i) : t("analysis.compare.no_result"); };
  const run = async () => {
    if (!client) return;
    const answers: [ThermoPackage, Answer][] = [];
    const base = { mode, name: doc.components.find((c) => c.id === pair[0])?.name ?? "", doc };
    // The flowsheet's own model comes first: the others are compared with it.
    for (const m of [...models].sort((a, b) => Number(b === own) - Number(a === own))) {
      setRunning(m);
      const variant = { ...doc, results: null, thermo: { ...doc.thermo, package: m } };
      let answer: Answer;
      try {
        if (mode === "flowsheet") {
          const { result } = await client.simulate(variant);
          answer = result.converged ? { results: result.document.results as unknown as RunResults } : { error: first(result.issues) };
        } else {
          const diagram = await client.calculate("diagram", variant, { type: mode, i: pair[0], j: pair[1], ...(mode === "txy" ? { pressure } : { temperature }) });
          answer = diagram.ok ? { diagram } : { error: first(diagram.issues) };
        }
      } catch (error) {
        answer = { error: String(error) };
      }
      if (!mounted.current) return;
      answers.push([m, answer]);
      setShown({ ...base, answers: [...answers] });
    }
    setRunning(null);
  };

  const name = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const failed = shown?.answers.filter(([, a]) => a.error) ?? [];
  return (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form className="flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[23rem]"
        onSubmit={(e) => { e.preventDefault(); void run(); }}>
        <Choice label={t("analysis.compare.what")} value={mode} onChange={(v) => setMode(v as Mode)}
          options={(["txy", "pxy", "flowsheet"] as const).map((v) => ({ value: v, label: t(v === "flowsheet" ? "analysis.compare.flowsheet" : `analysis.phase.${v}`) }))} />
        {mode !== "flowsheet" && <>
          <Choice label={t("analysis.phase.first")} value={pair[0]} options={options} onChange={(v) => setPair([v, pair[1]])} />
          <Choice label={t("analysis.phase.second")} value={pair[1]} options={options} onChange={(v) => setPair([pair[0], v])} />
          {mode === "txy"
            ? <QuantityField label={t("flowsheet.specs.pressure")} name="pressure" value={pressure} onCommit={(v) => v && setPressure(v)} />
            : <QuantityField label={t("flowsheet.specs.temperature")} name="temperature" value={temperature} onCommit={(v) => v && setTemperature(v)} />}
        </>}
        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 text-sm font-medium">{t("analysis.compare.models")}</legend>
          {MODELS.map((m) => (
            <label key={m} className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-[var(--opd-accent)]" checked={models.includes(m)}
                onChange={(e) => setModels(MODELS.filter((x) => (x === m ? e.target.checked : models.includes(x))))} />
              {name(m)}{m === own && <span className="text-xs text-muted">{t("analysis.compare.own")}</span>}
            </label>
          ))}
        </fieldset>
        {blocked && <p className="text-sm text-muted">{blocked}</p>}
        <Button type="submit" className="mt-1 self-end" disabled={status.state !== "ready" || running !== null || !!blocked}>{t("analysis.compare.run")}</Button>
      </form>
      <section aria-live="polite" className="flex w-full min-w-0 flex-1 flex-col gap-4">
        {!shown && !running && <p className="text-sm text-muted">{t("analysis.compare.idle")}</p>}
        {running && <p role="status" className="text-sm text-muted">{t("analysis.compare.running", { name: name(running) })}</p>}
        {failed.map(([m, a]) => <p key={m} className="border-l-2 border-accent pl-3 text-sm">{t("analysis.compare.failed", { name: name(m) })} {a.error}</p>)}
        {shown && shown.answers.length > failed.length && (shown.mode === "flowsheet"
          ? <FlowsheetTables doc={shown.doc} answers={shown.answers.flatMap(([m, a]) => (a.results ? [[name(m), a.results] as [string, RunResults]] : []))} />
          : <Overlay type={shown.mode} name={shown.name} answers={shown.answers.flatMap(([m, a]) => (a.diagram ? [[m, a.diagram] as [ThermoPackage, AnalysisResult]] : []))} />)}
        {shown && <p className="text-xs text-subtle">{t("analysis.compare.help")}</p>}
      </section>
    </div>
  );
}

/** One colour per model, whichever models are chosen. */
const colorOf = (m: ThermoPackage) => `var(--opd-series-${MODELS.indexOf(m) + 1})`;

function Overlay({ type, name, answers }: { type: "txy" | "pxy"; name: string; answers: [ThermoPackage, AnalysisResult][] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const kind = type === "txy" ? "temperature" : "pressure";
  const show = (v: number) => units.toDisplay(kind, v);
  const model = (m: ThermoPackage) => t(`thermo.packages.${m}.name`);
  const lines: Line[] = answers.flatMap(([m, { columns: c }]) => [
    { id: `${m}-bubble`, name: model(m), color: colorOf(m), points: pointsOf(c!.x, c!.bubble, undefined, show) },
    { id: `${m}-dew`, name: `${model(m)}, ${t("analysis.phase.dew")}`, color: colorOf(m), dashed: true, quiet: true, points: pointsOf(c!.y, c!.dew, undefined, show) }]);
  const base = answers[0][1].columns!;
  const [bubble, vapour] = [pointsOf(base.x, base.bubble), pointsOf(base.x, base.y)];
  const apart = (r: AnalysisResult, column: "bubble" | "y") => largestGap(column === "y" ? vapour : bubble, pointsOf(r.columns!.x, r.columns![column]));
  const gap = (r: AnalysisResult) => {
    const v = apart(r, "bubble"), quantity = kind === "temperature" ? "temperature_difference" : "pressure_difference";
    return v === null ? "–" : `${formatNumber(units.toDisplay(quantity, v), i18n.resolvedLanguage, units.digits(quantity))} ${units.unit(quantity)}`;
  };
  const fraction = (v: number) => formatNumber(v, i18n.resolvedLanguage, 3);
  return (
    <>
      <Card title={t("analysis.compare.models")}>
        <Grid headers={[t("analysis.compare.model"), t("analysis.compare.azeotrope", { name }), `${t(`flowsheet.specs.${kind}`)} [${units.unit(kind)}]`, t("analysis.compare.bubble_gap"), t("analysis.compare.vapor_gap")]}
          rows={answers.map(([m, r]) => {
            const found = r.azeotropes ?? [];
            const list = (map: (a: (typeof found)[number]) => string) => found.map(map).join(" · ");
            return { key: m, cells: [model(m), found.length ? list((a) => fraction(a.x.value)) : t("analysis.compare.no_azeotrope"),
              found.length ? list((a) => formatNumber(show(a[kind].value), i18n.resolvedLanguage, units.digits(kind))) : "–",
              r === answers[0][1] ? "–" : gap(r), r === answers[0][1] || apart(r, "y") === null ? "–" : fraction(apart(r, "y")!)] };
          })} />
      </Card>
      <div className="grid gap-4 2xl:grid-cols-2">
        <Card title={t(`analysis.phase.${type}`)}>
          <XYChart title={t(`analysis.phase.${type}`)} lines={lines} xRange={[0, 1]} xLabel={t("analysis.phase.fraction", { name })} yLabel={`${t(`flowsheet.specs.${kind}`)} [${units.unit(kind)}]`} />
          <p className="text-xs text-subtle">{t("analysis.compare.line_styles")}</p>
        </Card>
        <Card title={t("analysis.phase.xy")}>
          <XYChart title={t("analysis.phase.xy")} square xRange={[0, 1]} yRange={[0, 1]} xLabel={t("analysis.phase.liquid", { name })} yLabel={t("analysis.phase.vapor", { name })}
            lines={[...answers.map(([m, { columns: c }]) => ({ id: m, name: model(m), color: colorOf(m), points: pointsOf(c!.x, c!.y) })),
              { id: "diagonal", name: "y = x", color: "var(--opd-text-subtle)", dashed: true, points: [[0, 0], [1, 1]] as [number, number][] }]} />
        </Card>
      </div>
    </>
  );
}

/** Largest vertical distance between two curves, the second read between its points. */
export function largestGap(first: [number, number][], second: [number, number][]): number | null {
  const at = (x: number) => {
    const k = second.findIndex(([v]) => v >= x - 1e-12);
    if (k < 0) return null;
    const [x1, y1] = second[k];
    if (Math.abs(x1 - x) < 1e-12) return y1;
    if (k === 0) return null;
    const [x0, y0] = second[k - 1];
    return y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
  };
  const gaps = first.flatMap(([x, y]) => { const v = at(x); return v === null ? [] : [Math.abs(v - y)]; });
  return gaps.length ? Math.max(...gaps) : null;
}

const STREAM_FIELDS = ["temperature", "pressure", "vapor_fraction", "molar_flow", "mass_flow", "density"] as const;

/** Streams and units of several solutions side by side; `all` shows every unit result instead of heat and power only. */
export function FlowsheetTables({ doc, answers, all = false }: { doc: Pick<Flowsheet, "streams" | "components">; answers: [string, RunResults][]; all?: boolean }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const [field, setField] = useState("temperature");
  const lang = i18n.resolvedLanguage;
  const isFraction = field.startsWith("x ") || field === "vapor_fraction";
  const read = (r: RunResults, id: string) => field.startsWith("x ") ? r.streams[id]?.mole_fractions?.[field.slice(2)] : r.streams[id]?.[field as (typeof STREAM_FIELDS)[number]]?.value;
  const cell = (quantity: string, v: number | undefined, plain = false) =>
    v === undefined ? "–" : plain ? formatNumber(v, lang, 4) : formatNumber(units.toDisplay(quantity, v), lang, units.digits(quantity));
  /** Largest distance from the first model: a difference for temperatures and fractions, else a share. */
  const distance = (values: (number | undefined)[], quantity: string, plain: boolean) => {
    const [base, ...others] = values;
    const gaps = others.flatMap((v) => (v === undefined || base === undefined ? [] : [Math.abs(v - base)]));
    if (!gaps.length || base === undefined) return "–";
    const most = Math.max(...gaps);
    // Rounding errors around zero, such as the duty of an adiabatic drum, are no difference.
    if (new Set(values.map((v) => cell(quantity, v, plain).replace(/^-/, ""))).size === 1) return "0";
    if (plain) return formatNumber(most, lang, 4);
    if (kindOf(quantity) === "temperature") return `${formatNumber(units.toDisplay("temperature_difference", most), lang, 2)} ${units.unit("temperature_difference")}`;
    return base === 0 ? (most === 0 ? "0" : "–") : `${formatNumber((100 * most) / Math.abs(base), lang, 1)} %`;
  };
  const names = new Map<string, Set<string>>();
  for (const [, r] of answers) for (const [id, values] of Object.entries(r.units)) names.set(id, new Set([...(names.get(id) ?? []), ...Object.keys(values)]));
  const duties = [...names].flatMap(([id, keys]) =>
    [...keys].filter((k) => all || kindOf(k) === "power").map((k) => ({ id, k, values: answers.map(([, r]) => r.units[id]?.[k]?.value) })));
  const headers = [...answers.map(([name]) => name), t("analysis.compare.largest")];
  return (
    <>
      <Card title={t("analysis.compare.streams")}>
        <Choice label={t("analysis.compare.quantity")} value={field} onChange={setField}
          options={[...STREAM_FIELDS.map((f) => ({ value: f as string, label: t(`flowsheet.specs.${f}`, { defaultValue: t(`properties.${f}`, { defaultValue: f }) }) })),
            ...doc.components.map((c) => ({ value: `x ${c.id}`, label: `x ${c.name}` }))]} />
        <Values first={`${t("flowsheet.stream")}${isFraction ? "" : ` [${units.unit(field)}]`}`} headers={headers}
          rows={doc.streams.map((s) => {
            const values = answers.map(([, r]) => read(r, s.id));
            return { key: s.id, name: s.id, cells: [...values.map((v) => cell(field, v, isFraction)), distance(values, field, isFraction)] };
          })} />
      </Card>
      {duties.length > 0 && (
        <Card title={t(all ? "analysis.processes.units" : "analysis.compare.duties")}>
          <Values first={all ? t("flowsheet.unit") : `${t("flowsheet.unit")} [${units.unit("duty")}]`} headers={headers}
            rows={duties.map(({ id, k, values }) => ({ key: id + k, name: `${id} · ${resultName(t, k)}${all && units.unit(k) !== "–" ? ` [${units.unit(k)}]` : ""}`, cells: [...values.map((v) => cell(k, v)), distance(values, k, false)] }))} />
        </Card>
      )}
    </>
  );
}

function Values({ first, headers, rows }: { first: string; headers: string[]; rows: { key: string; name: string; cells: string[] }[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted">
          <tr>{[first, ...headers].map((h, k) => <th key={h} scope="col" className={`px-2 py-1.5 font-medium ${k ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
        </thead>
        <tbody>{rows.map((r) => (
          <tr key={r.key} className="border-b border-border last:border-b-0">
            <th scope="row" className="whitespace-nowrap px-2 py-1 text-left font-normal">{r.name}</th>
            {r.cells.map((c, k) => <td key={k} className={`num whitespace-nowrap px-2 py-1 text-right ${k === r.cells.length - 1 ? "font-medium" : ""}`}>{c}</td>)}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
