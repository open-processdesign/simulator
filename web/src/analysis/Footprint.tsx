import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const HOUR = 3600;
const FATES = ["product", "burned", "vented", "other"];

/** Greenhouse gases per year and per kilogram of product, cradle to gate (T159I2). */
export function Footprint() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("footprint");
  const [hours, setHours] = useState(8000);
  const [feeds, setFeeds] = useState<Record<string, number>>({});
  const [outlets, setOutlets] = useState<Record<string, string>>({});
  const [allocation, setAllocation] = useState("mass");
  const of = (type: string) => document.units.filter((u) => u.type === type);
  const name = (id: string) => {
    const label = document.units.find((u) => u.id === id)?.label;
    return label ? `${id} · ${label}` : id;
  };
  const present = <T,>(all: Record<string, T>, type: string) => Object.fromEntries(of(type).flatMap((u) => (u.id in all ? [[u.id, all[u.id]]] : [])));
  const products = of("product").filter((u) => (outlets[u.id] ?? "product") === "product");
  // A product that is now burned or deleted can no longer carry the whole footprint.
  const shared = products.some((u) => u.id === allocation) ? allocation : "mass";
  const none = products.length ? undefined : t("analysis.footprint.need_product");
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? none}
      onRun={() => void run(document, { feeds: present(feeds, "feed"), outlets: present(outlets, "product"), allocation: shared, operating_time: hours * HOUR })}
      inputs={<>
        <h2 className="text-sm font-semibold">{t("analysis.footprint.feeds")}</h2>
        {of("feed").map((u) => (
          <QuantityField key={u.id} label={name(u.id)} name="number" value={feeds[u.id]}
            onCommit={(v) => setFeeds(({ [u.id]: _old, ...rest }) => (v === null ? rest : { ...rest, [u.id]: v }))} />
        ))}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.footprint.feeds_help")}</p>
        <h2 className="text-sm font-semibold">{t("analysis.footprint.outlets")}</h2>
        {of("product").map((u) => (
          <Choice key={u.id} label={name(u.id)} value={outlets[u.id] ?? "product"} onChange={(v) => setOutlets({ ...outlets, [u.id]: v })}
            options={FATES.map((value) => ({ value, label: t(`analysis.footprint.${value}`) }))} />
        ))}
        <Choice label={t("analysis.footprint.allocation")} value={shared} onChange={setAllocation}
          options={[{ value: "mass", label: t("analysis.footprint.by_mass") }, ...products.map((u) => ({ value: u.id, label: name(u.id) }))]} />
        <QuantityField label={t("analysis.utilities.hours")} name="number" value={hours} onCommit={(v) => v && setHours(v)} />
        <p className="text-xs text-subtle">{t("analysis.footprint.help")}</p>
      </>}>
      {(result) => {
        const total = result.totals!.co2e.value, unit = `CO₂e [${units.unit("emission")}]`;
        return (
          <>
            <KeyFigures items={[
              { label: t("analysis.footprint.total"), kind: "emission", value: total },
              { label: t("analysis.footprint.intensity"), kind: "number", value: result.totals!.intensity.value, digits: 3 }]} />
            <Card title={t("analysis.footprint.sources")}>
              <Grid headers={[t("analysis.footprint.source"), t("analysis.footprint.origin"), unit, t("analysis.footprint.share")]}
                rows={result.sources!.map((s) => ({ key: s.source + s.id, cells: [t(`analysis.footprint.${s.source}`),
                  s.source === "utility" ? t(`analysis.utilities.names.${s.id}`) : name(s.id), show("emission", s.co2e.value), total ? show("fraction", s.co2e.value / total, 3) : "–"] }))} />
            </Card>
            <Card title={t("analysis.footprint.products")}>
              <Grid headers={[t("analysis.footprint.product"), t("analysis.footprint.share"), `${t("analysis.footprint.amount")} [${units.unit("emission")}]`, unit, t("analysis.footprint.intensity")]}
                rows={result.products!.map((p) => ({ key: p.id, cells: [name(p.id), show("fraction", p.share.value, 3), show("emission", p.mass.value),
                  show("emission", p.co2e.value), show("number", p.intensity.value, 3)] }))} />
            </Card>
          </>
        );
      }}
    </ToolLayout>
  );
}
