import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { useShow } from "./CostTools";
import { CheckMessages, SelectField, useCheck } from "./SafetyFields";
import { Card } from "./shared";

/** A small number keeps its digits: 0.0383, 2.41e-5. */
const useNumber = () => {
  const { i18n } = useTranslation();
  return (v: number | null | undefined) => (v == null ? "–" : v !== 0 && Math.abs(v) < 1e-3 ? v.toExponential(3).replace(".", i18n.resolvedLanguage === "tr" ? "," : ".")
    : v.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 4 }));
};

function Table({ label, head, rows }: { label: string; head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto">
      <table aria-label={label} className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted"><tr>{head.map((h) => <th key={h} className="px-2 py-1.5 text-left font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((row, k) => <tr key={k} className="border-b border-border align-top last:border-b-0">{row.map((cell, n) => <td key={n} className="px-2 py-1">{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const Source = ({ url, children }: { url?: string; children: ReactNode }) =>
  (url?.startsWith("https://") ? <a href={url} target="_blank" rel="noreferrer" className="text-accent-strong underline">{children}</a> : <>{children}</>);

// ---- film coefficients ----

const SHAPES = { sphere: ["frossling", "ranz_marshall"], packed_bed: ["wakao_funazkri"], flat_plate: ["flat_plate_laminar"], tripped_flat_plate: ["flat_plate_turbulent"],
  smooth_circular_tube: ["tube_laminar", "tube_turbulent"] } as Record<string, string[]>;
interface Limits { min: number | null; max: number | null }
interface Equation { geometry: string; citation: string; equation: string; ranges: Record<string, Limits> }
interface Film { correlation: string; Re: number; Sc: number; Sh: number; k: number }

/** Film mass transfer coefficients from Sherwood correlations; only those valid for the case give a value (T324). */
export function FilmCoefficients() {
  const { t } = useTranslation();
  const show = useNumber();
  const [shape, setShape] = useState("sphere");
  const [input, setInput] = useState<Record<string, number>>({ length: 0.002, velocity: 0.1, density: 1.2, viscosity: 1.8e-5, diffusivity: 2e-5 });
  const name = (key: string, values: Record<string, unknown> = {}) => t(`analysis.film.${key}`, values);
  const list = useCheck("list_mass_transfer_correlations", null, {}).result as unknown as { correlations?: Record<string, Equation> } | undefined;
  const answer = useCheck("compare_mass_transfer_correlations", null, { geometry: shape, ...input });
  const result = answer.result as unknown as { ok: boolean; results?: Film[] } | undefined;
  const found = result?.results ?? [];
  const field = (key: string, kind: string, label = name(key), unit?: string) => (
    <QuantityField key={key} label={unit ? `${label} [${unit}]` : label} name={kind} value={input[key]} onCommit={(v) => v !== null && (v > 0 || (v === 0 && key === "velocity")) && setInput({ ...input, [key]: v })} />
  );
  const range = (key: string, r?: Limits) => r && (r.min !== null || r.max !== null) && <div key={key} className="num whitespace-nowrap">{key === "length" ? name("length_short") : key}: {show(r.min)} … {r.max === null ? "∞" : show(r.max)}{key === "length" ? " m" : ""}</div>;
  return (
    <div className="flex max-w-5xl flex-col gap-4">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="w-64 max-w-full"><SelectField label={name("shape")} value={shape} options={Object.keys(SHAPES).map((value) => ({ value, label: name(`shapes.${value}`) }))} onChange={setShape} /></div>
        {field("length", "diameter", name(`lengths.${shape}`))}
        {field("velocity", "velocity", name(shape === "packed_bed" ? "superficial" : "velocity"))}
        {field("density", "density")}
        {field("viscosity", "viscosity")}
        {field("diffusivity", "number", name("diffusivity"), "m²/s")}
      </div>
      {result && !result.ok && <CheckMessages answer={answer} />}
      {list?.correlations && result?.ok && (
        <Card title={name("results")}>
          <Table label={name("results")} head={[name("equation"), "Re", "Sc", "Sh", "k [m/s]", name("range")]} rows={SHAPES[shape].filter((id) => list.correlations![id]).map((id) => {
            const e = list.correlations![id], r = found.find((f) => f.correlation === id);
            return [<><Source url={e.citation}>{name(`names.${id}`)}</Source><div className="num text-xs text-muted">Sh = {e.equation}</div></>,
              ...(r ? [r.Re, r.Sc, r.Sh, r.k].map((v) => <span className="num">{show(v)}</span>) : [<span className="text-warn-text">{name("outside")}</span>, "–", "–", "–"]),
              <div className="text-xs text-muted">{["Re", "Sc", "length"].map((key) => range(key, e.ranges[key]))}</div>];
          })} />
        </Card>
      )}
      <p className="max-w-3xl text-xs text-subtle">{name("help")}</p>
    </div>
  );
}

// ---- sieve tray equations ----

/** Inputs of each equation: unit kind and a first value. */
const TRAY: Record<string, { kind: string; inputs: Record<string, [kind: string, value: number]> }> = {
  bennett_1983: { kind: "length", inputs: { liquid_flow: ["volumetric_flow", 0.005], weir_length: ["length", 0.8], weir_height: ["diameter", 0.05], bubbling_velocity: ["velocity", 1.2], liquid_density: ["density", 800], gas_density: ["density", 3] } },
  garcia_fair_2002: { kind: "pressure_difference", inputs: { gas_density: ["density", 3], hole_velocity: ["velocity", 12], hole_area_fraction: ["fraction", 0.1], tray_thickness: ["diameter", 0.002], hole_diameter: ["diameter", 0.005] } },
  capillary_head: { kind: "pressure_difference", inputs: { surface_tension: ["surface_tension", 0.02], hole_diameter: ["diameter", 0.005] } },
  bennett_1997_froth: { kind: "length", inputs: { clear_liquid_height: ["diameter", 0.03], froth_liquid_fraction: ["fraction", 0.3] } },
  noll_2023_backup: { kind: "length", inputs: Object.fromEntries(["feeding_tray_drop_head", "receiving_clear_head", "crest_head", "apron_loss_head", "gradient_head"].map((k, n) => [k, ["diameter", [0.05, 0.03, 0.02, 0.01, 0][n]]])) },
  kister_haas_1990: { kind: "velocity", inputs: { hole_diameter: ["diameter", 0.005], surface_tension: ["surface_tension", 0.02], liquid_density: ["density", 800], gas_density: ["density", 3], tray_spacing: ["length", 0.6], clear_liquid_height: ["diameter", 0.03] } },
  stupin_kister_2002: { kind: "velocity", inputs: { surface_tension: ["surface_tension", 0.02], liquid_density: ["density", 800], gas_density: ["density", 3], liquid_load: ["velocity", 0.01] } },
  ogboja_kuye_1990: { kind: "fraction", inputs: { flow_parameter: ["number", 0.1], flooding_fraction: ["fraction", 0.8] } },
  souza_2025: { kind: "fraction", inputs: { flow_parameter: ["number", 0.1], flooding_fraction: ["fraction", 0.8] } },
  bennett_entrainment: { kind: "fraction", inputs: { clear_liquid_height: ["diameter", 0.03], hole_diameter: ["diameter", 0.005], hole_velocity: ["velocity", 12], hole_area_fraction: ["fraction", 0.1], liquid_density: ["density", 800], gas_density: ["density", 3], tray_spacing: ["length", 0.6] } },
  hole_froude: { kind: "number", inputs: { hole_velocity: ["velocity", 12], clear_liquid_height: ["diameter", 0.03], liquid_density: ["density", 800], gas_density: ["density", 3] } },
  summers_2010: { kind: "number", inputs: { dry_drop_head: ["diameter", 0.03], clear_liquid_height: ["diameter", 0.03] } },
};

/** Equations whose answer needs a limit to be read. */
const NOTED = new Set(["kister_haas_1990", "stupin_kister_2002", "ogboja_kuye_1990", "souza_2025", "bennett_entrainment", "hole_froude", "summers_2010"]);

interface TrayRecord { original: string; source: { publisher: string; title: string; year: number | null; url: string; locator: string } }

/** Single equations for trays, each with its source (T324, T389 to T391). */
export function TrayEquations() {
  const { t } = useTranslation();
  const show = useShow();
  const units = useUnits();
  const [id, setId] = useState("bennett_1983");
  const [entered, setEntered] = useState<Record<string, number>>({});
  const name = (key: string) => t(`analysis.tray_equations.${key}`);
  const { kind, inputs } = TRAY[id];
  const value = (key: string) => entered[key] ?? inputs[key][1];
  const answer = useCheck("evaluate_tray_correlation", null, { id, ...Object.fromEntries(Object.keys(inputs).map((key) => [key, value(key)])) });
  const result = answer.result as unknown as (AnalysisResult & { value?: number; record?: TrayRecord & { id: string } }) | undefined;
  return (
    <div className="flex max-w-4xl flex-col gap-4">
      <div className="w-80 max-w-full"><SelectField label={name("equation")} value={id} options={Object.keys(TRAY).map((key) => ({ value: key, label: name(`names.${key}`) }))} onChange={setId} /></div>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        {Object.entries(inputs).map(([key, [unit]]) => <QuantityField key={id + key} label={name(`inputs.${key}`)} name={unit} value={value(key)} onCommit={(v) => v !== null && v >= 0 && setEntered({ ...entered, [key]: v })} />)}
      </div>
      <CheckMessages answer={answer} />
      {result?.ok && result.record?.id === id && (
        <Card title={name(`names.${id}`)}>
          <p className="num text-2xl font-medium">{show(kind, result.value)} <span className="text-base font-normal text-muted">{units.unit(kind)}</span></p>
          {NOTED.has(id) && <p className="text-sm">{name(`notes.${id}`)}</p>}
          <p className="text-xs text-muted">{result.record.original.split(", https://")[0]}. {name("read_in")}{" "}
            <Source url={result.record.source.url}>{result.record.source.publisher}{result.record.source.year ? `, ${result.record.source.year}` : ""}</Source>, {result.record.source.locator}</p>
          <p className="text-xs text-warn-text">{name("unverified")}</p>
        </Card>
      )}
      <p className="max-w-3xl text-xs text-subtle">{name("help")}</p>
    </div>
  );
}

// ---- electrolyte NRTL beside Pitzer ----

interface Nrtl { ok: boolean; mean_activity_coefficients?: Record<string, { molality: number }>; osmotic_coefficient?: number; water_activity?: number }

/** The same solution with electrolyte NRTL, for the salts and temperature whose parameters are at hand (T324). */
export function NrtlComparison({ substances }: { substances: { formula: string; molality?: number }[] }) {
  const { t, i18n } = useTranslation();
  const answer = useCheck("electrolyte_nrtl", null, { substances });
  const r = answer.result as unknown as Nrtl | undefined;
  if (!r?.ok) return null;
  const number = (v: number | undefined, digits: number) => (v === undefined ? "–" : formatNumber(v, i18n.resolvedLanguage, digits));
  const title = t("analysis.electrolytes.nrtl");
  return (
    <Card title={title}>
      <Table label={title} head={[t("analysis.electrolytes.name"), t("analysis.electrolytes.value")]} rows={[
        ...Object.entries(r.mean_activity_coefficients!).map(([salt, g]) => [`γ± · ${salt}`, <span className="num">{number(g.molality, 3)}</span>]),
        [t("analysis.electrolytes.osmotic_coefficient"), <span className="num">{number(r.osmotic_coefficient, 3)}</span>],
        [t("analysis.electrolytes.water_activity"), <span className="num">{number(r.water_activity, 4)}</span>]]} />
      {answer.result!.issues.map((issue) => <p key={issue.code} className="text-xs text-warning">{t(`issues.${issue.code}`, issue.params)}</p>)}
      <p className="text-xs text-subtle">{t("analysis.electrolytes.nrtl_help")}</p>
    </Card>
  );
}
