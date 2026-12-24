import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { GreenFate } from "@/engine/bootstrap";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { Card, Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const FATES: GreenFate[] = ["product", "waste", "water", "recovered", "exclude"];
const NONE = "";

/** E-factors, process mass intensity, atom economy and carbon efficiency of the solved flowsheet, gate to gate (T259). */
export function GreenMetrics() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("green");
  const [outlets, setOutlets] = useState<Record<string, string>>({});
  const [component, setComponent] = useState(NONE);
  const [wanted, setWanted] = useState(NONE);
  const products = document.units.filter((u) => u.type === "product");
  const name = (id: string) => {
    const label = document.units.find((u) => u.id === id)?.label;
    return label ? `${id} · ${label}` : id;
  };
  const component_name = (id: string) => document.components.find((c) => c.id === id)?.name ?? id;
  // Only what some reaction of the flowsheet makes can be the desired product of the atom economy.
  const made = new Set(document.units.flatMap((u) => {
    const reactions = (u.options as { reactions?: unknown } | undefined)?.reactions;
    return Array.isArray(reactions) ? reactions.flatMap((r: { stoichiometry?: Record<string, number> }) =>
      Object.entries(r?.stoichiometry ?? {}).flatMap(([id, n]) => (n > 0 ? [id] : []))) : [];
  }));
  const desired = made.has(wanted) ? wanted : NONE;
  const counted = document.components.some((c) => c.id === component) ? component : NONE;
  const fates = Object.fromEntries(products.map((u) => [u.id, outlets[u.id] ?? "waste"]));
  const none = Object.values(fates).includes("product") ? undefined : t("analysis.green.need_product");
  const flow = `[${units.unit("mass_flow")}]`;
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? none}
      onRun={() => void run(document, { outlets: fates, ...(counted ? { product_components: [counted] } : {}), ...(desired ? { desired_product: desired } : {}) })}
      inputs={<>
        <h2 className="text-sm font-semibold">{t("analysis.green.outlets")}</h2>
        {products.map((u) => (
          <Choice key={u.id} label={name(u.id)} value={fates[u.id]} onChange={(v) => setOutlets({ ...outlets, [u.id]: v })}
            options={FATES.map((value) => ({ value, label: t(`analysis.green.${value}`) }))} />
        ))}
        <Choice label={t("analysis.green.component")} value={counted} onChange={setComponent}
          options={[{ value: NONE, label: t("analysis.green.whole_stream") }, ...document.components.map((c) => ({ value: c.id, label: c.name }))]} />
        {made.size > 0 && <Choice label={t("analysis.green.desired")} value={desired} onChange={setWanted}
          options={[{ value: NONE, label: t("analysis.green.not_chosen") }, ...document.components.filter((c) => made.has(c.id)).map((c) => ({ value: c.id, label: c.name }))]} />}
        <p className="text-xs text-subtle">{t("analysis.green.help")}</p>
      </>}>
      {(result) => {
        const figure = (key: string, value: number | null | undefined, kind = "number") =>
          (value == null ? [] : [{ label: t(`analysis.green.${key}`), kind, value, digits: 3 }]);
        const streams = [...result.boundary!.feeds.map((s) => ({ ...s, fate: "input", impurities: undefined })), ...result.boundary!.outlets];
        return (
          <>
            <KeyFigures items={[...figure("e_factor", result.e_factor_with_water), ...figure("e_factor_simple", result.e_factor_without_water),
              ...figure("pmi", result.pmi), ...figure("rme", result.reaction_mass_efficiency, "fraction"), ...figure("carbon", result.carbon_efficiency, "fraction")]} />
            <Card title={t("analysis.green.boundary")}>
              <Grid headers={[t("analysis.green.stream"), t("analysis.green.role"), `${t("analysis.green.mass_flow")} ${flow}`, `${t("analysis.green.impurities")} ${flow}`]}
                rows={streams.map((s) => ({ key: `${s.stream}-${s.fate}`, cells: [`${s.stream} · ${name(s.unit)}`, t(`analysis.green.${s.fate}`), show("mass_flow", s.mass_flow), s.impurities ? show("mass_flow", s.impurities) : "–"] }))} />
            </Card>
            {!!result.reactions?.length && <Card title={t("analysis.green.reactions")}>
              <Grid headers={[t("analysis.green.reaction"), t("analysis.green.product"), t("analysis.green.atom_economy")]}
                rows={result.reactions.map((r) => ({ key: `${r.unit}-${r.reaction}`,
                  cells: [`${r.unit} · ${r.reaction}`, component_name(r.desired_product), show("fraction", r.atom_economy, 3)] }))} />
            </Card>}
          </>
        );
      }}
    </ToolLayout>
  );
}
