import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { XYChart } from "./charts";
import { useSolvedStream } from "./SafetyTools";
import { Card, Choice, KeyFigures, ToolLayout, pointsOf, useCalculation } from "./shared";

const HOUR = 3600;
const hours = (s: number) => s / HOUR;

/** The components that the chosen stream contains; all of them before the first run. */
function useContents(state: { mole_fractions?: Record<string, number> } | undefined) {
  const { doc } = useFlowsheet();
  return doc.components.filter((c) => !state?.mole_fractions || (state.mole_fractions[c.id] ?? 0) > 0);
}

/** Gas permeation module (T159C). */
export function Membrane() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("separation");
  const { stream, state, solved, blocked, picker } = useSolvedStream();
  const components = useContents(state);
  const [permeances, setPermeances] = useState<Record<string, number>>({});
  const [choice, setChoice] = useState({ flow: "counter", spec: "stage_cut" });
  const [f, setF] = useState<Record<string, number>>({ permeate_pressure: 101325, stage_cut: 0.3, area: 100 });
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.membrane.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
  );
  const select = (key: keyof typeof choice, values: string[]) => (
    <Choice label={t(`analysis.membrane.${key}`)} value={choice[key]} onChange={(v) => setChoice({ ...choice, [key]: v })}
      options={values.map((v) => ({ value: v, label: t(`analysis.membrane.${key}_${v}`) }))} />
  );
  const complete = components.every((c) => permeances[c.id] > 0);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? (complete ? undefined : t("analysis.membrane.missing"))}
      onRun={() => void run(solved, { type: "membrane", stream, flow: choice.flow, permeate_pressure: f.permeate_pressure, [choice.spec]: f[choice.spec],
        permeances: Object.fromEntries(components.map((c) => [c.id, permeances[c.id]])) })}
      inputs={<>
        {picker}
        {select("flow", ["counter", "cross", "mixed"])}
        {field("permeate_pressure", "pressure")}
        {select("spec", ["stage_cut", "area"])}
        {choice.spec === "area" ? field("area", "area") : field("stage_cut", "fraction")}
        <h3 className="mt-1 border-t border-border pt-2.5 text-xs font-medium text-subtle">{t("analysis.membrane.permeances")}</h3>
        {components.map((c) => (
          <QuantityField key={c.id} label={c.name} name="permeance" value={permeances[c.id]} onCommit={(v) => {
            const { [c.id]: _old, ...rest } = permeances;
            setPermeances(v === null ? rest : { ...rest, [c.id]: v });
          }} />
        ))}
        <p className="text-xs text-subtle">{t("analysis.membrane.help")}</p>
      </>}>
      {(r) => (
        <>
          <KeyFigures items={([["area", "area", 1], ["stage_cut", "fraction", 3], ["permeate_flow", "molar_flow"], ["retentate_flow", "molar_flow"]] as const).map(
            ([key, kind, digits]) => ({ label: t(`analysis.membrane.${key}`), kind, value: r.values![key]?.value ?? null, digits }))} />
          <Compositions result={r} names={Object.fromEntries(doc.components.map((c) => [c.id, c.name]))} />
          <p className="text-xs text-subtle">{t("analysis.membrane.note")}</p>
        </>
      )}
    </ToolLayout>
  );
}

function Compositions({ result, names }: { result: AnalysisResult; names: Record<string, string> }) {
  const { t, i18n } = useTranslation();
  const columns = ["feed", "permeate", "retentate", "recovery"] as const;
  return (
    <Card title={t("analysis.membrane.composition")}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className="px-2 py-1.5 text-left font-medium">{t("analysis.membrane.component")}</th>
            {columns.map((c) => <th key={c} className="px-2 py-1.5 text-right font-medium">{t(`analysis.membrane.${c}`)}</th>)}
          </tr></thead>
          <tbody>{result.species!.map((id, k) => (
            <tr key={id} className="border-b border-border last:border-b-0">
              <th scope="row" className="!bg-transparent px-2 py-1 text-left font-normal">{names[id] ?? id}</th>
              {columns.map((c) => {
                const v = result.fractions![c][k];
                return <td key={c} className="num px-2 py-1 text-right">{v === null ? "–" : formatNumber(v, i18n.resolvedLanguage, 4)}</td>;
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </Card>
  );
}

/** Breakthrough of a fixed bed (T159C). */
export function Adsorber() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("separation");
  const { stream, state, solved, blocked, picker } = useSolvedStream();
  const components = useContents(state);
  const [chosen, setChosen] = useState("");
  const component = components.find((c) => c.id === chosen)?.id ?? components[0]?.id ?? "";
  const [f, setF] = useState<Record<string, number>>({ capacity: 3, half_pressure: 1e4, rate: 0.01, diameter: 1, length: 2, bulk_density: 650, porosity: 0.4, breakthrough: 0.05 });
  const field = (key: string, kind: string) => (
    <QuantityField key={key} label={t(`analysis.adsorber.${key}`)} name={kind} value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={() => void run(solved, { type: "adsorber", stream, component, ...f })}
      inputs={<>
        {picker}
        <Choice label={t("analysis.adsorber.component")} value={component} onChange={setChosen} options={components.map((c) => ({ value: c.id, label: c.name }))} />
        {field("capacity", "loading")}{field("half_pressure", "pressure")}{field("rate", "rate_constant")}
        {field("diameter", "length")}{field("length", "length")}{field("bulk_density", "density")}{field("porosity", "fraction")}
        {field("breakthrough", "fraction")}
        <p className="text-xs text-subtle">{t("analysis.adsorber.help")}</p>
      </>}>
      {(r) => {
        const v = (key: string) => r.values![key]?.value ?? null;
        const time = (key: string) => ({ label: t(`analysis.adsorber.${key}`), kind: "number", value: v(key) === null ? null : hours(v(key)!), digits: 2 });
        const figure = (key: string, kind: string, digits?: number) => ({ label: t(`analysis.adsorber.${key}`), kind, value: v(key), digits });
        return (
          <>
            <KeyFigures items={[time("breakthrough_time"), time("stoichiometric_time"), figure("used_fraction", "fraction", 3), figure("unused_length", "length", 2),
              figure("adsorbent_mass", "mass", 0), figure("loading", "loading"), figure("adsorbed", "amount", 1), figure("velocity", "velocity")]} />
            <Card title={t("analysis.adsorber.curve")}>
              <XYChart title={t("analysis.adsorber.curve")} xLabel={t("analysis.adsorber.time_axis")} yLabel={t("analysis.adsorber.outlet_axis")} yRange={[0, 1]}
                lines={[{ id: "outlet", name: t("analysis.adsorber.outlet_axis"), color: "var(--opd-series-1)", points: pointsOf(r.columns!.time, r.columns!.outlet, hours) }]} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
