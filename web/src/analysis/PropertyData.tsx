import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber, parseNumber } from "@/lib/format";
import type { CorrelatedProperty, Flowsheet, PropertyCorrelation } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { withCorrelation } from "@/state/flowsheet";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { Card, Choice, ToolLayout, pointsOf, useCalculation } from "./shared";

/** Per property: its unit kind, the units handbooks print (label, factor to SI) and the usual equations. */
const PROPERTIES: Record<CorrelatedProperty, { kind: string; units: [string, number][]; equations: string[] }> = {
  vapor_pressure: { kind: "pressure", units: [["Pa", 1], ["kPa", 1e3], ["bar", 1e5], ["mmHg", 133.322368]], equations: ["DIPPR101", "ANTOINE", "WAGNER25", "WAGNER36"] },
  heat_of_vaporization: { kind: "molar_energy", units: [["J/mol", 1], ["J/kmol", 1e-3], ["kJ/mol", 1e3]], equations: ["DIPPR106", "DIPPR100"] },
  gas_heat_capacity: { kind: "molar_heat_capacity", units: [["J/(mol·K)", 1], ["J/(kmol·K)", 1e-3], ["cal/(mol·K)", 4.184]], equations: ["DIPPR107", "DIPPR100", "DIPPR127"] },
  liquid_heat_capacity: { kind: "molar_heat_capacity", units: [["J/(mol·K)", 1], ["J/(kmol·K)", 1e-3], ["cal/(mol·K)", 4.184]], equations: ["DIPPR100", "DIPPR114"] },
  liquid_density: { kind: "molar_density", units: [["mol/m³", 1], ["kmol/m³", 1e3]], equations: ["DIPPR105", "DIPPR116", "DIPPR100"] },
  liquid_viscosity: { kind: "viscosity", units: [["Pa·s", 1], ["mPa·s", 1e-3]], equations: ["DIPPR101", "DIPPR100"] },
  gas_viscosity: { kind: "viscosity", units: [["Pa·s", 1], ["µPa·s", 1e-6]], equations: ["DIPPR102", "DIPPR100"] },
  liquid_conductivity: { kind: "conductivity", units: [["W/(m·K)", 1]], equations: ["DIPPR100"] },
  gas_conductivity: { kind: "conductivity", units: [["W/(m·K)", 1]], equations: ["DIPPR102", "DIPPR100"] },
  surface_tension: { kind: "surface_tension", units: [["N/m", 1], ["mN/m", 1e-3]], equations: ["DIPPR106", "DIPPR100"] },
};
const NAMES = Object.keys(PROPERTIES) as CorrelatedProperty[];

const FORMULAS: Record<string, string> = {
  DIPPR100: "A + B·T + C·T² + D·T³ + E·T⁴ + F·T⁵ + G·T⁶",
  DIPPR101: "exp(A + B/T + C·ln T + D·T^E)",
  DIPPR102: "A·T^B / (1 + C/T + D/T²)",
  DIPPR105: "A / B^(1 + (1 − T/C)^D)",
  DIPPR106: "A·(1 − Tr)^(B + C·Tr + D·Tr² + E·Tr³)",
  DIPPR107: "A + B·[(C/T)/sinh(C/T)]² + D·[(E/T)/cosh(E/T)]²",
  DIPPR114: "A²/τ + B − 2AC·τ − AD·τ² − C²·τ³/3 − CD·τ⁴/2 − D²·τ⁵/5,  τ = 1 − Tr",
  DIPPR116: "A + B·τ^0.35 + C·τ^(2/3) + D·τ + E·τ^(4/3),  τ = 1 − Tr",
  DIPPR127: "A + B·f(C/T) + D·f(E/T) + F·f(G/T),  f(x) = x²·eˣ/(eˣ − 1)²",
  ANTOINE: "log₁₀ P = A − B / (T + C)",
  WAGNER25: "ln(P/Pc) = (A·τ + B·τ^1.5 + C·τ^2.5 + D·τ⁵) / Tr",
  WAGNER36: "ln(P/Pc) = (A·τ + B·τ^1.5 + C·τ³ + D·τ⁶) / Tr",
};
const label = (equation: string) => equation.replace("DIPPR", "DIPPR ").replace("ANTOINE", "Antoine").replace("WAGNER25", "Wagner 2.5–5").replace("WAGNER36", "Wagner 3–6");

/** Numbers separated by spaces, semicolons or line ends; null if one is not a number. */
function readNumbers(text: string): number[] | null {
  const values = text.trim().split(/[\s;]+/).filter(Boolean).map(parseNumber);
  return values.length && values.every((v): v is number => v !== null) ? values : null;
}

/** Property correlations in use for a component, with their sources; own equations can be entered (T186). */
export function PropertyData() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("properties");
  const [component, setComponent] = useState(doc.components[0]?.id ?? "");
  const [property, setProperty] = useState<CorrelatedProperty>("vapor_pressure");
  const [temperature, setTemperature] = useState(298.15);
  const [asked, setAsked] = useState<CorrelatedProperty>(property);
  const calculate = (from: Flowsheet = doc) => {
    setAsked(property);
    void run(from, { component, property, temperature });
  };
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={component ? undefined : t("analysis.need_components", { count: 1 })} onRun={() => calculate()} inputs={<>
      <Choice label={t("analysis.properties.component")} value={component} onChange={setComponent} options={doc.components.map((c) => ({ value: c.id, label: c.name }))} />
      <Choice label={t("analysis.properties.property")} value={property} onChange={(v) => setProperty(v as CorrelatedProperty)}
        options={NAMES.map((v) => ({ value: v, label: t(`analysis.properties.names.${v}`) }))} />
      <QuantityField label={t("analysis.properties.at")} name="temperature" value={temperature} onCommit={(v) => v && setTemperature(v)} />
      {component && <OwnEquation key={`${component}-${property}`} component={component} property={property} onSaved={calculate} />}
    </>}>
      {(result) => <Overview result={result} property={asked} />}
    </ToolLayout>
  );
}

function OwnEquation({ component, property, onSaved }: { component: string; property: CorrelatedProperty; onSaved: (doc: Flowsheet) => void }) {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const { units, equations } = PROPERTIES[property];
  const saved = doc.components.find((c) => c.id === component)?.correlations?.find((c) => c.property === property);
  const [equation, setEquation] = useState(saved?.equation ?? equations[0]);
  const [text, setText] = useState(saved?.coefficients.join(" ") ?? "");
  const [factor, setFactor] = useState(String(saved?.factor ?? 1));
  const [range, setRange] = useState<{ T_min?: number; T_max?: number }>({ T_min: saved?.T_min, T_max: saved?.T_max });
  const [reference, setReference] = useState(saved?.reference ?? "");
  const coefficients = readNumbers(text);
  const dimensionless = equation.startsWith("WAGNER");
  const complete = coefficients && range.T_min && range.T_max && range.T_min < range.T_max;
  const save = (correlation: PropertyCorrelation | null) => {
    dispatch({ type: "set_correlation", id: component, property, correlation });
    onSaved(withCorrelation(doc, component, property, correlation));
  };
  const options = units.some(([, f]) => String(f) === factor) ? units : [...units, [`× ${factor}`, Number(factor)] as [string, number]];
  const field = "rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  return (
    <details className="text-sm" open={!!saved}>
      <summary className="cursor-pointer text-muted">{t("analysis.properties.own")}</summary>
      <div className="mt-2 flex flex-col gap-2">
        <Choice label={t("analysis.properties.equation")} value={equation} onChange={setEquation}
          options={(equations.includes(equation) ? equations : [...equations, equation]).map((v) => ({ value: v, label: label(v) }))} />
        {FORMULAS[equation] && <p className="num text-xs text-subtle">{FORMULAS[equation]}</p>}
        <label className="flex flex-col gap-1 text-muted">{t("analysis.properties.coefficients")}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} spellCheck={false} aria-invalid={text.trim() !== "" && !coefficients} className={`num py-1 ${field}`} />
        </label>
        <NumberReadings text={text} />
        {!dimensionless && <Choice label={t("analysis.properties.unit")} value={factor} onChange={setFactor} options={options.map(([name, f]) => ({ value: String(f), label: name }))} />}
        <QuantityField label={t("analysis.properties.from")} name="temperature" value={range.T_min} onCommit={(v) => setRange({ ...range, T_min: v ?? undefined })} />
        <QuantityField label={t("analysis.properties.to")} name="temperature" value={range.T_max} onCommit={(v) => setRange({ ...range, T_max: v ?? undefined })} />
        <label className="flex items-center justify-between gap-2 text-muted">{t("analysis.properties.reference")}
          <input value={reference} onChange={(e) => setReference(e.target.value)} className={`h-7 w-44 ${field}`} />
        </label>
        <p className="text-xs text-subtle">{t("analysis.properties.help")}</p>
        <div className="flex justify-end gap-2">
          {saved && <Button type="button" variant="secondary" onClick={() => save(null)}>{t("analysis.properties.remove")}</Button>}
          <Button type="button" variant="secondary" disabled={!complete} onClick={() => save({ property, equation, coefficients: coefficients!, ...(dimensionless || factor === "1" ? {} : { factor: Number(factor) }),
            T_min: range.T_min!, T_max: range.T_max!, ...(reference.trim() ? { reference: reference.trim() } : {}) })}>{t("analysis.properties.use")}</Button>
        </div>
      </div>
    </details>
  );
}

function Overview({ result, property }: { result: AnalysisResult; property: CorrelatedProperty }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  const kind = PROPERTIES[property].kind;
  const name = t(`analysis.properties.names.${property}`);
  const { temperature, ...curves } = result.columns!;
  const show = (k: string, v: number | null, digits?: number) => (v === null ? "–" : formatNumber(units.toDisplay(k, v), lang, digits ?? units.digits(k)));
  const digits = (k: string) => (k === "conductivity" ? 4 : undefined);
  return (
    <>
      {curves.in_use && (
        <Card title={name}>
          <XYChart title={name} xLabel={`${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`} yLabel={`${name} [${units.unit(kind)}]`}
            lines={Object.entries(curves).map(([key, column], k) => ({ id: key, name: column.label ?? key, color: `var(--opd-series-${k + 1})`, dashed: key !== "in_use",
              points: pointsOf(temperature, column, (v) => units.toDisplay("temperature", v), (v) => units.toDisplay(kind, v)) })).filter((l) => l.points.length)} />
        </Card>
      )}
      <Card title={t("analysis.properties.sources")}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted">
              <tr>{["property", "value", "range", "source"].map((key) => (
                <th key={key} className={`px-2 py-1.5 font-medium ${key === "value" || key === "range" ? "text-right" : "text-left"}`}>
                  {t(`analysis.properties.${key}`)}{key === "range" && ` [${units.unit("temperature")}]`}</th>
              ))}</tr>
            </thead>
            <tbody>{result.properties!.map((row) => {
              const k = PROPERTIES[row.property as CorrelatedProperty].kind;
              return (
                <tr key={row.property} className="border-b border-border last:border-b-0">
                  <th scope="row" className="!bg-transparent px-2 py-1 text-left font-normal">{t(`analysis.properties.names.${row.property}`)}</th>
                  <td className="num whitespace-nowrap px-2 py-1 text-right">{show(k, row.value, digits(k))} {row.value !== null && <span className="text-xs text-muted">{units.unit(k)}</span>}</td>
                  <td className="num whitespace-nowrap px-2 py-1 text-right">{row.T_min === null ? "–" : `${show("temperature", row.T_min, 0)} … ${show("temperature", row.T_max, 0)}`}</td>
                  <td className="px-2 py-1"><span className={row.kind === "estimate" ? "text-warn-text" : "text-muted"}>{t(`analysis.properties.kinds.${row.kind}`)}</span>{row.source && ` · ${row.source}`}</td>
                </tr>
              );
            })}</tbody>
          </table>
        </div>
        <p className="text-xs text-subtle">{t("analysis.properties.outside")}</p>
      </Card>
    </>
  );
}
