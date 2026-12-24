import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const ROLES = ["product", "waste", "recycled"];
const ALL = "";

/** E-factor, process mass intensity and atom economy of the solved flowsheet, gate to gate (T259). */
export function GreenMetrics() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("green");
  const [outlets, setOutlets] = useState<Record<string, string>>({});
  const [component, setComponent] = useState(ALL);
  const products = document.units.filter((u) => u.type === "product");
  const name = (id: string) => {
    const label = document.units.find((u) => u.id === id)?.label;
    return label ? `${id} · ${label}` : id;
  };
  const component_name = (id: string) => document.components.find((c) => c.id === id)?.name ?? id;
  const roles = Object.fromEntries(products.flatMap((u) => (u.id in outlets ? [[u.id, outlets[u.id]]] : [])));
  const none = Object.values(roles).includes("product") ? undefined : t("analysis.green.need_product");
  const flow = `[${units.unit("mass_flow")}]`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? none}
      onRun={() => void run(document, { outlets: roles, ...(component ? { product_components: [component], desired: component } : {}) })}
      inputs={<>
        <h2 className="text-sm font-semibold">{t("analysis.green.outlets")}</h2>
        {products.map((u) => (
          <Choice key={u.id} label={name(u.id)} value={outlets[u.id] ?? "waste"} onChange={(v) => setOutlets({ ...outlets, [u.id]: v })}
            options={ROLES.map((value) => ({ value, label: t(`analysis.green.${value}`) }))} />
        ))}
        <Choice label={t("analysis.green.component")} value={component} onChange={setComponent}
          options={[{ value: ALL, label: t("analysis.green.whole_stream") }, ...document.components.map((c) => ({ value: c.id, label: c.name }))]} />
        <p className="text-xs text-subtle">{t("analysis.green.help")}</p>
      </>}>
      {(result) => {
        const v = result.values!;
        return (
          <>
            <KeyFigures items={[
              { label: t("analysis.green.e_factor"), kind: "number", value: v.e_factor.value, digits: 3 },
              { label: t("analysis.green.e_factor_simple"), kind: "number", value: v.e_factor_simple.value, digits: 3 },
              { label: t("analysis.green.pmi"), kind: "number", value: v.pmi.value, digits: 3 },
              ...(v.atom_economy ? [{ label: t("analysis.green.atom_economy"), kind: "fraction", value: v.atom_economy.value, digits: 3 }] : [])]} />
            <Card title={t("analysis.green.boundary")}>
              <Grid headers={[t("analysis.green.stream"), t("analysis.green.role"), `${t("analysis.green.mass_flow")} ${flow}`, `${t("analysis.green.water")} ${flow}`]}
                rows={result.green!.streams.map((s) => ({ key: s.id, cells: [`${s.id} · ${name(s.unit)}`, t(`analysis.green.${s.role}`),
                  show("mass_flow", s.mass_flow.value), show("mass_flow", s.water.value)] }))} />
            </Card>
            {!!result.green!.reactions.length && <Card title={t("analysis.green.reactions")}>
              <Grid headers={[t("analysis.green.reaction"), t("analysis.green.product"), t("analysis.green.atom_economy")]}
                rows={result.green!.reactions.flatMap((r) => Object.entries(r.atom_economy).map(([c, q]) => ({
                  key: `${r.unit}-${r.index}-${c}`, cells: [`${r.unit} · ${r.index}`, component_name(c), show("fraction", q.value, 3)] })))} />
            </Card>}
          </>
        );
      }}
    </ToolLayout>
  );
}
