import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult, Column } from "@/engine/bootstrap";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { TernaryChart, type TernaryPath } from "./charts";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";

const rows = (columns: Record<string, Column>, names: string[]) =>
  columns[names[0]].values.map((_, k) => names.map((n) => columns[n].values[k] ?? 0));

/** Residue curve map of three components with azeotropes, boundaries and the two-liquid region. */
export function ResidueCurves() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("diagram");
  const [ids, setIds] = useState([0, 1, 2].map((k) => doc.components[k]?.id ?? ""));
  const [pressure, setPressure] = useState(101325);
  const [asked, setAsked] = useState(ids);
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => { setAsked(ids); void run(doc, { type: "residue_curves", components: ids, pressure }); }}
      blocked={options.length < 3 ? t("analysis.need_components", { count: 3 }) : new Set(ids).size < 3 ? t("analysis.different") : undefined}
      inputs={<>
        {ids.map((id, k) => (
          <Choice key={k} label={t(`analysis.residue.corner_${k + 1}`)} value={id} options={options}
            onChange={(v) => setIds(ids.map((old, j) => (j === k ? v : old)))} />
        ))}
        <QuantityField label={t("flowsheet.specs.pressure")} name="pressure" value={pressure} onCommit={(v) => v && setPressure(v)} />
      </>}>
      {(result) => <ResidueMap result={result} ids={asked} names={asked.map((id) => doc.components.find((c) => c.id === id)?.name ?? id)} />}
    </ToolLayout>
  );
}

function ResidueMap({ result, ids, names }: { result: AnalysisResult; ids: string[]; names: string[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  const T = (v: number) => `${formatNumber(units.toDisplay("temperature", v), lang, 1)} ${units.unit("temperature")}`;
  const phases = (result.boiling_tie_lines ?? []).map((c) => [1, 2].map((p) => rows(c, ids.map((id) => `x${p}_${id}`))));
  const ties: TernaryPath[] = phases.flatMap(([a, b]) => a.map((x, k) => ({ points: [x, b[k]], kind: "tie" as const })).filter((_, k) => k % 5 === 0));
  const points = result.singular_points ?? [];
  const x = (p: (typeof points)[number]) => ids.map((id) => p.composition[id].value);
  return (
    <div className="flex flex-col gap-4 2xl:flex-row 2xl:items-start">
      <Card>
        <TernaryChart title={t("analysis.residue.title")} names={names} region={phases.map(([a, b]) => [...a, ...[...b].reverse()])}
          paths={[...ties, ...(result.curves ?? []).map((c) => ({ kind: c.kind, points: rows(c.columns, ids.map((id) => `x_${id}`)) }))]}
          marks={points.map((p) => ({ x: x(p), kind: p.type, label: T(p.temperature.value) }))} />
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
          <li className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-[var(--opd-series-1)]" />{t("analysis.residue.curve")}</li>
          <li className="flex items-center gap-1.5"><span className="h-[3px] w-4 bg-text" />{t("analysis.residue.boundary")}</li>
          {ties.length > 0 && <li className="flex items-center gap-1.5"><span className="h-3 w-4 border border-[var(--opd-series-2)] bg-[color-mix(in_srgb,var(--opd-series-2)_15%,transparent)]" />{t("analysis.residue.two_liquids")}</li>}
        </ul>
      </Card>
      <Card title={t("analysis.residue.points")}>
        <table className="text-sm">
          <thead className="border-b border-border text-xs text-muted">
            <tr>{[t("analysis.residue.point"), ...names, units.unit("temperature")].map((h, k) => <th key={h} className={`px-2 py-1.5 font-medium ${k ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {points.map((p, k) => (
              <tr key={k} className="border-b border-border last:border-b-0">
                <td className="px-2 py-1">
                  {t(p.azeotrope ? (p.liquid_phases === 2 ? "analysis.residue.heteroazeotrope" : "analysis.azeotrope") : "analysis.residue.pure")}
                  <span className="block text-xs text-muted">{t(`analysis.residue.${p.type}`)}</span>
                </td>
                {x(p).map((v, j) => <td key={j} className="num px-2 py-1 text-right">{formatNumber(v, lang, 3)}</td>)}
                <td className="num px-2 py-1 text-right">{formatNumber(units.toDisplay("temperature", p.temperature.value), lang, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
