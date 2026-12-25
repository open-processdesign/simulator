import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { LIBRARY } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { useShow } from "./CostTools";
import { CheckMessages, SelectField, useCheck } from "./SafetyFields";
import { Card } from "./shared";

type Source = Partial<Record<"publisher" | "title" | "url" | "attribution" | "licence" | "license" | "location" | "locator", string>> & { year?: number; edition?: string; table?: string | number; page?: number };
type Row = Record<string, unknown> & { source: Source };
type Range = [number, number] | null | undefined;
type Set = (typeof LIBRARY)[number];

const SETS: Set[] = ["kinetics_library", "catalyst_data", "fouling", "material_properties", "cost_correlations", "find_emission_factors", "list_tray_geometry", "structured_packings", "diffusion_data", "solubility_data", "corrosion"];
/** Regions and years with emission factors; the engine refuses any other pair. */
const REGIONS = { US: [2025], UK: [2023] } as Record<string, number[]>;
const GRID_REGIONS = ["AKGD", "AKMS", "AZNM", "CAMX", "ERCT", "FRCC", "HIMS", "HIOA", "MROE", "MROW", "NEWE", "NWPP", "NYCW", "NYLI", "NYUP", "PRMS", "RFCE", "RFCM", "RFCW", "RMPA", "SPNO", "SPSO", "SRMV", "SRMW", "SRSO", "SRTV", "SRVC"];
const COSTS = ["blast_gate_damper", "circular_canopy_hood", "duct_elbow", "high_energy_venturi", "low_energy_venturi", "manual_butterfly_damper", "manual_louvered_damper", "packaged_jet_venturi", "packed_tower_absorber",
  "pneumatic_butterfly_damper", "push_pull_hood", "rectangular_canopy_hood", "side_draft_hood", "slotted_backdraft_hood"];
const SIZE_KIND: Record<string, string> = { "m3/s": "volumetric_flow", m: "length", m2: "area" };
/** A quantity of the unit system, or a fixed unit and the factor from SI to it. */
const METAL_UNITS: Record<string, string | [string, number]> = { thermal_conductivity: "conductivity", specific_heat: "specific_heat", elastic_modulus: ["GPa", 1e-9], thermal_expansion: ["× 10⁻⁶/K", 1e6], yield_strength_ratio: ["%", 100] };
const METHANOL_WATER = "67-56-1 7732-18-5", NAPHTHALENE = "91-20-3";

/** Names in the records are identifiers in English; they are shown as words, as the source has them. */
const words = (id: unknown) => { const s = String(id ?? "–").replace(/_/g, " ").replace(/\b(pvc|frp|lpg|srm)\b/g, (x) => x.toUpperCase()); return s[0].toUpperCase() + s.slice(1); };

/** Published data with sources: what the engine holds for kinetics, catalysts, fouling and more (T323). */
export function DataLibrary() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const units = useUnits();
  const show = useShow();
  const lang = i18n.resolvedLanguage;
  const [set, setSet] = useState<Set>("kinetics_library");
  const [temperature, setTemperature] = useState<number | null>(null);
  const [equipment, setEquipment] = useState(COSTS[0]);
  const [size, setSize] = useState<number | null>(null);
  const [region, setRegion] = useState("US");
  const [pair, setPair] = useState(METHANOL_WATER);
  const [solute, setSolute] = useState(NAPHTHALENE);
  const [substance, setSubstance] = useState("");
  const name = (key: string, values: Record<string, unknown> = {}) => t(`analysis.data_library.${key}`, values);
  const request: Record<Set, object> = {
    kinetics_library: {}, catalyst_data: {}, fouling: {}, list_tray_geometry: {}, structured_packings: {}, corrosion: {},
    solubility_data: temperature === null ? { solute } : { solute, temperature },
    material_properties: temperature === null ? {} : { temperature },
    cost_correlations: size === null ? { equipment } : { equipment, size },
    find_emission_factors: { region, year: (REGIONS[region] ?? [2023])[0] },
    diffusion_data: { a: pair.split(" ")[0], b: pair.split(" ")[1] },
  };
  const answer = useCheck(set, doc, request[set]);
  const result = answer.result as unknown as { records?: Row[]; factors?: Row[]; pairs?: { a: string; b: string; name: string }[]; solutes?: { cas: string; name: string }[] } | undefined;
  // While another set loads, the last answer still belongs to the set before it.
  const current = answer.key === JSON.stringify([set, doc, request[set]]);
  // The lists come with the first answer and do not depend on the choice.
  const pairs = result?.pairs ?? [{ a: "67-56-1", b: "7732-18-5", name: "methanol – water" }];
  const solutes = result?.solutes ?? [{ cas: NAPHTHALENE, name: "naphthalene" }];
  const all = current ? result?.records ?? result?.factors ?? [] : [];
  const substances = set === "kinetics_library" ? [...new Map(all.flatMap((r) => Object.entries(r.components as Record<string, string>)))].sort((a, b) => a[1].localeCompare(b[1])) : [];
  const rows = substance && set === "kinetics_library" ? all.filter((r) => substance in (r.components as object))
    : set === "material_properties" ? [...all].sort((a, b) => Number(a.value === null) - Number(b.value === null)) : all; // metals with a value first
  const unit = (kind: string) => (units.unit(kind) === "–" ? "" : ` [${units.unit(kind)}]`);
  const plain = (v: unknown, digits = 3) => (typeof v === "number" ? (v !== 0 && Math.abs(v) < 1e-3 ? v.toExponential(2).replace(".", lang === "tr" ? "," : ".") : Math.abs(v) < 1 ? v.toLocaleString(lang, { maximumSignificantDigits: 4 }) : formatNumber(v, lang, digits)) : "–");
  const range = (kind: string, r: Range) => (r ? (r[0] === r[1] ? show(kind, r[0]) : `${show(kind, r[0])} … ${show(kind, r[1])}`) : "–");
  /** Values of a metal in the unit usual for the property. */
  const metal = (r: Row, ...values: (number | null)[]) => {
    const property = r.property as string, kind = METAL_UNITS[property];
    if (values[0] === null) return "–";
    const texts = typeof kind === "string" ? values.map((v) => show(kind, v!)) : values.map((v) => formatNumber(v! * kind[1], lang, 1));
    return `${[...new Set(texts)].join(" … ")} ${typeof kind === "string" ? units.unit(kind) : kind[0]}`;
  };
  const sizeKind = SIZE_KIND[String(rows[0]?.unit)] ?? "dimensionless";

  type Column = [label: string, cell: (r: Row) => ReactNode, number?: boolean];
  const columns: Record<Set, Column[]> = {
    kinetics_library: [
      [name("reaction"), (r) => <>{equation(r)}<span className="block text-xs text-subtle">{String(r.conditions ?? "")}</span></>],
      [name("catalyst"), (r) => String(r.catalyst ?? "–")],
      [name("rate"), (r) => <RateText row={r} lang={lang} />],
      [name("valid") + unit("temperature"), (r) => range("temperature", (r.validity as { temperature: Range }).temperature), true],
    ],
    catalyst_data: [
      [name("catalyst"), (r) => String(r.catalyst)], [name("reaction"), (r) => words(r.reaction)], [name("form"), (r) => words(r.form)],
      [name("diameter") + unit("diameter"), (r) => show("diameter", num(r.particle_diameter)), true],
      [name("bulk_density") + unit("density"), (r) => show("density", num(r.bulk_density), 0), true],
      [name("voidage"), (r) => plain(r.voidage), true],
      [`${name("surface")} [m²/g]`, (r) => (typeof r.bet_surface_area === "number" ? plain(r.bet_surface_area / 1000, 0) : "–"), true],
    ],
    fouling: [
      [name("service"), (r) => words(r.service)], [name("conditions"), (r) => String((r.conditions as { treatment?: string }).treatment ?? "–")],
      [name("resistance") + unit("fouling"), (r) => { const v = (r.resistance as { value: number }).value; return plain(units.toDisplay("fouling", v), units.digits("fouling")); }, true],
      [name("velocity") + unit("velocity"), (r) => range("velocity", (r.validity as { velocity: Range }).velocity), true],
      [name("valid") + unit("temperature"), (r) => range("temperature", (r.validity as { temperature: Range }).temperature), true],
    ],
    material_properties: [
      [name("material"), (r) => words(r.material)], [name("conditions"), (r) => String(r.conditions)],
      [name("property"), (r) => name(`properties.${r.property}`)],
      [name("value"), (r) => (temperature === null ? metal(r, ...ends(r)!) : metal(r, r.value as number | null)), true],
      [name("valid") + unit("temperature"), (r) => range("temperature", r.temperature_range as Range), true],
    ],
    cost_correlations: [
      [name("material"), (r) => words(r.material)], [name("size_of", { what: words(r0(rows)?.size_variable ?? "size") }) + unit(sizeKind), (r) => range(sizeKind, r.size_range as Range), true],
      [name("base_date"), (r) => String(r.base_date), true],
      [`${name("cost")} [USD]`, (r) => (typeof r.base_cost === "number" ? formatNumber(r.base_cost, lang, 0) : "–"), true],
    ],
    find_emission_factors: [
      [name("activity"), (r) => words(r.activity)], [name("gas"), (r) => String(r.gas)], [name("boundary"), (r) => words(r.boundary)],
      [name("factor"), (r) => `${plain(r.value)} ${r.unit}`, true],
      [`${name("factor")} [kg/GJ]`, (r) => (typeof r.value_kg_per_j === "number" ? plain(r.value_kg_per_j * 1e9) : "–"), true],
    ],
    list_tray_geometry: [
      [name("tray"), (r) => words(r.tray_type)], [name("quantity"), (r) => words(r.quantity)],
      [name("range") + unit("diameter"), (r) => range("diameter", r.range as Range), true],
    ],
    structured_packings: [
      [name("packing"), (r) => String(r.name)], [`${name("specific_area")} [m²/m³]`, (r) => plain(r.specific_area, 0), true], [name("voidage"), (r) => plain(r.voidage), true],
      [`${name("angle")} [°]`, (r) => formatNumber(((r.corrugation_angle as number) * 180) / Math.PI, lang, 0), true],
      ...(["corrugation_height", "corrugation_base", "corrugation_side"] as const).map((key): Column => [name(key) + unit("diameter"), (r) => (typeof r[key] === "number" ? show("diameter", r[key]) : "–"), true]),
    ],
    diffusion_data: [
      [name("pair"), (r) => (r.pair as { name: string }[]).map((p) => p.name).join(" – ")],
      [name("phase"), (r) => name(`phases.${r.phase}`)],
      [name("temperature") + unit("temperature"), (r) => show("temperature", num(r.temperature)), true],
      [name("pressure") + unit("pressure"), (r) => show("pressure", num(r.pressure)), true],
      [name("fraction_of", { name: ((r0(rows)?.pair as { name: string }[] | undefined)?.[0]?.name) ?? "–" }), (r) => { const x = (r.concentration as { mole_fraction: number | null }).mole_fraction; return x === null ? name("trace") : plain(x); }, true],
      [`${name("measured")} [cm²/s]`, (r) => plain((r.coefficient_m2_s as number) * 1e4, 4), true],
      ...(rows.some((r) => r.phase === "liquid") ? (["liquid_vignes"] as const) : (["gas_fuller", "gas_chapman_enskog"] as const)).map((key): Column => [`${name(key)} [%]`, (r) => { const c = (r.comparisons as Record<string, { relative_deviation: number } | undefined>)[key]; return c ? formatNumber(c.relative_deviation * 100, lang, 1) : "–"; }, true]),
    ],
    solubility_data: [
      [name("solute"), (r) => words((r.solute as { name: string }).name)], [name("solvent"), (r) => words((r.solvent as { name: string }).name)],
      [name("kind"), (r) => name(`kinds.${r.kind}`)],
      [`${name("solubility")}${unit("temperature")}`, (r) => (r.points as { temperature: number; mole_fraction: number }[]).map((p) => <span key={p.temperature} className="block">{show("temperature", p.temperature)}: {plain(p.mole_fraction)}</span>), true],
      [name("valid") + unit("temperature"), (r) => range("temperature", r.temperature_range as Range), true],
      [`${name("deviation")} [%]`, (r) => (typeof r.mean_deviation === "number" ? formatNumber(r.mean_deviation * 100, lang, 1) : "–"), true],
    ],
    corrosion: [
      [name("grade"), (r) => String(r.grade)],
      [`${name("acid")} [%]`, (r) => plain((r.mass_fraction as number) * 100, 0), true],
      [name("temperature") + unit("temperature"), (r) => show("temperature", num(r.temperature)), true],
      [`${name("loss")} [mm/a]`, (r) => { const [low, high] = r.rate_mm_per_year as [number, number | null]; return high === null ? `> ${plain(low, 0)}` : low === 0 ? `< ${plain(high)}` : `${plain(low)} … ${plain(high, 0)}`; }, true],
    ],
  };
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-64 max-w-full"><SelectField label={name("set")} value={set} options={SETS.map((value) => ({ value, label: name(`sets.${value}`) }))} onChange={(v) => setSet(v as Set)} /></div>
        {(set === "material_properties" || set === "solubility_data") && <QuantityField label={name("temperature")} name="temperature" value={temperature ?? undefined} onCommit={setTemperature} />}
        {set === "kinetics_library" && <div className="w-56 max-w-full"><SelectField label={name("find")} value={substance}
          options={[{ value: "", label: name("all") }, ...substances.map(([value, label]) => ({ value, label: words(label) }))]} onChange={setSubstance} /></div>}
        {set === "cost_correlations" && <>
          <div className="w-56 max-w-full"><SelectField label={name("equipment")} value={equipment} options={COSTS.map((value) => ({ value, label: words(value) }))} onChange={(v) => { setEquipment(v); setSize(null); }} /></div>
          <QuantityField label={name("size")} name={sizeKind} value={size ?? undefined} onCommit={(v) => (v === null || v > 0) && setSize(v)} />
        </>}
        {set === "find_emission_factors" && <div className="w-56 max-w-full"><SelectField label={name("region")} value={region}
          options={[...Object.keys(REGIONS).map((value) => ({ value, label: name(`regions.${value}`) })), ...GRID_REGIONS.map((value) => ({ value, label: name("regions.grid", { code: value }) }))]} onChange={setRegion} /></div>}
        {set === "diffusion_data" && <div className="w-72 max-w-full"><SelectField label={name("pair")} value={pair}
          options={pairs.map((p) => ({ value: `${p.a} ${p.b}`, label: p.name }))} onChange={setPair} /></div>}
        {set === "solubility_data" && <div className="w-56 max-w-full"><SelectField label={name("solute")} value={solute}
          options={solutes.map((s) => ({ value: s.cas, label: words(s.name) }))} onChange={setSolute} /></div>}
      </div>
      <p className="max-w-3xl text-sm text-muted">{name(`about.${set}`)}</p>
      {/* A metal without a value at this temperature shows a dash beside its range; a warning for each would hide the table. */}
      {current && !(set === "material_properties" && rows.length > 0) && <CheckMessages answer={answer} />}
      {rows.length > 0 && (
        <Card title={name(`sets.${set}`)}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm" aria-label={name(`sets.${set}`)}>
              <thead className="border-b border-border text-xs text-muted">
                <tr>{[...columns[set], [name("source"), () => null] as Column].map(([label, , number], k) => <th key={k} className={`px-2 py-1.5 font-medium ${number ? "text-right" : "text-left"}`}>{label}</th>)}</tr>
              </thead>
              <tbody>{rows.map((r, k) => (
                <tr key={k} className="border-b border-border align-top last:border-b-0">
                  {columns[set].map(([label, cell, number]) => <td key={label} className={`px-2 py-1 ${number ? "num whitespace-nowrap text-right" : ""}`}>{cell(r)}</td>)}
                  <td className="min-w-48 px-2 py-1 text-xs"><SourceLink source={r.source} /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </Card>
      )}
      <p className="text-xs text-subtle">{name("help")}</p>
    </div>
  );
}

interface Kinetics { stoichiometry: Record<string, number>; k0: number; Ea: number; reverse?: { k0: number; Ea: number }; equilibrium?: object; adsorption?: { terms: object[] } }

/** Constants of a rate law, and which other terms it has. */
function RateText({ row, lang }: { row: Row; lang?: string }) {
  const { t } = useTranslation();
  const name = (key: string, values: Record<string, unknown> = {}) => t(`analysis.data_library.${key}`, values);
  const k = row.reaction as Kinetics;
  const unit = (row.si_units as { A: string }).A.replace("kg_cat", "kg").replace(/\^(\d)(?![\d.])/g, (_, n: string) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[Number(n)]).replace(/ (?=\w+[)^²³]?)/g, "·");
  const constant = (key: "forward" | "reverse", r: { k0: number; Ea: number }) => name(key, { unit, e: formatNumber(r.Ea / 1000, lang, 1),
    k: r.k0 >= 1e-3 && r.k0 < 1e6 ? r.k0.toLocaleString(lang, { maximumSignificantDigits: 4 }) : r.k0.toExponential(2).replace(".", lang === "tr" ? "," : ".") })
    .replace(/(?<!,) /g, "\u00a0"); // a number stays beside its unit
  const terms = [k.equilibrium && name("equilibrium"), k.adsorption && name("adsorption", { count: k.adsorption.terms.length })].filter(Boolean);
  return <>{constant("forward", k)}{k.reverse && <><br />{constant("reverse", k.reverse)}</>}{terms.length > 0 && <span className="block text-xs text-subtle">{name("terms", { list: terms.join(", ") })}</span>}</>;
}

const num = (v: unknown) => (typeof v === "number" ? v : undefined);
const r0 = (rows: Row[]): Row | undefined => rows[0];
const ends = (r: Row): Range => { const values = (r.points as [number, number][]).map(([, v]) => v); return [Math.min(...values), Math.max(...values)]; };

function equation(r: Row): string {
  const names = r.components as Record<string, string>;
  const side = (sign: number) => Object.entries(r.stoichiometry as Record<string, number>).filter(([, n]) => n * sign > 0)
    .map(([id, n]) => (Math.abs(n) === 1 ? "" : `${Math.abs(n)} `) + names[id]).join(" + ");
  return `${side(-1)} ${(r.reaction as Kinetics).reverse || (r.reaction as Kinetics).equilibrium ? "⇌" : "→"} ${side(1)}`;
}

/** Who published it and where it stands; the link opens the source itself. */
function SourceLink({ source: s }: { source: Source }) {
  const place = [s.location ?? s.locator ?? (s.table ? `Table ${String(s.table).replace(/^Table /, "")}` : ""), s.page ? `p. ${s.page}` : ""].filter(Boolean).join(", ");
  const label = [s.publisher, s.year ?? s.edition].filter(Boolean).join(", ");
  return (
    <span title={[s.title, s.attribution, s.licence ?? s.license].filter(Boolean).join(" · ")}>
      {s.url?.startsWith("https://") ? <a href={s.url} target="_blank" rel="noreferrer" className="text-accent-strong underline">{label}</a> : label}
      {place && <span className="block text-subtle">{place}</span>}
    </span>
  );
}
