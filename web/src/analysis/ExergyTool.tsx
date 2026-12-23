import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import type { AnalysisResult, ExergyResult } from "@/engine/bootstrap";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const HEAT = ["duty", "condenser_duty", "reboiler_duty", "intercooling_duty"];
type Rate = { value: number; unit: string } | null;

/** Exergy of every stream and where the exergy of the plant is destroyed or lost (T251, T252). */
export function ExergyTool() {
  const { t } = useTranslation();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("exergy");
  const [environment, setEnvironment] = useState<Record<string, number>>({ T0: 298.15, P0: 101325, relative_humidity: 0.5 });
  const [approach, setApproach] = useState(10);
  const [outlets, setOutlets] = useState<Record<string, string>>({});
  const [temperatures, setTemperatures] = useState<Record<string, number>>({});
  const name = (id: string) => {
    const label = document.units.find((u) => u.id === id)?.label;
    return label ? `${id} · ${label}` : id;
  };
  const products = document.units.filter((u) => u.type === "product");
  // Every heat duty of a process unit crosses the boundary at a utility, or at a temperature entered here.
  const duties = document.units.filter((u) => !["feed", "product", "heat_exchanger"].includes(u.type)).flatMap((u) => {
    const reported = (document.results?.units?.[u.id] ?? {}) as Record<string, { value?: number } | undefined>;
    return HEAT.filter((key) => reported[key]?.value).map((key) => ({ unit: u.id, result: key }));
  });
  const calculate = () => {
    const heat: Record<string, Record<string, number>> = {};
    for (const { unit, result } of duties) {
      const T = temperatures[`${unit}/${result}`];
      if (T !== undefined) heat[unit] = { ...heat[unit], [result]: T };
    }
    const fates = Object.fromEntries(products.flatMap((u) => (outlets[u.id] === "loss" ? [[u.id, "loss"]] : [])));
    void run(document, { ...environment, approach, outlets: fates, ...(Object.keys(heat).length ? { heat_temperatures: heat } : {}) });
  };
  const env = (key: string, kind: string, label: string) => (
    <QuantityField key={key} label={label} name={kind} value={environment[key]} onCommit={(v) => v !== null && setEnvironment({ ...environment, [key]: v })} />
  );
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked} onRun={calculate}
      inputs={<>
        <h2 className="text-sm font-semibold">{t("analysis.exergy.environment")}</h2>
        {env("T0", "temperature", t("analysis.exergy.T0"))}
        {env("P0", "pressure", t("analysis.exergy.P0"))}
        {env("relative_humidity", "fraction", t("analysis.exergy.relative_humidity"))}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.exergy.environment_help")}</p>
        {products.length > 0 && <h2 className="text-sm font-semibold">{t("analysis.exergy.outlets")}</h2>}
        {products.map((u) => (
          <Choice key={u.id} label={name(u.id)} value={outlets[u.id] ?? "product"} onChange={(v) => setOutlets({ ...outlets, [u.id]: v })}
            options={["product", "loss"].map((value) => ({ value, label: t(`analysis.exergy.fates.${value}`) }))} />
        ))}
        {duties.length > 0 && <>
          <h2 className="text-sm font-semibold">{t("analysis.exergy.heat")}</h2>
          <QuantityField label={t("analysis.utilities.approach")} name="temperature_difference" value={approach} onCommit={(v) => v && setApproach(v)} />
          {duties.map(({ unit, result }) => (
            <QuantityField key={`${unit}/${result}`} label={`${name(unit)} · ${t(`analysis.exergy.results.${result}`)}`} name="temperature"
              value={temperatures[`${unit}/${result}`]}
              onCommit={(v) => setTemperatures(({ [`${unit}/${result}`]: _old, ...rest }) => (v === null ? rest : { ...rest, [`${unit}/${result}`]: v }))} />
          ))}
          <p className="-mt-1 text-xs text-subtle">{t("analysis.exergy.heat_help")}</p>
        </>}
        <p className="text-xs text-subtle">{t("analysis.exergy.help")}</p>
      </>}>
      {(result) => <Balance result={result} name={name} />}
    </ToolLayout>
  );
}

function Balance({ result, name }: { result: AnalysisResult; name: (id: string) => string }) {
  const { t } = useTranslation();
  const show = useShow();
  const data: ExergyResult = result.exergy!;
  const { totals } = data;
  const value = (r: Rate | undefined) => (r ? r.value : null);
  const cell = (r: Rate | undefined) => (r ? show("power", r.value) : "–");
  const destroyed = value(totals.destruction);
  const units = Object.entries(data.units).sort(([, a], [, b]) => (value(b.destruction) ?? -Infinity) - (value(a.destruction) ?? -Infinity));
  const mixed = units.some(([, u]) => u.basis !== "total"); // the column only says something when the bases differ
  return (
    <>
      <KeyFigures items={[
        { label: t("analysis.exergy.exergy_in"), kind: "power", value: value(totals.exergy_in) },
        { label: t("analysis.exergy.products"), kind: "power", value: value(totals.products) },
        { label: t("analysis.exergy.losses"), kind: "power", value: value(totals.losses) },
        { label: t("analysis.exergy.destruction"), kind: "power", value: destroyed },
        { label: t("analysis.exergy.efficiency"), kind: "number", value: totals.efficiency ? totals.efficiency.value * 100 : null, digits: 1 },
      ]} />
      {!data.complete && <p className="text-sm text-muted">{t("analysis.exergy.incomplete")}</p>}
      {totals.basis === "physical" && <p className="text-sm text-muted">{t("analysis.exergy.physical_basis")}</p>}
      <Card title={t("analysis.exergy.by_unit")}>
        <Grid headers={[t("analysis.exergy.unit"), ...(mixed ? [t("analysis.exergy.basis")] : []), t("analysis.exergy.stream_in"), t("analysis.exergy.stream_out"),
          t("analysis.exergy.work"), t("analysis.exergy.heat_exergy"), t("analysis.exergy.destruction"), t("analysis.exergy.share")]}
          rows={units.map(([id, u]) => ({ key: id, cells: [name(id), ...(mixed ? [t(`analysis.exergy.bases.${u.basis}`)] : []), cell(u.stream_in), cell(u.stream_out),
            u.work?.value ? cell(u.work) : "–", cell(u.heat), cell(u.destruction),
            u.destruction && destroyed ? show("number", (u.destruction.value / destroyed) * 100, 1) : "–"] }))} />
        <p className="text-xs text-subtle">{t("analysis.exergy.unit_help")}</p>
      </Card>
      {units.some(([, u]) => u.heat_transfers.length > 0) && (
        <Card title={t("analysis.exergy.transfers")}>
          <Grid headers={[t("analysis.exergy.unit"), t("analysis.exergy.duty_name"), t("analysis.exergy.duty"), t("analysis.exergy.boundary"), t("analysis.exergy.heat_exergy")]}
            rows={units.flatMap(([id, u]) => u.heat_transfers.map((h) => ({ key: `${id}/${h.result}`, cells: [name(id),
              `${t(`analysis.exergy.results.${h.result}`)}${h.utility ? ` (${t(`analysis.utilities.names.${h.utility}`, { defaultValue: h.utility })})` : ""}`,
              show("power", h.duty.value), h.temperature ? show("temperature", h.temperature.value) : "–", cell(h.exergy)] })))} />
        </Card>
      )}
      <Card title={t("analysis.exergy.streams")}>
        <Grid headers={[t("analysis.exergy.stream"), t("analysis.exergy.fate"), t("analysis.exergy.physical"), t("analysis.exergy.chemical"), t("analysis.exergy.total")]}
          rows={Object.entries(data.streams).map(([id, s]) => ({ key: id, cells: [id,
            data.outlets[id] ? t(`analysis.exergy.fates.${data.outlets[id].fate}`) : "",
            cell(s.physical.flow), cell(s.chemical.flow), cell(s.total.flow)] }))} />
        <p className="text-xs text-subtle">{t("analysis.exergy.streams_help")}</p>
      </Card>
    </>
  );
}
