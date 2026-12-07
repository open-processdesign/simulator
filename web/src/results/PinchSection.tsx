import { useState } from "react";
import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { pinchAnalysis, type HeatLoad } from "./pinch";

export function PinchSection({ loads }: { loads: HeatLoad[] }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const [approach, setApproach] = useState<number | null>(10);
  const [excluded, setExcluded] = useState<string[]>([]);
  if (!loads.length) return null;
  const included = loads.filter((load) => !excluded.includes(load.id));
  const valid = approach !== null && Number.isFinite(approach) && approach >= 0;
  const bothSides = included.some(({ side }) => side === "hot") && included.some(({ side }) => side === "cold");
  const analysis = valid && bothSides ? pinchAnalysis(included, approach) : null;
  const value = (kind: string, si: number) =>
    formatNumber(units.toDisplay(kind, si), i18n.resolvedLanguage, units.digits(kind));

  return (
    <section aria-label={t("pinch.title")} className="flex flex-col gap-3 rounded-md border border-border bg-surface p-4">
      <h2 className="text-base font-semibold">{t("pinch.title")}</h2>
      <label className="flex flex-wrap items-center gap-2 text-sm">
        {t("pinch.approach")} [{units.unit("temperature_difference")}]
        <input type="number" min="0" step="any" aria-invalid={!valid}
          value={approach === null ? "" : units.toDisplay("temperature_difference", approach)}
          onChange={(event) => setApproach(event.target.value === "" ? null
            : units.fromDisplay("temperature_difference", event.target.valueAsNumber))}
          className="num w-24 rounded-sm border border-border bg-surface px-2 py-1" />
      </label>
      <fieldset className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <legend className="pb-1 text-muted">{t("pinch.included")}</legend>
        {loads.map(({ id, unitId, side }) => (
          <label key={id} className="flex gap-2">
            <input type="checkbox" checked={!excluded.includes(id)}
              onChange={(event) => setExcluded(event.target.checked ? excluded.filter((x) => x !== id) : [...excluded, id])} />
            <span><span className="num">{unitId}</span> · {t(`pinch.${side}`)}</span>
          </label>
        ))}
      </fieldset>
      {!valid && <p className="text-sm text-error">{t("pinch.invalid_approach")}</p>}
      {valid && !bothSides && <p className="text-sm text-muted">{t("pinch.both_sides")}</p>}
      {analysis && (
        <>
          <dl className="grid gap-2 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-muted">{t("pinch.heating")}</dt>
              <dd className="num">{value("power", analysis.minimumHeating)} {units.unit("power")}</dd>
            </div>
            <div>
              <dt className="text-muted">{t("pinch.cooling")}</dt>
              <dd className="num">{value("power", analysis.minimumCooling)} {units.unit("power")}</dd>
            </div>
            <div>
              <dt className="text-muted">{t("pinch.temperatures")}</dt>
              {analysis.pinchTemperatures.map(({ hot, cold }) => (
                <dd key={hot} className="num">{value("temperature", hot)} / {value("temperature", cold)} {units.unit("temperature")}</dd>
              ))}
            </div>
          </dl>
          <CompositeChart
            analysis={analysis}
            heatAxis={`${t("pinch.duty_axis")} [${units.unit("power")}]`}
            temperatureAxis={`${t("flowsheet.specs.temperature")} [${units.unit("temperature")}]`}
            formatHeat={(si) => value("power", si)}
            formatTemperature={(si) => value("temperature", si)} />
          <p className="text-xs text-muted">{t("pinch.assumptions")}</p>
        </>
      )}
    </section>
  );
}

function CompositeChart({ analysis, heatAxis, temperatureAxis, formatHeat, formatTemperature }: {
  analysis: ReturnType<typeof pinchAnalysis>;
  heatAxis: string;
  temperatureAxis: string;
  formatHeat: (x: number) => string;
  formatTemperature: (x: number) => string;
}) {
  const { t } = useTranslation();
  const points = [...analysis.hot, ...analysis.cold];
  const hi = Math.max(...points.map((point) => point.temperature));
  const lo = Math.min(...points.map((point) => point.temperature));
  const maxDuty = Math.max(...points.map((point) => point.duty));
  const x = (q: number) => 80 + 470 * q / maxDuty;
  const y = (temperature: number) => 190 - 170 * (temperature - lo) / (hi - lo || 1);
  return (
    <figure className="m-0">
      <figcaption className="flex flex-wrap gap-x-4 text-xs text-muted">
        <span>{temperatureAxis}</span>
        <span style={{ color: "var(--opd-series-1)" }}>{t("pinch.hot")}</span>
        <span style={{ color: "var(--opd-series-2)" }}>{t("pinch.cold")}</span>
      </figcaption>
      <svg viewBox="0 0 580 231" className="w-full max-w-3xl" role="img" aria-label={t("pinch.curves")}>
        {[0, 0.25, 0.5, 0.75, 1].map((fraction) => {
          const temperature = lo + fraction * (hi - lo);
          const yy = hi === lo ? 100 : y(temperature);
          return (
            <g key={fraction}>
              {(hi !== lo || fraction === 0) && <>
                <line x1={80} x2={550} y1={yy} y2={yy} stroke="var(--opd-border)" />
                <text x={74} y={yy} dy=".32em" textAnchor="end" fontSize={10} fill="currentColor">{formatTemperature(temperature)}</text>
              </>}
              <text x={x(fraction * maxDuty)} y={207} textAnchor="middle" fontSize={10} fill="currentColor">{formatHeat(fraction * maxDuty)}</text>
            </g>
          );
        })}
        {[analysis.hot, analysis.cold].map((curve, i) => (
          <polyline key={i} stroke={`var(--opd-series-${i + 1})`} strokeWidth={2} fill="none"
            points={curve.map((p) => `${x(p.duty)},${hi === lo ? 100 : y(p.temperature)}`).join(" ")} />
        ))}
        <text x={315} y={224} textAnchor="middle" fontSize={11} fill="currentColor">{heatAxis}</text>
      </svg>
    </figure>
  );
}
