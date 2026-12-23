import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult } from "@/engine/bootstrap";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { TernaryChart, type TernaryPath } from "./charts";
import { Card, Choice, KeyFigures, ToolLayout, rowsOf, useCalculation, ValueTable } from "./shared";

const CORNERS = ["solute", "carrier", "solvent"] as const;

/** Liquid–liquid triangle with tie lines and, if wanted, countercurrent extraction stages (T152B). */
export function LiquidLiquid() {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("diagram");
  const [ids, setIds] = useState([0, 1, 2].map((k) => doc.components[k]?.id ?? ""));
  const [temperature, setTemperature] = useState(298.15);
  const [stages, setStages] = useState("no");
  const [f, setF] = useState<Record<string, number>>({ feed_fraction: 0.15, solvent_ratio: 0.5, raffinate_fraction: 0.01 });
  const [asked, setAsked] = useState({ ids, feed: 0 });
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  const [solute, carrier, solvent] = ids;
  return (
    <ToolLayout outcome={outcome} ready={ready}
      onRun={() => {
        setAsked({ ids, feed: f.feed_fraction });
        void run(doc, { type: "ternary_lle", components: ids, temperature, pressure: 101325, ...(stages === "yes" ? { extraction: {
          solute, feed: { [solute]: f.feed_fraction, [carrier]: 1 - f.feed_fraction }, solvent: { [solvent]: 1 },
          solvent_ratio: f.solvent_ratio, raffinate_fraction: f.raffinate_fraction } } : {}) });
      }}
      blocked={options.length < 3 ? t("analysis.need_components", { count: 3 }) : new Set(ids).size < 3 ? t("analysis.different") : undefined}
      inputs={<>
        {CORNERS.map((name, k) => (
          <Choice key={name} label={t(`analysis.liquid.${name}`)} value={ids[k]} options={options} onChange={(v) => setIds(ids.map((old, j) => (j === k ? v : old)))} />
        ))}
        <QuantityField label={t("flowsheet.specs.temperature")} name="temperature" value={temperature} onCommit={(v) => v && setTemperature(v)} />
        <Choice label={t("analysis.liquid.stages")} value={stages} onChange={setStages}
          options={["no", "yes"].map((v) => ({ value: v, label: t(`analysis.liquid.stages_${v}`) }))} />
        {stages === "yes" && Object.keys(f).map((key) => (
          <QuantityField key={key} label={t(`analysis.liquid.${key}`)} name="fraction" value={f[key]} onCommit={(v) => v !== null && setF({ ...f, [key]: v })} />
        ))}
        {stages === "yes" && <p className="text-xs text-subtle">{t("analysis.liquid.help")}</p>}
      </>}>
      {(result) => <Triangle result={result} {...asked} names={asked.ids.map((id) => doc.components.find((c) => c.id === id)?.name ?? id)} />}
    </ToolLayout>
  );
}

function Triangle({ result, ids, feed, names }: { result: AnalysisResult; ids: string[]; feed: number; names: string[] }) {
  const { t } = useTranslation();
  const columns = result.columns!, e = result.extraction;
  const [first, second] = [1, 2].map((p) => rowsOf(columns, ids.map((id) => `x${p}_${id}`)));
  const regions = [...new Set(columns.region.values)].map((r) => {
    const pick = (rows: number[][]) => rows.filter((_, k) => columns.region.values[k] === r);
    return [pick(first), pick(second)];
  });
  const raffinate = e ? rowsOf(e.columns, ids.map((id) => `raffinate_${id}`)) : [];
  const extract = e ? rowsOf(e.columns, ids.map((id) => `extract_${id}`)) : [];
  const step = Math.max(1, Math.round(first.length / 10));
  const paths: TernaryPath[] = [
    ...(e ? raffinate.map((x, k) => ({ kind: "stage" as const, points: [x, extract[k]] }))
      : first.map((x, k) => ({ kind: "tie" as const, points: [x, second[k]] })).filter((_, k) => k % step === 0)),
    ...regions.map(([a, b]) => ({ kind: "binodal" as const, points: [...a, ...[...b].reverse()] }))];
  const marks = [
    ...(result.plait_points ?? []).flatMap((p) => (p ? [{ x: ids.map((id) => p[id].value), kind: "saddle" as const, label: t("analysis.liquid.plait") }] : [])),
    ...(e ? [{ x: [feed, 1 - feed, 0], kind: "stable_node" as const, label: t("analysis.liquid.feed") }] : [])];
  return (
    <>
      {e && <KeyFigures items={[
        { label: t("analysis.liquid.stage_count"), kind: "number", value: e.stages.value, digits: 1 },
        { label: t("analysis.liquid.recovery"), kind: "percent", value: 100 * e.recovery.value, digits: 1 },
        { label: t("analysis.liquid.extract"), kind: "number", value: e.extract.value, digits: 3 },
        { label: t("analysis.liquid.raffinate"), kind: "number", value: e.raffinate.value, digits: 3 }]} />}
      <div className="flex flex-col gap-4 2xl:flex-row 2xl:items-start">
        <Card>
          <TernaryChart title={t("analysis.liquid.title")} names={names} region={regions.map(([a, b]) => [...a, ...[...b].reverse()])} paths={paths} marks={marks} />
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
            <li className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-[var(--opd-series-2)]" />{t("analysis.liquid.binodal")}</li>
            <li className="flex items-center gap-1.5"><span className={`h-px w-4 ${e ? "bg-text" : "bg-[var(--opd-series-2)]"}`} />{t(e ? "analysis.liquid.stage_tie" : "analysis.liquid.tie")}</li>
          </ul>
        </Card>
        {e && (
          <Card title={t("analysis.liquid.stage_table", { name: names[0] })}>
            <ValueTable columns={[{ label: t("profiles.stage"), kind: "number", digits: 0 }, { label: t("analysis.columns.raffinate"), kind: "fraction" }, { label: t("analysis.columns.extract"), kind: "fraction" }]}
              rows={raffinate.map((x, k) => [k + 1, x[0], extract[k][0]])} />
          </Card>
        )}
      </div>
    </>
  );
}
