import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatExponent, formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { List } from "./StudyTools";
import { NrtlComparison } from "./TransferTools";
import { XYChart } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

/** Substances the engine knows (`SUBSTANCES` in electrolytes.py; an engine test compares the names). */
export const SUBSTANCES = ["NaCl", "KCl", "NH4Cl", "MgCl2", "CaCl2", "LiCl", "BaCl2", "SrCl2", "FeCl2", "MnCl2", "CsCl",
  "Na2SO4", "K2SO4", "(NH4)2SO4", "MgSO4", "CaSO4", "Li2SO4", "FeSO4", "MnSO4", "SrSO4",
  "NaNO3", "KNO3", "NH4NO3", "Mg(NO3)2", "Ca(NO3)2", "LiNO3", "Sr(NO3)2",
  "Na2CO3", "NaHCO3", "K2CO3", "KHCO3", "CaCO3", "MgCO3", "NH4HCO3",
  "NaBr", "KBr", "NaI", "KI", "NaF", "KF", "K2CrO4", "Na2CrO4",
  "HCl", "HBr", "HNO3", "H2SO4", "HF", "CO2", "NaOH", "KOH", "LiOH", "Ca(OH)2", "NH3"];
const KINDS = ["activity", "solubility", "temperature", "evaporation"] as const;
const MAX = 8;

interface Row { formula: string; molality?: number }

/** 2 and 3 below the line in formulas, charges above it: Na2SO4 → Na₂SO₄, SO4-2 → SO₄²⁻. */
export function pretty(name: string): string {
  const m = /^(.*?)([+-])(\d?)$/.exec(name);
  const low = (s: string) => s.replace(/(?<=[A-Za-z)])\d+/g, (d) => [...d].map((c) => "₀₁₂₃₄₅₆₇₈₉"[+c]).join("")).replace(":", "·");
  return m ? low(m[1]) + (m[3] ? "⁰¹²³⁴⁵⁶⁷⁸⁹"[+m[3]] : "") + (m[2] === "+" ? "⁺" : "⁻") : low(name);
}

/** Salts, acids and bases in water: state, solubility, cooling and evaporation (T187). */
export function Electrolytes() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("electrolytes");
  const [kind, setKind] = useState<string>("activity");
  const [asked, setAsked] = useState<{ kind: string; rows: Row[] }>({ kind, rows: [] });
  const [rows, setRows] = useState<Row[]>([{ formula: "NaCl", molality: 1 }]);
  const [T, setT] = useState(298.15);
  const [end, setEnd] = useState(353.15);
  const [P, setP] = useState(101325);
  const path = kind === "solubility" || kind === "temperature";
  const blocked = !rows.length || rows.some((r) => !r.molality) ? t("analysis.electrolytes.missing") : undefined;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => { setAsked({ kind, rows }); void run(null, { type: kind, substances: rows, temperature: T, pressure: P, ...(path ? { end_temperature: end } : {}) }); }}
      inputs={<>
        <Choice label={t("analysis.electrolytes.curve")} value={kind} onChange={setKind} options={KINDS.map((v) => ({ value: v, label: t(`analysis.electrolytes.kinds.${v}`) }))} />
        <p className="-mt-1 text-xs text-subtle">{t(`analysis.electrolytes.help.${kind}`)}</p>
        <List title={t("analysis.electrolytes.substance")} items={rows} onChange={setRows} blank={{ formula: "KCl" }} max={MAX}>
          {(row, set) => <>
            <Choice label={t("analysis.electrolytes.formula")} value={row.formula} onChange={(formula) => set({ formula })} options={SUBSTANCES.map((v) => ({ value: v, label: pretty(v) }))} />
            <QuantityField label={t("analysis.electrolytes.amount")} name="number" value={row.molality} onCommit={(v) => set({ molality: v !== null && v > 0 ? v : undefined })} />
          </>}
        </List>
        <QuantityField label={t(path ? "analysis.electrolytes.from" : "analysis.electrolytes.temperature")} name="temperature" value={T} onCommit={(v) => v !== null && setT(v)} />
        {path && <QuantityField label={t("analysis.electrolytes.to")} name="temperature" value={end} onCommit={(v) => v !== null && setEnd(v)} />}
        <QuantityField label={t("analysis.electrolytes.pressure")} name="pressure" value={P} onCommit={(v) => v !== null && v > 0 && setP(v)} />
      </>}>
      {(r) => <State result={r} kind={asked.kind} rows={asked.rows} />}
    </ToolLayout>
  );
}

const FIGURES = [["ph", "number", 2], ["mean_activity_coefficient", "number", 3], ["osmotic_coefficient", "number", 3], ["water_activity", "number", 4],
  ["ionic_strength", "number", 3], ["vapor_pressure", "pressure"], ["boiling_point", "temperature", 2], ["freezing_point", "temperature", 2],
  ["osmotic_pressure", "pressure"], ["density", "density", 1], ["viscosity", "viscosity", 5], ["specific_heat", "number", 0], ["water_left", "number", 3]] as const;

function State({ result, kind, rows }: { result: AnalysisResult; kind: string; rows: Row[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const show = (v: number | null | undefined, digits: number) => (v == null ? "–" : v !== 0 && Math.abs(v) < 1e-3 ? formatExponent(v, i18n.resolvedLanguage, 2) : formatNumber(v, i18n.resolvedLanguage, digits));
  const head = "px-2 py-1.5 text-right font-medium first:text-left";
  const cell = "num px-2 py-1 text-right";
  const energy = units.unit("molar_energy");
  return (
    <>
      <Curves result={result} kind={kind} />
      <h2 className="text-sm font-semibold">{t("analysis.electrolytes.state", { temperature: `${formatNumber(units.toDisplay("temperature", result.temperature!), i18n.resolvedLanguage, 1)} ${units.unit("temperature")}` })}</h2>
      <KeyFigures items={FIGURES.filter(([key]) => result.values![key]).map(([key, unit, digits]) => ({ label: t(`analysis.electrolytes.${key}`), kind: unit, value: result.values![key]!.value, digits }))} />
      {/* Its parameters are for 25 °C only. */}
      {kind === "activity" && Math.abs(result.temperature! - 298.15) < 0.01 && <NrtlComparison substances={rows} />}
      {result.minerals!.length > 0 && (
        <Card title={t("analysis.electrolytes.solids")}>
          <div className="overflow-x-auto"><table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted"><tr>{["solid", "formula", "saturation_index", "amount_out"].map((k) => <th key={k} className={head}>{t(`analysis.electrolytes.${k}`)}</th>)}</tr></thead>
            <tbody>{result.minerals!.map((m) => (
              <tr key={m.solid} className="border-b border-border last:border-b-0">
                <td className="px-2 py-1">{m.solid === m.formula ? pretty(m.solid) : m.solid}</td><td className="px-2 py-1 text-right">{pretty(m.formula)}</td>
                <td className={cell}>{formatNumber(m.saturation_index, i18n.resolvedLanguage, 2)}</td><td className={cell}>{m.amount.value ? show(m.amount.value, 4) : "–"}</td>
              </tr>))}</tbody>
          </table></div>
          <p className="text-xs text-subtle">{t("analysis.electrolytes.index_help")}</p>
        </Card>
      )}
      <Card title={t("analysis.electrolytes.species")}>
        <div className="overflow-x-auto"><table className="w-full text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className={head}>{t("analysis.electrolytes.name")}</th><th className={head}>{t("analysis.electrolytes.molality")}</th><th className={head}>{t("analysis.electrolytes.activity_coefficient")}</th>
            <th className={head}>ΔHf° [{energy}]</th><th className={head}>ΔGf° [{energy}]</th><th className={head}>λ° [S·cm²/mol]</th>
          </tr></thead>
          <tbody>{result.species_table!.map((s) => (
            <tr key={s.species} className="border-b border-border last:border-b-0">
              <td className="px-2 py-1">{pretty(s.species)}</td><td className={cell}>{show(s.molality.value, 4)}</td><td className={cell}>{show(s.activity_coefficient, 3)}</td>
              {[s.enthalpy_of_formation, s.gibbs_energy_of_formation].map((q, k) => <td key={k} className={cell}>{q ? formatNumber(units.toDisplay("molar_energy", q.value), i18n.resolvedLanguage, units.digits("molar_energy")) : "–"}</td>)}
              <td className={cell}>{s.ionic_conductivity ? formatNumber(s.ionic_conductivity.value * 1e4, i18n.resolvedLanguage, 1) : "–"}</td>
            </tr>))}</tbody>
        </table></div>
        <p className="text-xs text-subtle">{t("analysis.electrolytes.ion_help")}</p>
      </Card>
    </>
  );
}

function Curves({ result, kind }: { result: AnalysisResult; kind: string }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const columns = result.columns!;
  if (kind === "activity") {
    const line = (key: string, k: number) => ({ id: key, name: t(`analysis.electrolytes.${key}`), color: `var(--opd-series-${k})`, points: pointsOf(columns.molality, columns[key]) });
    return (
      <Card title={t("analysis.electrolytes.kinds.activity")}>
        <XYChart title={t("analysis.electrolytes.kinds.activity")} xLabel={t("analysis.electrolytes.first_molality")} yLabel={t("analysis.electrolytes.value")}
          lines={[line("mean_activity_coefficient", 1), line("osmotic_coefficient", 2), line("water_activity", 3)]} />
      </Card>
    );
  }
  const x = columns.evaporated ?? columns.temperature;
  const toX = (v: number) => (columns.evaporated ? v * 100 : units.toDisplay("temperature", v));
  const largest = (key: string) => Math.max(...columns[key].values.map((v) => v ?? 0));
  const names = Object.keys(columns).filter((key) => columns[key].label);
  const top = Math.max(0, ...names.map(largest));
  const drawn = names.filter((key) => largest(key) > top / 200).sort((a, b) => largest(b) - largest(a)).slice(0, 6);
  if (!drawn.length) return <p className="text-sm text-muted">{t(kind === "solubility" ? "analysis.electrolytes.no_curve" : "analysis.electrolytes.no_solid")}</p>;
  // Evaporation: the order of the salts, and the chart from shortly before the first one.
  const starts = columns.evaporated ? names.filter((key) => largest(key) > top / 1000)
    .map((key) => ({ name: columns[key].label!, at: toX(x.values[columns[key].values.findIndex((v) => v)]!) })).sort((a, b) => a.at - b.at) : [];
  const from = starts.length ? Math.max(0, starts[0].at - 5) : -Infinity;
  return (
    <Card title={t(`analysis.electrolytes.kinds.${kind}`)}>
      {starts.length > 0 && <p className="text-sm text-muted">{t("analysis.electrolytes.order", { list: starts.map((s) => `${s.name} (${formatNumber(s.at, i18n.resolvedLanguage, 1)} %)`).join(", ") })}</p>}
      <XYChart title={t(`analysis.electrolytes.kinds.${kind}`)}
        xLabel={columns.evaporated ? t("analysis.electrolytes.evaporated") : t("analysis.electrolytes.temperature_axis", { unit: units.unit("temperature") })}
        yLabel={t(kind === "solubility" ? "analysis.electrolytes.solubility" : "analysis.electrolytes.amount_axis")}
        lines={drawn.map((key, k) => ({ id: key, name: columns[key].label!, color: `var(--opd-series-${k + 1})`, points: pointsOf(x, columns[key], toX).filter((p) => p[0] >= from) }))} />
    </Card>
  );
}
