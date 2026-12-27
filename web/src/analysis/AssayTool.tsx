import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberReadings } from "@/components/NumberReading";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { AnalysisResult } from "@/engine/bootstrap";
import { parseNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { XYChart } from "./charts";
import { cells } from "./regressionData";
import { Card, Choice, KeyFigures, ToolLayout, ValueTable, pointsOf, useCalculation } from "./shared";

type Curve = [number, number][];

/** ASTM D86 curve of a kerosene: Riazi (2005), Table 3.8. */
const KEROSENE: Curve = [[0, 438.75], [0.1, 449.85], [0.3, 466.45], [0.5, 479.85], [0.7, 495.95], [0.9, 515.95]];

/** Rows of volume % and temperature; `row` is the first line that cannot be read. */
function readCurve(text: string, toSI: (t: number) => number): { curve: Curve; row: number | null } {
  const curve: Curve = [];
  for (const [k, line] of text.split(/\r?\n/).entries()) {
    const values = cells(line).map(parseNumber);
    if (!values.length || (!curve.length && values.every((v) => v === null))) continue;
    if (values.length !== 2 || values[0] === null || values[1] === null) return { curve, row: k + 1 };
    curve.push([values[0] / 100, toSI(values[1])]);
  }
  return { curve, row: null };
}

/** Pseudo-components from a distillation curve (T159A). */
export function AssayTool() {
  const { t } = useTranslation();
  const units = useUnits();
  const { outcome, run, ready } = useCalculation("assay");
  const [basis, setBasis] = useState("ASTM_D86");
  const [typed, setTyped] = useState<string | null>(null); // the example follows the unit set until it is edited
  const [count, setCount] = useState("4");
  const [gravity, setGravity] = useState(0.8);
  const [asked, setAsked] = useState<{ basis: string; curve: Curve }>({ basis, curve: KEROSENE });
  const text = typed ?? KEROSENE.map(([v, T]) => `${Math.round(100 * v)}\t${Number(units.toDisplay("temperature", T).toFixed(2))}`).join("\n");
  const { curve, row } = readCurve(text, (v) => units.fromDisplay("temperature", v));
  const blocked = row !== null ? t("analysis.assay.bad_row", { row }) : curve.length < 2 ? t("analysis.assay.need_data") : undefined;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked}
      onRun={() => { setAsked({ basis, curve }); void run(null, { basis, curve, cut_count: Number(count), specific_gravity: gravity }); }}
      inputs={<>
        <Choice label={t("analysis.assay.basis")} value={basis} onChange={setBasis}
          options={["ASTM_D86", "TBP"].map((v) => ({ value: v, label: t(`analysis.assay.${v}`) }))} />
        <label className="flex flex-col gap-1 text-sm text-muted">
          {t("analysis.assay.data")}, T [{units.unit("temperature")}]
          <textarea value={text} onChange={(e) => setTyped(e.target.value)} rows={8} spellCheck={false}
            className="num rounded-sm border border-border-strong bg-surface p-2 text-sm text-text" />
        </label>
        <NumberReadings text={text} />
        <p className="text-xs text-subtle">{t("analysis.assay.data_help")}</p>
        <Choice label={t("analysis.assay.cut_count")} value={count} onChange={setCount}
          options={Array.from({ length: 12 }, (_, k) => ({ value: String(k + 1), label: String(k + 1) }))} />
        <QuantityField label={t("analysis.assay.gravity")} name="number" value={gravity} onCommit={(v) => v && setGravity(v)} />
        <p className="text-xs text-subtle">{t("analysis.assay.gravity_help")}</p>
      </>}>
      {(result) => <Cuts key={JSON.stringify(result.columns)} result={result} {...asked} />}
    </ToolLayout>
  );
}

function Cuts({ result, basis, curve }: { result: AnalysisResult; basis: string; curve: Curve }) {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const units = useUnits();
  const feeds = doc.streams.filter((s) => doc.units.find((u) => u.id === s.from.unit)?.type === "feed");
  const [stream, setStream] = useState("");
  const [saved, setSaved] = useState(false);
  const c = result.columns!, v = result.values!, tbp = result.curves![0].columns;
  const T = (k: number) => units.toDisplay("temperature", k);
  const percent = (x: number) => 100 * x;
  const title = t("analysis.assay.curve");
  const table = [["boiling_point", "temperature", 1], ["molar_mass", "molar_mass", undefined], ["mole_fraction", "fraction", undefined]] as const;
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.assay.covered"), kind: "percent", value: percent(v.covered_volume.value), digits: 0 },
        { label: t("analysis.assay.boiling_point"), kind: "temperature", value: v.boiling_point.value, digits: 1 },
        { label: t("analysis.assay.molar_mass"), kind: "molar_mass", value: v.molar_mass.value }]} />
      <Card title={title}>
        <XYChart title={title} xRange={[0, 100]} xLabel={t("analysis.assay.volume")} yLabel={`${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`}
          lines={[
            { id: "tbp", name: t("analysis.assay.TBP"), color: "var(--opd-series-1)", points: pointsOf(tbp.volume_fraction, tbp.temperature, percent, T) },
            ...(basis === "TBP" ? [] : [{ id: "d86", name: t("analysis.assay.ASTM_D86"), color: "var(--opd-series-2)", dots: true, points: curve.map(([x, y]): [number, number] => [percent(x), T(y)]) }]),
            { id: "cuts", name: t("analysis.assay.cut_mean"), color: "var(--opd-text-subtle)", dashed: true,
              points: c.boiling_point.values.flatMap((y, k): Curve => [[percent(c.from_volume.values[k]!), T(y!)], [percent(c.to_volume.values[k]!), T(y!)]]) }]} />
      </Card>
      <Card title={t("analysis.assay.cuts")}>
        <ValueTable columns={[{ label: t("analysis.assay.cut"), kind: "number", digits: 0 },
          { label: t("analysis.assay.from_volume"), kind: "percent", digits: 1 }, { label: t("analysis.assay.to_volume"), kind: "percent", digits: 1 },
          ...table.map(([key, kind, digits]) => ({ label: t(`analysis.assay.${key}`), kind, digits }))]}
          rows={c.boiling_point.values.map((_, k) => [k + 1, percent(c.from_volume.values[k]!), percent(c.to_volume.values[k]!), ...table.map(([key]) => c[key].values[k])])} />
        {!readOnly && !doc.assignment && (
          <div className="flex flex-wrap items-center gap-3">
            {feeds.length > 0 && <Choice label={t("analysis.assay.feed")} value={stream} onChange={setStream}
              options={[{ value: "", label: t("analysis.assay.no_feed") }, ...feeds.map((s) => ({ value: s.id, label: s.id }))]} />}
            <Button type="button" size="sm" disabled={saved} onClick={() => {
              dispatch({ type: "add_cuts", components: result.components!, fractions: result.mole_fractions!, ...(stream ? { stream } : {}) });
              setSaved(true);
            }}>{t("analysis.assay.save")}</Button>
            <span role="status" className="text-sm text-muted">{saved && t("analysis.assay.saved")}</span>
          </div>
        )}
      </Card>
    </>
  );
}
